"""
医生跨科室开药异常检测模块
识别医生为非归属科室患者开药的可疑行为
"""

import pandas as pd
from typing import Optional, Dict
from pathlib import Path


class AnomalyDetector:
    """医生跨科室开药异常检测器"""

    def __init__(self, orders: Optional[pd.DataFrame] = None,
                 affiliation_map: Optional[Dict[str, Dict]] = None):
        """
        初始化异常检测器

        Args:
            orders: 医嘱 DataFrame
            affiliation_map: 患者归属科室映射表
        """
        self._orders: Optional[pd.DataFrame] = orders
        self._affiliation_map: Optional[Dict[str, Dict]] = affiliation_map
        self._cross_dept_records: Optional[pd.DataFrame] = None
        self._doctor_cross_dept_stats: Optional[pd.DataFrame] = None

    def set_orders(self, orders: pd.DataFrame) -> 'AnomalyDetector':
        """
        设置医嘱数据

        Args:
            orders: 医嘱 DataFrame

        Returns:
            self: 返回自身以支持链式调用
        """
        self._orders = orders.copy()
        self._cross_dept_records = None  # 重置缓存
        self._doctor_cross_dept_stats = None
        return self

    def set_affiliation_map(self, affiliation_map: Dict[str, Dict]) -> 'AnomalyDetector':
        """
        设置患者归属科室映射表

        Args:
            affiliation_map: 患者ID -> 归属科室信息

        Returns:
            self: 返回自身以支持链式调用
        """
        self._affiliation_map = affiliation_map
        return self

    def detect_cross_dept_prescriptions(
        self,
        orders: Optional[pd.DataFrame] = None,
        affiliation_map: Optional[Dict[str, Dict]] = None
    ) -> pd.DataFrame:
        """
        识别所有跨科室开药记录

        规则：如果医生开药的科室与该患者的归属科室不一致，则为跨科室开药

        Args:
            orders: 医嘱 DataFrame（可选，使用已设置的 orders）
            affiliation_map: 患者归属映射表（可选，使用已设置的 affiliation_map）

        Returns:
            DataFrame: 跨科室开药记录，包含列：
            - doctor_id: 医生工号
            - doctor_dept: 医生所在科室
            - patient_id: 患者ID
            - patient_affiliated_dept: 患者归属科室
            - order_dept: 开药科室
            - is_cross_dept: 是否跨科
        """
        if orders is not None:
            self._orders = orders.copy()
        if affiliation_map is not None:
            self._affiliation_map = affiliation_map

        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")
        if self._affiliation_map is None:
            raise ValueError("请先设置患者归属映射表 (set_affiliation_map)")

        # 创建患者归属科室 lookup
        patient_affiliated_dept = {
            pid: info['affiliated_department_code']
            for pid, info in self._affiliation_map.items()
        }

        # 为每条医嘱标记患者归属科室
        orders_with_affiliation = self._orders.copy()
        orders_with_affiliation['patient_affiliated_dept'] = (
            orders_with_affiliation['patient_id'].map(patient_affiliated_dept)
        )

        # 判断是否跨科室开药
        orders_with_affiliation['is_cross_dept'] = (
            orders_with_affiliation['department_code'] !=
            orders_with_affiliation['patient_affiliated_dept']
        )

        # 筛选跨科室开药记录
        cross_dept = orders_with_affiliation[orders_with_affiliation['is_cross_dept']].copy()

        # 添加医生所在科室信息
        doctor_dept_map = self._orders.groupby('doctor_id')['department_code'].first().to_dict()
        cross_dept['doctor_dept'] = cross_dept['doctor_id'].map(doctor_dept_map)

        # 重命名列以更清晰
        cross_dept = cross_dept.rename(columns={
            'department_code': 'order_dept',
            'department_name': 'order_dept_name'
        })

        self._cross_dept_records = cross_dept

        return cross_dept

    def calculate_cross_dept_index(
        self,
        doctor_id: Optional[str] = None
    ) -> float:
        """
        计算医生的跨科开药指数

        公式：跨科开药指数 = 跨科开药量 / 总开药量

        Args:
            doctor_id: 医生工号（可选）

        Returns:
            float: 跨科开药指数（0-1之间），或 doctor_id 为 None 时返回 dict
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据")

        # 如果还没有检测过跨科室记录，先执行检测
        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        # 计算每个医生的跨科开药统计
        if self._doctor_cross_dept_stats is None:
            self._compute_doctor_cross_dept_stats()

        if doctor_id is None:
            # 返回所有医生的跨科指数
            return self._doctor_cross_dept_stats.set_index('doctor_id')['cross_dept_index'].to_dict()

        # 返回指定医生的跨科指数
        stats = self._doctor_cross_dept_stats
        if stats is None or doctor_id not in stats['doctor_id'].values:
            return 0.0

        return float(stats[stats['doctor_id'] == doctor_id]['cross_dept_index'].iloc[0])

    def _compute_doctor_cross_dept_stats(self) -> pd.DataFrame:
        """
        计算每个医生的跨科开药统计

        Returns:
            DataFrame: 医生跨科开药统计
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据")

        # 计算每个医生的总开药量
        doctor_total_orders = self._orders.groupby('doctor_id').size().reset_index(name='total_orders')

        # 计算每个医生的跨科开药量
        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        cross_dept_by_doctor = self._cross_dept_records.groupby('doctor_id').size().reset_index(name='cross_dept_orders')

        # 合并
        stats = doctor_total_orders.merge(
            cross_dept_by_doctor,
            on='doctor_id',
            how='left'
        )
        stats['cross_dept_orders'] = stats['cross_dept_orders'].fillna(0).astype(int)

        # 计算跨科开药指数
        stats['cross_dept_index'] = (
            stats['cross_dept_orders'] / stats['total_orders']
        ).round(4)

        # 获取医生所在科室
        doctor_dept = self._orders.groupby('doctor_id')['department_name'].first().reset_index()
        doctor_dept = doctor_dept.rename(columns={'department_name': 'doctor_dept_name'})
        stats = stats.merge(doctor_dept, on='doctor_id')

        self._doctor_cross_dept_stats = stats

        return stats

    def get_doctor_cross_dept_report(self) -> pd.DataFrame:
        """
        生成每个医生的跨科开药报告

        Returns:
            DataFrame: 医生跨科开药报告，包含列：
            - doctor_id: 医生工号
            - doctor_dept_name: 医生所在科室
            - total_orders: 总开药量
            - cross_dept_orders: 跨科开药量
            - cross_dept_index: 跨科开药指数
            - unique_patients: 涉及患者数
            - unique_cross_dept_patients: 跨科患者数
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据")

        if self._doctor_cross_dept_stats is None:
            self._compute_doctor_cross_dept_stats()

        stats = self._doctor_cross_dept_stats.copy()

        # 计算涉及的患者数
        patient_by_doctor = self._orders.groupby('doctor_id')['patient_id'].nunique().reset_index()
        patient_by_doctor = patient_by_doctor.rename(columns={'patient_id': 'unique_patients'})

        # 计算跨科患者数
        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        cross_patient_by_doctor = (
            self._cross_dept_records
            .groupby('doctor_id')['patient_id']
            .nunique()
            .reset_index(name='unique_cross_dept_patients')
        )

        # 合并
        stats = stats.merge(patient_by_doctor, on='doctor_id', how='left')
        stats = stats.merge(cross_patient_by_doctor, on='doctor_id', how='left')
        stats['unique_cross_dept_patients'] = stats['unique_cross_dept_patients'].fillna(0).astype(int)

        # 按跨科开药指数降序排列
        stats = stats.sort_values('cross_dept_index', ascending=False)

        return stats

    def get_high_risk_doctors(self, threshold: float = 0.3) -> pd.DataFrame:
        """
        筛选跨科开药指数超过阈值的医生

        Args:
            threshold: 跨科开药指数阈值，默认 0.3

        Returns:
            DataFrame: 高风险医生列表
        """
        report = self.get_doctor_cross_dept_report()
        high_risk = report[report['cross_dept_index'] >= threshold].copy()
        high_risk = high_risk.sort_values('cross_dept_index', ascending=False)
        return high_risk

    def get_cross_dept_details(self, doctor_id: str) -> pd.DataFrame:
        """
        获取指定医生的跨科开药明细

        Args:
            doctor_id: 医生工号

        Returns:
            DataFrame: 该医生的跨科开药明细
        """
        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        return self._cross_dept_records[
            self._cross_dept_records['doctor_id'] == doctor_id
        ].copy()

    def get_cross_dept_by_department(self) -> pd.DataFrame:
        """
        按科室统计跨科开药情况

        Returns:
            DataFrame: 科室维度的跨科开药统计
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据")

        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        # 按开药科室统计
        dept_stats = self._cross_dept_records.groupby(
            ['order_dept', 'order_dept_name']
        ).agg(
            cross_dept_orders=('patient_id', 'count'),
            cross_dept_doctors=('doctor_id', 'nunique'),
            cross_dept_patients=('patient_id', 'nunique')
        ).reset_index()

        # 按科室总开药量
        total_by_dept = self._orders.groupby(
            ['department_code', 'department_name']
        ).size().reset_index(name='total_orders')

        # 合并
        dept_stats = dept_stats.merge(
            total_by_dept,
            left_on=['order_dept', 'order_dept_name'],
            right_on=['department_code', 'department_name'],
            how='left'
        )

        dept_stats['cross_dept_ratio'] = (
            dept_stats['cross_dept_orders'] / dept_stats['total_orders']
        ).round(4)

        dept_stats = dept_stats.sort_values('cross_dept_ratio', ascending=False)

        return dept_stats

    def save_cross_dept_records(self, output_path: str) -> str:
        """
        保存跨科室开药记录到 CSV 文件

        Args:
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        if self._cross_dept_records is None:
            if self._affiliation_map is None:
                raise ValueError("请先设置患者归属映射表")
            self.detect_cross_dept_prescriptions()

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        self._cross_dept_records.to_csv(output_path, index=False, encoding='utf-8-sig')
        return str(output_path)
