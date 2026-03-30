"""
综合风险评分模块
综合所有异常检测结果，为每位医生计算可疑度评分（0-100分）
权重设定：跨科开药指数(40%) + 发药时间异常(30%) + 关联规则异常(30%)
"""

import pandas as pd
from typing import Optional, Dict


class RiskScorer:
    """医生综合风险评分器"""

    # 权重配置
    DEFAULT_WEIGHTS = {
        'cross_dept': 0.4,      # 跨科开药指数权重
        'timing': 0.3,          # 发药时间异常权重
        'association': 0.3      # 关联规则异常权重
    }

    def __init__(
        self,
        orders: Optional[pd.DataFrame] = None,
        cross_dept_index: Optional[Dict[str, float]] = None,
        timing_anomalies: Optional[Dict[str, Dict]] = None,
        association_anomalies: Optional[Dict[str, float]] = None,
        weights: Optional[Dict[str, float]] = None
    ):
        """
        初始化风险评分器

        Args:
            orders: 医嘱 DataFrame
            cross_dept_index: 医生跨科开药指数 dict {doctor_id: index}
            timing_anomalies: 医生发药时间异常 dict {doctor_id: {timing_score, ...}}
            association_anomalies: 医生关联规则异常评分 dict {doctor_id: score}
            weights: 权重配置 dict
        """
        self._orders: Optional[pd.DataFrame] = orders
        self._cross_dept_index: Optional[Dict[str, float]] = cross_dept_index
        self._timing_anomalies: Optional[Dict[str, Dict]] = timing_anomalies
        self._association_anomalies: Optional[Dict[str, float]] = association_anomalies
        self._weights: Dict[str, float] = weights or self.DEFAULT_WEIGHTS.copy()
        self._doctor_risk_scores: Optional[pd.DataFrame] = None

    def set_orders(self, orders: pd.DataFrame) -> 'RiskScorer':
        """
        设置医嘱数据

        Args:
            orders: 医嘱 DataFrame

        Returns:
            self: 返回自身以支持链式调用
        """
        self._orders = orders.copy()
        self._doctor_risk_scores = None
        return self

    def set_cross_dept_index(self, cross_dept_index: Dict[str, float]) -> 'RiskScorer':
        """
        设置跨科开药指数

        Args:
            cross_dept_index: {doctor_id: index} 字典

        Returns:
            self
        """
        self._cross_dept_index = cross_dept_index
        self._doctor_risk_scores = None
        return self

    def set_timing_anomalies(self, timing_anomalies: Dict[str, Dict]) -> 'RiskScorer':
        """
        设置发药时间异常数据

        Args:
            timing_anomalies: {doctor_id: {timing_score, ...}} 字典

        Returns:
            self
        """
        self._timing_anomalies = timing_anomalies
        self._doctor_risk_scores = None
        return self

    def set_association_anomalies(self, association_anomalies: Dict[str, float]) -> 'RiskScorer':
        """
        设置关联规则异常评分

        Args:
            association_anomalies: {doctor_id: score} 字典

        Returns:
            self
        """
        self._association_anomalies = association_anomalies
        self._doctor_risk_scores = None
        return self

    def set_weights(self, weights: Dict[str, float]) -> 'RiskScorer':
        """
        设置评分权重

        Args:
            weights: 权重配置，键为 'cross_dept', 'timing', 'association'

        Returns:
            self
        """
        total = sum(weights.values())
        if abs(total - 1.0) > 0.001:
            raise ValueError(f"权重之和必须为1，当前为{total}")
        self._weights = weights.copy()
        self._doctor_risk_scores = None
        return self

    def calculate_doctor_risk_score(
        self,
        doctor_id: str,
        cross_dept_index: Optional[float] = None,
        timing_anomalies: Optional[Dict] = None,
        association_anomalies: Optional[float] = None
    ) -> float:
        """
        综合计算单个医生的风险评分

        评分公式：
        risk_score = cross_dept_index * w1 + timing_score * w2 + association_score * w3

        Args:
            doctor_id: 医生工号
            cross_dept_index: 跨科开药指数（0-1），可选
            timing_anomalies: 发药时间异常dict，可选
            association_anomalies: 关联规则异常评分（0-1），可选

        Returns:
            float: 风险评分（0-100）
        """
        # 获取各维度数据
        if cross_dept_index is None:
            if self._cross_dept_index is None:
                cross_dept_val = 0.0
            else:
                cross_dept_val = self._cross_dept_index.get(doctor_id, 0.0)
        else:
            cross_dept_val = cross_dept_index

        if timing_anomalies is None:
            if self._timing_anomalies is None:
                timing_val = 0.0
            else:
                timing_info = self._timing_anomalies.get(doctor_id, {})
                timing_val = timing_info.get('timing_score', 0.0)
        else:
            timing_val = timing_anomalies.get('timing_score', 0.0)

        if association_anomalies is None:
            if self._association_anomalies is None:
                assoc_val = 0.0
            else:
                assoc_val = self._association_anomalies.get(doctor_id, 0.0)
        else:
            assoc_val = association_anomalies

        # 标准化到0-1范围（timing_score可能已经超过100，需要归一化）
        timing_val_normalized = min(timing_val / 100.0, 1.0)

        # 计算加权风险评分（0-100）
        risk_score = (
            cross_dept_val * self._weights['cross_dept'] +
            timing_val_normalized * self._weights['timing'] +
            assoc_val * self._weights['association']
        ) * 100.0

        return round(risk_score, 2)

    def calculate_all_risk_scores(self) -> pd.DataFrame:
        """
        计算所有医生的风险评分

        Returns:
            DataFrame: 包含所有医生的风险评分及分项得分
        """
        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        # 获取所有医生ID
        all_doctors = self._orders['doctor_id'].unique()

        results = []
        for doctor_id in all_doctors:
            # 获取该医生的基本信息
            doctor_orders = self._orders[self._orders['doctor_id'] == doctor_id]
            doctor_dept = doctor_orders.iloc[0]['department_name']
            total_orders = len(doctor_orders)

            # 计算各项得分
            cross_dept_val = 0.0
            if self._cross_dept_index is not None:
                cross_dept_val = self._cross_dept_index.get(doctor_id, 0.0)

            timing_info = {}
            timing_val = 0.0
            if self._timing_anomalies is not None:
                timing_info = self._timing_anomalies.get(doctor_id, {})
                timing_val = timing_info.get('timing_score', 0.0)

            assoc_val = 0.0
            if self._association_anomalies is not None:
                assoc_val = self._association_anomalies.get(doctor_id, 0.0)

            # 计算综合风险评分
            risk_score = self.calculate_doctor_risk_score(
                doctor_id, cross_dept_val, timing_info, assoc_val
            )

            results.append({
                'doctor_id': doctor_id,
                'department_name': doctor_dept,
                'total_orders': total_orders,
                'cross_dept_index': round(cross_dept_val, 4),
                'cross_dept_score': round(cross_dept_val * self._weights['cross_dept'] * 100, 2),
                'timing_score': round(timing_val, 2),
                'timing_score_contrib': round(min(timing_val / 100.0, 1.0) * self._weights['timing'] * 100, 2),
                'association_score': round(assoc_val * 100, 2),
                'association_score_contrib': round(assoc_val * self._weights['association'] * 100, 2),
                'risk_score': risk_score,
                'risk_level': self._get_risk_level(risk_score)
            })

        df = pd.DataFrame(results)
        df = df.sort_values('risk_score', ascending=False)
        self._doctor_risk_scores = df
        return df

    def _get_risk_level(self, risk_score: float) -> str:
        """
        根据风险评分确定风险等级

        Args:
            risk_score: 风险评分（0-100）

        Returns:
            str: 风险等级
        """
        if risk_score >= 80:
            return '极高风险'
        elif risk_score >= 60:
            return '高风险'
        elif risk_score >= 40:
            return '中等风险'
        elif risk_score >= 20:
            return '低风险'
        else:
            return '正常'

    def get_top_risk_doctors(self, n: int = 10) -> pd.DataFrame:
        """
        返回风险最高的N名医生

        Args:
            n: 返回数量，默认10

        Returns:
            DataFrame: 高风险医生列表
        """
        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        return self._doctor_risk_scores.head(n).copy()

    def get_department_risk_summary(self) -> pd.DataFrame:
        """
        按科室汇总风险评分

        Returns:
            DataFrame: 科室维度的风险汇总
        """
        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        # 按科室分组统计
        dept_summary = self._doctor_risk_scores.groupby('department_name').agg(
            doctor_count=('doctor_id', 'count'),
            avg_risk_score=('risk_score', 'mean'),
            max_risk_score=('risk_score', 'max'),
            min_risk_score=('risk_score', 'min'),
            median_risk_score=('risk_score', 'median'),
            total_orders=('total_orders', 'sum'),
            high_risk_doctor_count=(
                'risk_score',
                lambda x: len(x[x >= 60])
            ),
            medium_risk_doctor_count=(
                'risk_score',
                lambda x: len(x[(x >= 40) & (x < 60)])
            )
        ).reset_index()

        # 计算科室风险评分（考虑医生数量和平均风险）
        dept_summary['dept_risk_score'] = (
            dept_summary['avg_risk_score'] * 0.6 +
            (dept_summary['high_risk_doctor_count'] / dept_summary['doctor_count'] * 100) * 0.4
        ).round(2)

        dept_summary = dept_summary.sort_values('dept_risk_score', ascending=False)

        return dept_summary

    def get_risk_distribution(self) -> Dict:
        """
        返回风险评分分布统计

        Returns:
            Dict: 包含分布统计的字典
        """
        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        scores = self._doctor_risk_scores['risk_score']

        result = {
            'total_doctors': len(scores),
            'mean_score': round(scores.mean(), 2),
            'median_score': round(scores.median(), 2),
            'std_score': round(scores.std(), 2),
            'min_score': round(scores.min(), 2),
            'max_score': round(scores.max(), 2),
            'percentiles': {}
        }

        # 计算百分位数
        for p in [25, 50, 75, 90, 95, 99]:
            result['percentiles'][f'p{p}'] = round(scores.quantile(p / 100), 2)

        # 计算各风险等级分布
        risk_levels = ['极高风险', '高风险', '中等风险', '低风险', '正常']
        for level in risk_levels:
            count = len(self._doctor_risk_scores[
                self._doctor_risk_scores['risk_level'] == level
            ])
            result[f'{level}_count'] = count
            result[f'{level}_ratio'] = round(count / len(scores), 4)

        return result

    def get_doctor_risk_detail(self, doctor_id: str) -> Dict:
        """
        获取指定医生的详细风险评分

        Args:
            doctor_id: 医生工号

        Returns:
            Dict: 该医生的详细风险评分
        """
        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        doctor_row = self._doctor_risk_scores[
            self._doctor_risk_scores['doctor_id'] == doctor_id
        ]

        if len(doctor_row) == 0:
            return {'error': f'医生 {doctor_id} 不存在'}

        row = doctor_row.iloc[0]

        return {
            'doctor_id': row['doctor_id'],
            'department_name': row['department_name'],
            'total_orders': row['total_orders'],
            'risk_score': row['risk_score'],
            'risk_level': row['risk_level'],
            'score_breakdown': {
                'cross_dept': {
                    'value': row['cross_dept_index'],
                    'score': row['cross_dept_score'],
                    'weight': self._weights['cross_dept']
                },
                'timing': {
                    'value': row['timing_score'],
                    'score': row['timing_score_contrib'],
                    'weight': self._weights['timing']
                },
                'association': {
                    'value': row['association_score'] / 100,
                    'score': row['association_score_contrib'],
                    'weight': self._weights['association']
                }
            }
        }

    def get_correlation_analysis(self) -> Dict:
        """
        分析各风险因素之间的相关性

        Returns:
            Dict: 相关性分析结果
        """
        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        df = self._doctor_risk_scores

        # 计算相关系数
        corr_cross_timing = df['cross_dept_index'].corr(df['timing_score'] / 100)
        corr_cross_assoc = df['cross_dept_index'].corr(df['association_score'] / 100)
        corr_timing_assoc = (df['timing_score'] / 100).corr(df['association_score'] / 100)

        return {
            'cross_dept_vs_timing': round(corr_cross_timing, 4),
            'cross_dept_vs_association': round(corr_cross_assoc, 4),
            'timing_vs_association': round(corr_timing_assoc, 4),
            'interpretation': self._interpret_correlation(corr_cross_timing, corr_cross_assoc, corr_timing_assoc)
        }

    def _interpret_correlation(self, c1: float, c2: float, c3: float) -> str:
        """
        解释相关性分析结果
        """
        interpretations = []
        if abs(c1) > 0.5:
            interpretations.append("跨科开药与时间异常存在较强相关性")
        if abs(c2) > 0.5:
            interpretations.append("跨科开药与关联规则异常存在较强相关性")
        if abs(c3) > 0.5:
            interpretations.append("时间异常与关联规则异常存在较强相关性")

        if not interpretations:
            return "各风险因素相对独立，无明显相关性"
        return "; ".join(interpretations)

    def save_risk_report(self, output_path: str) -> str:
        """
        保存风险评分报告到CSV文件

        Args:
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        from pathlib import Path

        if self._doctor_risk_scores is None:
            self.calculate_all_risk_scores()

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        self._doctor_risk_scores.to_csv(output_path, index=False, encoding='utf-8-sig')
        return str(output_path)
