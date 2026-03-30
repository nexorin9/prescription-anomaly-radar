"""
数据加载和基础统计分析模块
实现 HIS 医嘱数据的加载和基础统计功能

性能优化：
- 支持 polars 作为可选的快速数据加载后端
- 支持数据采样用于快速预览模式
"""

import pandas as pd
from typing import Optional, Dict
import logging

# 尝试导入 polars 作为可选依赖
try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False

# 默认 logger
_default_logger = logging.getLogger("DataLoader")


class DataLoader:
    """HIS 医嘱数据加载器"""

    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化数据加载器

        Args:
            logger: 日志记录器，默认使用标准 logging.getLogger("DataLoader")
        """
        self._orders: Optional[pd.DataFrame] = None
        self._csv_path: Optional[str] = None
        self._logger = logger or _default_logger

    def set_logger(self, logger: logging.Logger) -> 'DataLoader':
        """设置日志记录器（支持链式调用）"""
        self._logger = logger
        return self

    def load_orders(self, csv_path: str) -> pd.DataFrame:
        """
        加载医嘱 CSV 文件

        Args:
            csv_path: CSV 文件路径

        Returns:
            DataFrame: 医嘱数据
        """
        self._logger.info(f"开始加载医嘱数据: {csv_path}")
        self._csv_path = csv_path
        self._orders = pd.read_csv(csv_path)

        # 确保日期列是 datetime 类型
        if 'order_time' in self._orders.columns:
            self._orders['order_time'] = pd.to_datetime(self._orders['order_time'])
        if 'dispense_time' in self._orders.columns:
            self._orders['dispense_time'] = pd.to_datetime(self._orders['dispense_time'])

        self._logger.info(
            f"数据加载完成: {len(self._orders)} 条记录, "
            f"{self._orders['doctor_id'].nunique()} 名医生, "
            f"{self._orders['patient_id'].nunique()} 名患者"
        )

        return self._orders

    @property
    def orders(self) -> Optional[pd.DataFrame]:
        """获取已加载的医嘱数据"""
        return self._orders

    @property
    def csv_path(self) -> Optional[str]:
        """获取数据文件路径"""
        return self._csv_path

    def get_department_stats(self) -> pd.DataFrame:
        """
        获取各科室开药量排名

        Returns:
            DataFrame: 科室统计数据，包含列：
            - department_code: 科室代码
            - department_name: 科室名称
            - order_count: 开药记录数
            - doctor_count: 开药医生数
            - patient_count: 开药患者数
            - drug_count: 药品种类数
            - avg_orders_per_doctor: 每医生平均开药量
        """
        if self._orders is None:
            raise ValueError("请先调用 load_orders() 加载数据")

        stats = self._orders.groupby(['department_code', 'department_name']).agg(
            order_count=('patient_id', 'count'),
            doctor_count=('doctor_id', 'nunique'),
            patient_count=('patient_id', 'nunique'),
            drug_count=('drug_code', 'nunique')
        ).reset_index()

        stats['avg_orders_per_doctor'] = (
            stats['order_count'] / stats['doctor_count']
        ).round(2)

        # 按开药量降序排列
        stats = stats.sort_values('order_count', ascending=False)

        return stats

    def get_doctor_stats(self) -> pd.DataFrame:
        """
        获取医生开药频次排名

        Returns:
            DataFrame: 医生统计数据，包含列：
            - doctor_id: 医生工号
            - department_name: 科室名称
            - order_count: 开药记录数
            - patient_count: 开药患者数
            - drug_count: 药品种类数
            - avg_dosage_per_order: 每条平均剂量
        """
        if self._orders is None:
            raise ValueError("请先调用 load_orders() 加载数据")

        stats = self._orders.groupby(['doctor_id', 'department_name']).agg(
            order_count=('patient_id', 'count'),
            patient_count=('patient_id', 'nunique'),
            drug_count=('drug_code', 'nunique')
        ).reset_index()

        # 按开药量降序排列
        stats = stats.sort_values('order_count', ascending=False)

        return stats

    def get_drug_stats(self) -> pd.DataFrame:
        """
        获取药品使用频次排名

        Returns:
            DataFrame: 药品统计数据，包含列：
            - drug_code: 药品编码
            - drug_name: 药品名称
            - order_count: 使用次数
            - doctor_count: 开药医生数
            - department_count: 开药科室数
            - patient_count: 使用患者数
        """
        if self._orders is None:
            raise ValueError("请先调用 load_orders() 加载数据")

        stats = self._orders.groupby(['drug_code', 'drug_name']).agg(
            order_count=('patient_id', 'count'),
            doctor_count=('doctor_id', 'nunique'),
            department_count=('department_code', 'nunique'),
            patient_count=('patient_id', 'nunique')
        ).reset_index()

        # 按使用频次降序排列
        stats = stats.sort_values('order_count', ascending=False)

        return stats

    def get_patient_distribution(self) -> pd.DataFrame:
        """
        获取患者科室归属分布

        Returns:
            DataFrame: 患者分布统计，包含列：
            - department_code: 科室代码
            - department_name: 科室名称
            - patient_count: 患者数
            - inpatient_count: 住院患者数
            - outpatient_count: 门诊患者数
            - total_visits: 总就诊次数
        """
        if self._orders is None:
            raise ValueError("请先调用 load_orders() 加载数据")

        # 按科室统计患者总数
        patient_total = self._orders.groupby(
            ['department_code', 'department_name']
        )['patient_id'].nunique().reset_index(name='patient_count')

        # 按科室和患者类型统计
        patient_type_stats = self._orders.groupby(
            ['department_code', 'department_name', 'patient_type']
        )['patient_id'].nunique().unstack(fill_value=0)

        # 重命名列
        if '住院' in patient_type_stats.columns and '门诊' in patient_type_stats.columns:
            patient_type_stats = patient_type_stats.rename(
                columns={'住院': 'inpatient_count', '门诊': 'outpatient_count'}
            )
        elif '住院' in patient_type_stats.columns:
            patient_type_stats['outpatient_count'] = 0
            patient_type_stats = patient_type_stats.rename(columns={'住院': 'inpatient_count'})
        elif '门诊' in patient_type_stats.columns:
            patient_type_stats['inpatient_count'] = 0
            patient_type_stats = patient_type_stats.rename(columns={'门诊': 'outpatient_count'})
        else:
            patient_type_stats['inpatient_count'] = 0
            patient_type_stats['outpatient_count'] = 0

        # 总就诊次数
        visit_stats = self._orders.groupby(
            ['department_code', 'department_name']
        )['visit_id'].count().reset_index(name='total_visits')

        # 合并
        result = patient_type_stats.reset_index()
        result = result.merge(patient_total, on=['department_code', 'department_name'])
        result = result.merge(visit_stats, on=['department_code', 'department_name'])

        # 按患者数降序排列
        result = result.sort_values('patient_count', ascending=False)

        return result

    def get_summary(self) -> Dict:
        """
        获取数据摘要统计

        Returns:
            Dict: 包含各项统计数据的字典
        """
        if self._orders is None:
            raise ValueError("请先调用 load_orders() 加载数据")

        orders = self._orders

        summary = {
            'total_orders': len(orders),
            'total_doctors': orders['doctor_id'].nunique(),
            'total_patients': orders['patient_id'].nunique(),
            'total_departments': orders['department_code'].nunique(),
            'total_drugs': orders['drug_code'].nunique(),
            'inpatient_orders': len(orders[orders['patient_type'] == '住院']),
            'outpatient_orders': len(orders[orders['patient_type'] == '门诊']),
            'date_range': {
                'start': orders['order_time'].min(),
                'end': orders['order_time'].max()
            }
        }

        self._logger.debug(f"生成数据摘要: {summary['total_orders']} 条记录")

        return summary

    # ==================== 性能优化方法 ====================

    def load_orders_fast(self, csv_path: str, use_polars: bool = True) -> pd.DataFrame:
        """
        快速加载医嘱 CSV 文件（使用 polars 或采样）

        Args:
            csv_path: CSV 文件路径
            use_polars: 是否优先使用 polars（可选）

        Returns:
            DataFrame: 医嘱数据
        """
        if use_polars and POLARS_AVAILABLE:
            self._logger.info(f"使用 polars 快速加载: {csv_path}")
            # 使用 polars 加载，然后转换为 pandas
            pl_df = pl.read_csv(csv_path)
            self._orders = pl_df.to_pandas()
            self._csv_path = csv_path
        else:
            self._logger.info(f"使用 pandas 加载: {csv_path}")
            self._orders = pd.read_csv(csv_path)
            self._csv_path = csv_path

        # 确保日期列是 datetime 类型
        if 'order_time' in self._orders.columns:
            self._orders['order_time'] = pd.to_datetime(self._orders['order_time'])
        if 'dispense_time' in self._orders.columns:
            self._orders['dispense_time'] = pd.to_datetime(self._orders['dispense_time'])

        self._logger.info(
            f"数据加载完成: {len(self._orders)} 条记录, "
            f"{self._orders['doctor_id'].nunique()} 名医生, "
            f"{self._orders['patient_id'].nunique()} 名患者"
        )

        return self._orders

    def load_orders_sampled(
        self,
        csv_path: str,
        sample_size: int = 1000,
        strategy: str = 'random',
        use_polars: bool = True
    ) -> pd.DataFrame:
        """
        加载医嘱数据并进行采样（用于快速预览）

        Args:
            csv_path: CSV 文件路径
            sample_size: 采样数量，默认 1000
            strategy: 采样策略，可选 'random'（随机）、'first'（取前N条）、'systematic'（系统抽样）
            use_polars: 是否使用 polars 加速加载

        Returns:
            DataFrame: 采样后的医嘱数据
        """
        # 先完整或快速加载数据
        if use_polars and POLARS_AVAILABLE:
            self._logger.info(f"使用 polars 加载用于采样: {csv_path}")
            pl_df = pl.read_csv(csv_path)
            df = pl_df.to_pandas()
        else:
            self._logger.info(f"使用 pandas 加载用于采样: {csv_path}")
            df = pd.read_csv(csv_path)

        total_rows = len(df)
        self._logger.info(f"原始数据: {total_rows} 条记录")

        if total_rows <= sample_size:
            # 数据量小于采样大小，直接返回全部
            self._orders = df.copy()
            self._csv_path = csv_path
            self._logger.info(f"数据量小于采样大小，返回全部 {total_rows} 条记录")
        else:
            # 执行采样
            if strategy == 'random':
                self._orders = df.sample(n=sample_size, random_state=42).copy()
            elif strategy == 'first':
                self._orders = df.head(sample_size).copy()
            elif strategy == 'systematic':
                # 系统抽样：每隔 k 条取 1 条
                step = max(1, total_rows // sample_size)
                indices = list(range(0, total_rows, step))[:sample_size]
                self._orders = df.iloc[indices].copy()
            else:
                # 默认随机
                self._orders = df.sample(n=sample_size, random_state=42).copy()

            self._logger.info(f"采样完成: {len(self._orders)} 条记录 (策略: {strategy})")

        # 确保日期列是 datetime 类型
        if 'order_time' in self._orders.columns:
            self._orders['order_time'] = pd.to_datetime(self._orders['order_time'])
        if 'dispense_time' in self._orders.columns:
            self._orders['dispense_time'] = pd.to_datetime(self._orders['dispense_time'])

        return self._orders

    def is_polars_available(self) -> bool:
        """检查 polars 是否可用"""
        return POLARS_AVAILABLE

    def get_data_info(self) -> Dict:
        """
        获取数据信息（内存占用、行数、列数等）

        Returns:
            Dict: 数据信息字典
        """
        if self._orders is None:
            return {'loaded': False}

        orders = self._orders
        info = {
            'loaded': True,
            'total_rows': len(orders),
            'total_columns': len(orders.columns),
            'memory_usage_mb': orders.memory_usage(deep=True).sum() / 1024 / 1024,
            'columns': list(orders.columns),
            'dtypes': {col: str(dtype) for col, dtype in orders.dtypes.items()},
            'null_counts': orders.isnull().sum().to_dict()
        }
        return info
