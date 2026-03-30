"""
发药时间异常检测模块
分析开方时间与发药时间的间隔，识别异常模式
"""

import pandas as pd
from typing import Optional, Dict
from pathlib import Path


class DrugTimingAnalyzer:
    """发药时间异常检测器"""

    def __init__(self, orders: Optional[pd.DataFrame] = None):
        """
        初始化发药时间异常检测器

        Args:
            orders: 医嘱 DataFrame（可选）
        """
        self._orders: Optional[pd.DataFrame] = orders
        self._delay_distribution: Optional[Dict] = None
        self._early_dispense_records: Optional[pd.DataFrame] = None
        self._long_delay_records: Optional[pd.DataFrame] = None

    def set_orders(self, orders: pd.DataFrame) -> 'DrugTimingAnalyzer':
        """
        设置医嘱数据

        Args:
            orders: 医嘱 DataFrame

        Returns:
            self: 返回自身以支持链式调用
        """
        self._orders = orders.copy()
        # 确保日期列是 datetime 类型
        if 'order_time' in self._orders.columns:
            self._orders['order_time'] = pd.to_datetime(self._orders['order_time'])
        if 'dispense_time' in self._orders.columns:
            self._orders['dispense_time'] = pd.to_datetime(self._orders['dispense_time'])
        # 重置缓存
        self._delay_distribution = None
        self._early_dispense_records = None
        self._long_delay_records = None
        return self

    def calculate_dispense_delay(self, order: pd.Series) -> float:
        """
        计算单条记录的发药延迟（小时）

        Args:
            order: 包含 order_time 和 dispense_time 的 Series 或行

        Returns:
            float: 发药延迟小时数，负数表示提前发药
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        order_time = order['order_time']
        dispense_time = order['dispense_time']

        # 计算时间差（小时）
        delay = (dispense_time - order_time).total_seconds() / 3600
        return round(delay, 2)

    def get_delay_distribution(self) -> Dict:
        """
        统计整体发药延迟分布

        Returns:
            Dict: 包含延迟分布统计的字典：
            - mean_delay: 平均延迟（小时）
            - median_delay: 中位数延迟（小时）
            - std_delay: 标准差
            - min_delay: 最小延迟（小时）
            - max_delay: 最大延迟（小时）
            - delay_percentiles: 百分位数（25%, 50%, 75%, 90%, 95%, 99%）
            - normal_ratio: 正常比例（0-48小时内）
            - early_ratio: 提前发药比例
            - long_delay_ratio: 长期延迟比例（>48小时）
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        # 计算所有记录的发药延迟
        delays = []
        for _, row in self._orders.iterrows():
            delay = self.calculate_dispense_delay(row)
            delays.append(delay)

        delays_series = pd.Series(delays)

        # 统计各项指标
        result = {
            'mean_delay': round(delays_series.mean(), 2),
            'median_delay': round(delays_series.median(), 2),
            'std_delay': round(delays_series.std(), 2),
            'min_delay': round(delays_series.min(), 2),
            'max_delay': round(delays_series.max(), 2),
            'total_count': len(delays_series),
        }

        # 计算百分位数
        percentiles = [25, 50, 75, 90, 95, 99]
        result['delay_percentiles'] = {}
        for p in percentiles:
            result['delay_percentiles'][f'p{p}'] = round(delays_series.quantile(p / 100), 2)

        # 计算各类型比例
        # 正常：0-48小时
        normal_count = len(delays_series[(delays_series >= 0) & (delays_series <= 48)])
        # 提前发药：<0
        early_count = len(delays_series[delays_series < 0])
        # 长期延迟：>48小时
        long_delay_count = len(delays_series[delays_series > 48])

        result['normal_count'] = normal_count
        result['early_count'] = early_count
        result['long_delay_count'] = long_delay_count
        result['normal_ratio'] = round(normal_count / len(delays_series), 4)
        result['early_ratio'] = round(early_count / len(delays_series), 4)
        result['long_delay_ratio'] = round(long_delay_count / len(delays_series), 4)

        self._delay_distribution = result
        return result

    def detect_early_dispense(self) -> pd.DataFrame:
        """
        检测发药时间早于开方时间的异常

        Returns:
            DataFrame: 提前发药记录，包含列：
            - doctor_id: 医生工号
            - department_name: 科室名称
            - patient_id: 患者ID
            - drug_name: 药品名称
            - order_time: 开方时间
            - dispense_time: 发药时间
            - early_hours: 提前发药小时数（负数）
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        early_records = []
        for _, row in self._orders.iterrows():
            delay = self.calculate_dispense_delay(row)
            if delay < 0:
                early_record = {
                    'doctor_id': row['doctor_id'],
                    'department_name': row['department_name'],
                    'patient_id': row['patient_id'],
                    'drug_name': row['drug_name'],
                    'order_time': row['order_time'],
                    'dispense_time': row['dispense_time'],
                    'early_hours': delay  # 负数表示提前
                }
                early_records.append(early_record)

        if early_records:
            result = pd.DataFrame(early_records)
            result = result.sort_values('early_hours', ascending=True)
        else:
            result = pd.DataFrame(columns=[
                'doctor_id', 'department_name', 'patient_id', 'drug_name',
                'order_time', 'dispense_time', 'early_hours'
            ])

        self._early_dispense_records = result
        return result

    def detect_long_delay_orders(self, threshold_hours: float = 48) -> pd.DataFrame:
        """
        检测超过阈值的延迟开药

        Args:
            threshold_hours: 延迟阈值（小时），默认 48

        Returns:
            DataFrame: 延迟开药记录，包含列：
            - doctor_id: 医生工号
            - department_name: 科室名称
            - patient_id: 患者ID
            - drug_name: 药品名称
            - order_time: 开方时间
            - dispense_time: 发药时间
            - delay_hours: 延迟小时数
            - delay_level: 延迟级别（'warning': 48-72h, 'serious': 72-120h, 'critical': >120h）
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        long_delay_records = []
        for _, row in self._orders.iterrows():
            delay = self.calculate_dispense_delay(row)
            if delay > threshold_hours:
                # 确定延迟级别
                if delay > 120:
                    delay_level = 'critical'
                elif delay > 72:
                    delay_level = 'serious'
                else:
                    delay_level = 'warning'

                long_record = {
                    'doctor_id': row['doctor_id'],
                    'department_name': row['department_name'],
                    'patient_id': row['patient_id'],
                    'drug_name': row['drug_name'],
                    'order_time': row['order_time'],
                    'dispense_time': row['dispense_time'],
                    'delay_hours': delay,
                    'delay_level': delay_level
                }
                long_delay_records.append(long_record)

        if long_delay_records:
            result = pd.DataFrame(long_delay_records)
            # 按延迟时间降序排列
            result = result.sort_values('delay_hours', ascending=False)
        else:
            result = pd.DataFrame(columns=[
                'doctor_id', 'department_name', 'patient_id', 'drug_name',
                'order_time', 'dispense_time', 'delay_hours', 'delay_level'
            ])

        self._long_delay_records = result
        return result

    def get_timing_report(self) -> Dict:
        """
        生成发药时间异常报告

        Returns:
            Dict: 包含以下内容的报告字典：
            - summary: 总体统计
            - delay_distribution: 延迟分布统计
            - early_dispense: 提前发药统计（医生维度）
            - long_delay: 延迟开药统计（医生维度）
            - timing_anomalies_by_doctor: 医生维度的可疑度评分
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        report = {
            'summary': {
                'total_orders': len(self._orders),
            },
            'delay_distribution': self.get_delay_distribution(),
            'early_dispense': {},
            'long_delay': {},
            'timing_anomalies_by_doctor': {}
        }

        # 获取提前发药记录
        early_df = self.detect_early_dispense()
        if len(early_df) > 0:
            early_by_doctor = early_df.groupby('doctor_id').agg(
                early_order_count=('doctor_id', 'count'),
                avg_early_hours=('early_hours', 'mean'),
                max_early_hours=('early_hours', 'min')  # 最严重的提前发药
            ).reset_index()
            early_by_doctor = early_by_doctor.sort_values('early_order_count', ascending=False)
            report['early_dispense'] = {
                'total_early_orders': len(early_df),
                'early_doctors': len(early_by_doctor),
                'by_doctor': early_by_doctor.to_dict('records')
            }
        else:
            report['early_dispense'] = {
                'total_early_orders': 0,
                'early_doctors': 0,
                'by_doctor': []
            }

        # 获取延迟开药记录
        long_delay_df = self.detect_long_delay_orders(threshold_hours=48)
        if len(long_delay_df) > 0:
            long_by_doctor = long_delay_df.groupby('doctor_id').agg(
                long_delay_order_count=('doctor_id', 'count'),
                avg_delay_hours=('delay_hours', 'mean'),
                max_delay_hours=('delay_hours', 'max')
            ).reset_index()
            long_by_doctor = long_by_doctor.sort_values('long_delay_order_count', ascending=False)
            report['long_delay'] = {
                'total_long_delay_orders': len(long_delay_df),
                'long_delay_doctors': len(long_by_doctor),
                'by_doctor': long_by_doctor.to_dict('records')
            }
        else:
            report['long_delay'] = {
                'total_long_delay_orders': 0,
                'long_delay_doctors': 0,
                'by_doctor': []
            }

        # 计算医生维度的可疑度评分（仅基于时间异常）
        # 评分规则：提前发药计数 * 2 + 延迟发药计数 * 1，满分100
        doctor_scores = {}
        all_doctors = self._orders['doctor_id'].unique()

        for doctor_id in all_doctors:
            doctor_orders = self._orders[self._orders['doctor_id'] == doctor_id]

            # 该医生的提前发药计数
            early_count = len(early_df[early_df['doctor_id'] == doctor_id]) if len(early_df) > 0 else 0

            # 该医生的延迟发药计数
            long_count = len(long_delay_df[long_delay_df['doctor_id'] == doctor_id]) if len(long_delay_df) > 0 else 0

            # 计算评分（考虑医生总开药量）
            total_orders = len(doctor_orders)
            timing_score = min(100, (early_count * 2 + long_count) / total_orders * 100) if total_orders > 0 else 0

            doctor_scores[doctor_id] = {
                'doctor_id': doctor_id,
                'total_orders': total_orders,
                'early_count': early_count,
                'long_delay_count': long_count,
                'timing_score': round(timing_score, 2)
            }

        report['timing_anomalies_by_doctor'] = doctor_scores

        return report

    def get_doctor_timing_details(self, doctor_id: str) -> Dict:
        """
        获取指定医生的发药时间详情

        Args:
            doctor_id: 医生工号

        Returns:
            Dict: 该医生的发药时间统计
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        doctor_orders = self._orders[self._orders['doctor_id'] == doctor_id].copy()

        if len(doctor_orders) == 0:
            return {'error': f'医生 {doctor_id} 不存在'}

        # 计算该医生的延迟统计
        delays = []
        for _, row in doctor_orders.iterrows():
            delay = self.calculate_dispense_delay(row)
            delays.append(delay)

        delays_series = pd.Series(delays)

        result = {
            'doctor_id': doctor_id,
            'department_name': doctor_orders.iloc[0]['department_name'],
            'total_orders': len(doctor_orders),
            'mean_delay': round(delays_series.mean(), 2),
            'median_delay': round(delays_series.median(), 2),
            'min_delay': round(delays_series.min(), 2),
            'max_delay': round(delays_series.max(), 2),
            'early_count': len(delays_series[delays_series < 0]),
            'normal_count': len(delays_series[(delays_series >= 0) & (delays_series <= 48)]),
            'long_delay_count': len(delays_series[delays_series > 48])
        }

        # 获取该医生的提前发药明细
        early_df = self.detect_early_dispense()
        if len(early_df) > 0:
            result['early_details'] = early_df[early_df['doctor_id'] == doctor_id].to_dict('records')
        else:
            result['early_details'] = []

        # 获取该医生的延迟开药明细
        long_delay_df = self.detect_long_delay_orders(threshold_hours=48)
        if len(long_delay_df) > 0:
            result['long_delay_details'] = long_delay_df[long_delay_df['doctor_id'] == doctor_id].to_dict('records')
        else:
            result['long_delay_details'] = []

        return result

    def save_timing_report(self, output_path: str) -> str:
        """
        保存发药时间异常报告到 CSV 文件

        Args:
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 合并提前发药和延迟开药记录
        early_df = self.detect_early_dispense()
        long_delay_df = self.detect_long_delay_orders(threshold_hours=48)

        # 创建综合报告
        all_anomalies = []

        if len(early_df) > 0:
            for _, row in early_df.iterrows():
                all_anomalies.append({
                    'anomaly_type': 'early_dispense',
                    'doctor_id': row['doctor_id'],
                    'department_name': row['department_name'],
                    'patient_id': row['patient_id'],
                    'drug_name': row['drug_name'],
                    'order_time': row['order_time'],
                    'dispense_time': row['dispense_time'],
                    'delay_hours': row['early_hours']
                })

        if len(long_delay_df) > 0:
            for _, row in long_delay_df.iterrows():
                all_anomalies.append({
                    'anomaly_type': 'long_delay',
                    'doctor_id': row['doctor_id'],
                    'department_name': row['department_name'],
                    'patient_id': row['patient_id'],
                    'drug_name': row['drug_name'],
                    'order_time': row['order_time'],
                    'dispense_time': row['dispense_time'],
                    'delay_hours': row['delay_hours']
                })

        if all_anomalies:
            result_df = pd.DataFrame(all_anomalies)
            result_df = result_df.sort_values('delay_hours')
        else:
            result_df = pd.DataFrame(columns=[
                'anomaly_type', 'doctor_id', 'department_name', 'patient_id',
                'drug_name', 'order_time', 'dispense_time', 'delay_hours'
            ])

        result_df.to_csv(output_path, index=False, encoding='utf-8-sig')
        return str(output_path)