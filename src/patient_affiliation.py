"""
患者科室归属分析模块
分析每个患者的主要就诊科室，建立「患者→归属科室」映射表
"""

import pandas as pd
from pathlib import Path
from typing import Optional, Dict
import logging

# 默认 logger
_default_logger = logging.getLogger("PatientAffiliation")


class PatientAffiliation:
    """患者科室归属分析器"""

    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初始化患者归属分析器

        Args:
            logger: 日志记录器，默认使用标准 logging.getLogger("PatientAffiliation")
        """
        self._orders: Optional[pd.DataFrame] = None
        self._affiliation_map: Optional[Dict[str, Dict]] = None
        self._logger = logger or _default_logger

    def set_logger(self, logger: logging.Logger) -> 'PatientAffiliation':
        """设置日志记录器（支持链式调用）"""
        self._logger = logger
        return self

    def fit(self, orders: pd.DataFrame) -> 'PatientAffiliation':
        """
        使用医嘱数据训练模型，构建患者归属映射

        Args:
            orders: 医嘱 DataFrame

        Returns:
            self: 返回自身以支持链式调用
        """
        self._logger.info(f"开始构建患者科室归属映射，共 {len(orders)} 条医嘱记录")
        self._orders = orders.copy()
        self._affiliation_map = self._build_affiliation_map()
        self._logger.info(f"患者归属映射构建完成，共 {len(self._affiliation_map)} 名患者")
        return self

    def _build_affiliation_map(self) -> Dict[str, Dict]:
        """
        构建患者科室归属映射表

        规则：以开药次数最多的科室作为该患者的归属科室
        如果次数相同，则优先选择住院科室

        Returns:
            Dict: 患者ID -> 归属科室信息
        """
        if self._orders is None:
            raise ValueError("请先调用 fit() 方法加载数据")

        # 按患者和科室分组，统计开药次数
        patient_dept_counts = self._orders.groupby(
            ['patient_id', 'department_code', 'department_name']
        ).size().reset_index(name='order_count')

        # 住院记录权重更高（乘以2），使得住院科室更易成为归属科室
        patient_dept_counts['weighted_count'] = patient_dept_counts.apply(
            lambda row: row['order_count'] * 2 if
                (self._orders[
                    (self._orders['patient_id'] == row['patient_id']) &
                    (self._orders['department_code'] == row['department_code'])
                ]['patient_type'] == '住院').any()
                else row['order_count'],
            axis=1
        )

        # 对每个患者，找出加权次数最多的科室
        affiliation_map = {}
        for patient_id in patient_dept_counts['patient_id'].unique():
            patient_records = patient_dept_counts[
                patient_dept_counts['patient_id'] == patient_id
            ]
            # 按加权次数降序，相同则按原始次数降序
            patient_records = patient_records.sort_values(
                ['weighted_count', 'order_count'],
                ascending=[False, False]
            )
            top_record = patient_records.iloc[0]

            # 获取该患者的患者类型分布
            patient_types = self._orders[
                self._orders['patient_id'] == patient_id
            ]['patient_type'].value_counts()

            # 判断该患者的主要类型
            primary_type = patient_types.index[0] if len(patient_types) > 0 else '门诊'

            # 获取该患者的总就诊次数
            total_visits = self._orders[
                self._orders['patient_id'] == patient_id
            ]['visit_id'].nunique()

            affiliation_map[patient_id] = {
                'patient_id': patient_id,
                'affiliated_department_code': top_record['department_code'],
                'affiliated_department_name': top_record['department_name'],
                'primary_patient_type': primary_type,
                'total_visits': total_visits,
                'order_count': top_record['order_count'],
                'weighted_count': top_record['weighted_count']
            }

        return affiliation_map

    def build_affiliation_map(self) -> Dict[str, Dict]:
        """
        构建患者科室归属映射表（外部调用接口）

        Returns:
            Dict: 患者ID -> 归属科室信息
        """
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()
        return self._affiliation_map

    def get_patient_department(self, patient_id: str) -> Optional[Dict]:
        """
        获取指定患者的归属科室

        Args:
            patient_id: 患者ID

        Returns:
            Dict: 包含患者归属科室信息的字典，若不存在返回 None
        """
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()

        return self._affiliation_map.get(patient_id)

    def get_affiliation_dataframe(self) -> pd.DataFrame:
        """
        获取患者归属表的 DataFrame 格式

        Returns:
            DataFrame: 患者归属表
        """
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()

        data = list(self._affiliation_map.values())
        return pd.DataFrame(data)

    def get_patient_cross_dept_visits(self, patient_id: str) -> pd.DataFrame:
        """
        获取指定患者在非归属科室的开药记录

        Args:
            patient_id: 患者ID

        Returns:
            DataFrame: 该患者在非归属科室的开药记录
        """
        if self._orders is None:
            raise ValueError("请先调用 fit() 方法加载数据")
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()

        affiliation = self._affiliation_map.get(patient_id)
        if affiliation is None:
            return pd.DataFrame()

        patient_orders = self._orders[self._orders['patient_id'] == patient_id]
        cross_dept_orders = patient_orders[
            patient_orders['department_code'] != affiliation['affiliated_department_code']
        ]

        return cross_dept_orders

    def get_department_patient_stats(self) -> pd.DataFrame:
        """
        获取各科室的患者归属统计

        Returns:
            DataFrame: 各科室归属患者统计
        """
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()

        affiliation_df = self.get_affiliation_dataframe()

        stats = affiliation_df.groupby(
            ['affiliated_department_code', 'affiliated_department_name']
        ).agg(
            patient_count=('patient_id', 'count'),
            inpatient_count=('primary_patient_type',
                           lambda x: (x == '住院').sum()),
            outpatient_count=('primary_patient_type',
                            lambda x: (x == '门诊').sum()),
            total_visits=('total_visits', 'sum'),
            avg_visits_per_patient=('total_visits', 'mean')
        ).reset_index()

        stats = stats.sort_values('patient_count', ascending=False)
        return stats

    def save_affiliation_table(self, output_path: str) -> str:
        """
        保存患者归属表到 CSV 文件

        Args:
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        if self._affiliation_map is None:
            self._affiliation_map = self._build_affiliation_map()

        affiliation_df = self.get_affiliation_dataframe()

        # 确保输出目录存在
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        affiliation_df.to_csv(output_path, index=False, encoding='utf-8-sig')
        return str(output_path)

    @staticmethod
    def is_inpatient_visit(visit_id: str) -> bool:
        """
        根据 visit_id 前缀判断是否住院患者

        Args:
            visit_id: 就诊ID

        Returns:
            bool: True 表示住院，False 表示门诊
        """
        # I开头表示住院，M开头表示门诊
        return visit_id.upper().startswith('I')

    @staticmethod
    def is_outpatient_visit(visit_id: str) -> bool:
        """
        根据 visit_id 前缀判断是否门诊患者

        Args:
            visit_id: 就诊ID

        Returns:
            bool: True 表示门诊，False 表示住院
        """
        return visit_id.upper().startswith('M')
