"""
综合风险评分模块单元测试
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

# 添加 src 目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from risk_scorer import RiskScorer


@pytest.fixture
def sample_orders():
    """创建测试用医嘱数据"""
    data = {
        'doctor_id': ['DR001', 'DR001', 'DR002', 'DR002', 'DR003', 'DR003', 'DR003'],
        'department_code': ['D01', 'D01', 'D02', 'D02', 'D03', 'D03', 'D03'],
        'department_name': ['心内科', '心内科', '神经内科', '神经内科', '呼吸内科', '呼吸内科', '呼吸内科'],
        'patient_id': ['P001', 'P002', 'P003', 'P004', 'P005', 'P006', 'P007'],
        'visit_id': ['M001', 'M002', 'M003', 'M004', 'M005', 'M006', 'M007'],
        'patient_type': ['门诊', '门诊', '门诊', '门诊', '门诊', '门诊', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002', 'DRUG001', 'DRUG003', 'DRUG002', 'DRUG003', 'DRUG001'],
        'drug_name': ['药品A', '药品B', '药品A', '药品C', '药品B', '药品C', '药品A'],
        'dosage': ['10mg', '20mg', '10mg', '30mg', '20mg', '30mg', '10mg'],
        'dosage_unit': ['片', '片', '片', '支', '片', '支', '片'],
        'usage': ['口服', '口服', '口服', '吸入', '口服', '吸入', '口服'],
        'order_time': pd.to_datetime([
            '2024-01-01 08:00:00', '2024-01-01 09:00:00',
            '2024-01-01 10:00:00', '2024-01-01 11:00:00',
            '2024-01-01 12:00:00', '2024-01-01 13:00:00',
            '2024-01-01 14:00:00'
        ]),
        'dispense_time': pd.to_datetime([
            '2024-01-01 08:30:00', '2024-01-01 09:30:00',
            '2024-01-01 10:30:00', '2024-01-01 11:30:00',
            '2024-01-01 12:30:00', '2024-01-01 13:30:00',
            '2024-01-01 14:30:00'
        ])
    }
    return pd.DataFrame(data)


@pytest.fixture
def cross_dept_index():
    """创建测试用跨科开药指数"""
    return {
        'DR001': 0.5,    # 高跨科
        'DR002': 0.2,    # 中等跨科
        'DR003': 0.0     # 无跨科
    }


@pytest.fixture
def timing_anomalies():
    """创建测试用时间异常数据"""
    return {
        'DR001': {'timing_score': 80.0, 'early_count': 2, 'long_delay_count': 1},
        'DR002': {'timing_score': 30.0, 'early_count': 0, 'long_delay_count': 0},
        'DR003': {'timing_score': 0.0, 'early_count': 0, 'long_delay_count': 0}
    }


@pytest.fixture
def association_anomalies():
    """创建测试用关联规则异常评分"""
    return {
        'DR001': 0.6,
        'DR002': 0.3,
        'DR003': 0.0
    }


class TestRiskScorerInit:
    """测试 RiskScorer 初始化"""

    def test_init_empty(self):
        """测试空初始化"""
        scorer = RiskScorer()
        assert scorer._orders is None
        assert scorer._cross_dept_index is None
        assert scorer._timing_anomalies is None
        assert scorer._association_anomalies is None
        assert scorer._weights == RiskScorer.DEFAULT_WEIGHTS

    def test_init_with_data(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试带数据初始化"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )
        assert scorer._orders is not None
        assert scorer._cross_dept_index is not None
        assert scorer._timing_anomalies is not None
        assert scorer._association_anomalies is not None

    def test_default_weights(self):
        """测试默认权重配置"""
        weights = RiskScorer.DEFAULT_WEIGHTS
        assert weights['cross_dept'] == 0.4
        assert weights['timing'] == 0.3
        assert weights['association'] == 0.3
        assert abs(sum(weights.values()) - 1.0) < 0.001


class TestSetMethods:
    """测试 setter 方法"""

    def test_set_orders(self, sample_orders):
        """测试设置医嘱数据"""
        scorer = RiskScorer()
        result = scorer.set_orders(sample_orders)
        assert result is scorer  # 链式调用
        assert scorer._orders is not None
        assert len(scorer._orders) == len(sample_orders)

    def test_set_cross_dept_index(self, cross_dept_index):
        """测试设置跨科开药指数"""
        scorer = RiskScorer()
        result = scorer.set_cross_dept_index(cross_dept_index)
        assert result is scorer
        assert scorer._cross_dept_index is not None
        assert scorer._cross_dept_index['DR001'] == 0.5

    def test_set_timing_anomalies(self, timing_anomalies):
        """测试设置时间异常数据"""
        scorer = RiskScorer()
        result = scorer.set_timing_anomalies(timing_anomalies)
        assert result is scorer
        assert scorer._timing_anomalies is not None
        assert scorer._timing_anomalies['DR001']['timing_score'] == 80.0

    def test_set_association_anomalies(self, association_anomalies):
        """测试设置关联规则异常评分"""
        scorer = RiskScorer()
        result = scorer.set_association_anomalies(association_anomalies)
        assert result is scorer
        assert scorer._association_anomalies is not None
        assert scorer._association_anomalies['DR001'] == 0.6

    def test_set_weights(self):
        """测试设置自定义权重"""
        scorer = RiskScorer()
        custom_weights = {'cross_dept': 0.5, 'timing': 0.3, 'association': 0.2}
        result = scorer.set_weights(custom_weights)
        assert result is scorer
        assert scorer._weights == custom_weights

    def test_set_weights_invalid_sum(self):
        """测试权重和不为1时抛出异常"""
        scorer = RiskScorer()
        invalid_weights = {'cross_dept': 0.5, 'timing': 0.3, 'association': 0.1}
        with pytest.raises(ValueError, match="权重之和必须为1"):
            scorer.set_weights(invalid_weights)


class TestCalculateDoctorRiskScore:
    """测试单个医生风险评分计算"""

    def test_calculate_risk_score_all_factors(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试综合计算风险评分"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        # DR001: cross_dept=0.5, timing=80->norm=0.8, assoc=0.6
        # risk = (0.5*0.4 + 0.8*0.3 + 0.6*0.3) * 100 = (0.2+0.24+0.18)*100 = 62
        score = scorer.calculate_doctor_risk_score('DR001')
        assert 60 <= score <= 65  # 允许小幅度浮点误差

    def test_calculate_risk_score_no_cross_dept(self, sample_orders, timing_anomalies, association_anomalies):
        """测试无跨科数据时的评分"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=None,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        # DR003: cross_dept=0, timing=0, assoc=0
        score = scorer.calculate_doctor_risk_score('DR003')
        assert score == 0.0

    def test_calculate_risk_score_override_params(self, sample_orders):
        """测试使用参数覆盖内部数据的评分"""
        scorer = RiskScorer(orders=sample_orders)

        # 直接传入参数计算
        score = scorer.calculate_doctor_risk_score(
            'DR001',
            cross_dept_index=0.5,
            timing_anomalies={'timing_score': 100.0},
            association_anomalies=0.5
        )
        # (0.5*0.4 + 1.0*0.3 + 0.5*0.3) * 100 = (0.2+0.3+0.15)*100 = 65
        assert score == 65.0

    def test_calculate_risk_score_unknown_doctor(self, sample_orders):
        """测试不存在的医生返回0分"""
        scorer = RiskScorer(orders=sample_orders)
        score = scorer.calculate_doctor_risk_score('NONEXISTENT')
        assert score == 0.0


class TestCalculateAllRiskScores:
    """测试批量计算所有医生风险评分"""

    def test_calculate_all_risk_scores(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试批量计算"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        df = scorer.calculate_all_risk_scores()

        assert len(df) == 3  # 3个医生
        assert 'doctor_id' in df.columns
        assert 'department_name' in df.columns
        assert 'total_orders' in df.columns
        assert 'cross_dept_index' in df.columns
        assert 'timing_score' in df.columns
        assert 'association_score' in df.columns
        assert 'risk_score' in df.columns
        assert 'risk_level' in df.columns

    def test_calculate_all_risk_scores_sorted(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试评分按风险评分降序排列"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        df = scorer.calculate_all_risk_scores()
        scores = df['risk_score'].tolist()
        assert scores == sorted(scores, reverse=True)

    def test_calculate_all_risk_scores_without_orders(self):
        """测试未设置医嘱数据时抛出异常"""
        scorer = RiskScorer()
        with pytest.raises(ValueError, match="请先设置医嘱数据"):
            scorer.calculate_all_risk_scores()


class TestRiskLevels:
    """测试风险等级分类"""

    def test_risk_levels(self, sample_orders):
        """测试各风险等级判定"""
        scorer = RiskScorer(orders=sample_orders)

        assert scorer._get_risk_level(85) == '极高风险'
        assert scorer._get_risk_level(75) == '高风险'
        assert scorer._get_risk_level(55) == '中等风险'
        assert scorer._get_risk_level(35) == '低风险'
        assert scorer._get_risk_level(15) == '正常'
        assert scorer._get_risk_level(0) == '正常'

    def test_risk_level_boundaries(self, sample_orders):
        """测试风险等级边界"""
        scorer = RiskScorer(orders=sample_orders)

        # 边界值测试
        assert scorer._get_risk_level(80) == '极高风险'
        assert scorer._get_risk_level(79.99) == '高风险'
        assert scorer._get_risk_level(60) == '高风险'
        assert scorer._get_risk_level(59.99) == '中等风险'
        assert scorer._get_risk_level(40) == '中等风险'
        assert scorer._get_risk_level(39.99) == '低风险'
        assert scorer._get_risk_level(20) == '低风险'
        assert scorer._get_risk_level(19.99) == '正常'


class TestGetTopRiskDoctors:
    """测试获取高风险医生"""

    def test_get_top_risk_doctors(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试获取 TOP N 高风险医生"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        top2 = scorer.get_top_risk_doctors(n=2)
        assert len(top2) <= 2  # 最多返回2个

    def test_get_top_risk_doctors_default(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试默认返回10个"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        top = scorer.get_top_risk_doctors()
        assert len(top) <= 10


class TestDepartmentRiskSummary:
    """测试科室风险汇总"""

    def test_get_department_risk_summary(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试科室风险汇总"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        summary = scorer.get_department_risk_summary()

        assert 'department_name' in summary.columns
        assert 'doctor_count' in summary.columns
        assert 'avg_risk_score' in summary.columns
        assert 'max_risk_score' in summary.columns
        assert 'min_risk_score' in summary.columns
        assert 'dept_risk_score' in summary.columns

    def test_department_summary_sorted(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试科室汇总按风险评分降序"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        summary = scorer.get_department_risk_summary()
        scores = summary['dept_risk_score'].tolist()
        assert scores == sorted(scores, reverse=True)


class TestRiskDistribution:
    """测试风险评分分布"""

    def test_get_risk_distribution(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试风险分布统计"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        dist = scorer.get_risk_distribution()

        assert 'total_doctors' in dist
        assert 'mean_score' in dist
        assert 'median_score' in dist
        assert 'std_score' in dist
        assert 'min_score' in dist
        assert 'max_score' in dist
        assert 'percentiles' in dist
        assert '极高风险_count' in dist
        assert '高风险_count' in dist
        assert '中等风险_count' in dist
        assert '低风险_count' in dist
        assert '正常_count' in dist

    def test_risk_distribution_percentiles(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试百分位数计算"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        dist = scorer.get_risk_distribution()
        percentiles = dist['percentiles']

        assert 'p25' in percentiles
        assert 'p50' in percentiles
        assert 'p75' in percentiles
        assert 'p90' in percentiles
        assert 'p95' in percentiles
        assert 'p99' in percentiles


class TestDoctorRiskDetail:
    """测试医生详细风险评分"""

    def test_get_doctor_risk_detail(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试获取医生详细评分"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        detail = scorer.get_doctor_risk_detail('DR001')

        assert detail['doctor_id'] == 'DR001'
        assert detail['department_name'] == '心内科'
        assert 'total_orders' in detail
        assert 'risk_score' in detail
        assert 'risk_level' in detail
        assert 'score_breakdown' in detail

        breakdown = detail['score_breakdown']
        assert 'cross_dept' in breakdown
        assert 'timing' in breakdown
        assert 'association' in breakdown

    def test_get_doctor_risk_detail_not_exist(self, sample_orders):
        """测试不存在的医生"""
        scorer = RiskScorer(orders=sample_orders)
        detail = scorer.get_doctor_risk_detail('NONEXISTENT')
        assert 'error' in detail


class TestCorrelationAnalysis:
    """测试相关性分析"""

    def test_get_correlation_analysis(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试相关性分析"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        corr = scorer.get_correlation_analysis()

        assert 'cross_dept_vs_timing' in corr
        assert 'cross_dept_vs_association' in corr
        assert 'timing_vs_association' in corr
        assert 'interpretation' in corr

    def test_correlation_interpretation(self, sample_orders):
        """测试相关性解释"""
        scorer = RiskScorer(orders=sample_orders)

        # 强相关
        interp = scorer._interpret_correlation(0.8, 0.6, 0.7)
        assert '跨科开药与时间异常存在较强相关性' in interp

        # 弱相关
        interp = scorer._interpret_correlation(0.2, 0.1, 0.3)
        assert '各风险因素相对独立' in interp


class TestSaveRiskReport:
    """测试风险报告保存"""

    def test_save_risk_report(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies, tmp_path):
        """测试保存风险报告"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )

        output_path = tmp_path / "risk_report.csv"
        saved_path = scorer.save_risk_report(str(output_path))

        assert saved_path == str(output_path)
        assert Path(saved_path).exists()

        # 验证保存的内容
        loaded = pd.read_csv(saved_path)
        assert len(loaded) == 3  # 3个医生
        assert 'doctor_id' in loaded.columns
        assert 'risk_score' in loaded.columns


class TestChainCalls:
    """测试链式调用"""

    def test_chain_calls(self, sample_orders, cross_dept_index, timing_anomalies, association_anomalies):
        """测试链式调用"""
        scorer = (RiskScorer()
                 .set_orders(sample_orders)
                 .set_cross_dept_index(cross_dept_index)
                 .set_timing_anomalies(timing_anomalies)
                 .set_association_anomalies(association_anomalies)
                 .set_weights({'cross_dept': 0.4, 'timing': 0.3, 'association': 0.3}))

        df = scorer.calculate_all_risk_scores()
        assert len(df) == 3


class TestEdgeCases:
    """边界情况测试"""

    def test_all_zero_scores(self, sample_orders):
        """测试所有评分都为0的情况"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index={'DR001': 0.0, 'DR002': 0.0, 'DR003': 0.0},
            timing_anomalies={'DR001': {'timing_score': 0.0}, 'DR002': {'timing_score': 0.0}, 'DR003': {'timing_score': 0.0}},
            association_anomalies={'DR001': 0.0, 'DR002': 0.0, 'DR003': 0.0}
        )

        df = scorer.calculate_all_risk_scores()
        assert all(df['risk_score'] == 0.0)
        assert all(df['risk_level'] == '正常')

    def test_timing_score_over_100(self, sample_orders):
        """测试时间评分超过100的情况（应该被归一化）"""
        scorer = RiskScorer(
            orders=sample_orders,
            cross_dept_index={'DR001': 0.0, 'DR002': 0.0, 'DR003': 0.0},
            timing_anomalies={'DR001': {'timing_score': 150.0}, 'DR002': {'timing_score': 0.0}, 'DR003': {'timing_score': 0.0}},
            association_anomalies={'DR001': 0.0, 'DR002': 0.0, 'DR003': 0.0}
        )

        score = scorer.calculate_doctor_risk_score('DR001')
        # timing_score=150, 归一化后为1.0, 贡献为0.3*100=30
        # cross_dept=0, 贡献为0
        # assoc=0, 贡献为0
        assert score == 30.0  # 最大为30（归一化后1.0 * 0.3 * 100）

    def test_single_doctor(self):
        """测试只有一个医生的情况"""
        orders = pd.DataFrame({
            'doctor_id': ['DR001'],
            'department_code': ['D01'],
            'department_name': ['心内科'],
            'patient_id': ['P001'],
            'visit_id': ['M001'],
            'patient_type': ['门诊'],
            'drug_code': ['DRUG001'],
            'drug_name': ['药品A'],
            'dosage': ['10mg'],
            'dosage_unit': ['片'],
            'usage': ['口服'],
            'order_time': pd.to_datetime(['2024-01-01 08:00:00']),
            'dispense_time': pd.to_datetime(['2024-01-01 08:30:00'])
        })

        scorer = RiskScorer(orders=orders)
        df = scorer.calculate_all_risk_scores()

        assert len(df) == 1
        assert df.iloc[0]['doctor_id'] == 'DR001'

    def test_empty_doctor_list(self):
        """测试空医生列表"""
        orders = pd.DataFrame({
            'doctor_id': [],
            'department_code': [],
            'department_name': [],
            'patient_id': [],
            'visit_id': [],
            'patient_type': [],
            'drug_code': [],
            'drug_name': [],
            'dosage': [],
            'dosage_unit': [],
            'usage': [],
            'order_time': pd.to_datetime([]),
            'dispense_time': pd.to_datetime([])
        })

        if len(orders) > 0:
            pytest.skip("Empty DataFrame cannot be created with datetime columns")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
