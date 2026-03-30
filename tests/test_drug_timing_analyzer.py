"""
发药时间异常检测模块单元测试
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

# 添加 src 目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from drug_timing_analyzer import DrugTimingAnalyzer


@pytest.fixture
def sample_orders():
    """创建测试用医嘱数据（包含正常、提前、延迟发药）"""
    data = {
        'doctor_id': ['DR001', 'DR001', 'DR002', 'DR003', 'DR004', 'DR005'],
        'department_code': ['D01', 'D01', 'D02', 'D03', 'D04', 'D05'],
        'department_name': ['心内科', '心内科', '神经内科', '呼吸内科', '消化内科', '肾内科'],
        'patient_id': ['P001', 'P002', 'P003', 'P004', 'P005', 'P006'],
        'visit_id': ['M001', 'M002', 'M003', 'M004', 'M005', 'M006'],
        'patient_type': ['门诊', '门诊', '门诊', '门诊', '门诊', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002', 'DRUG001', 'DRUG003', 'DRUG002', 'DRUG001'],
        'drug_name': ['药品A', '药品B', '药品A', '药品C', '药品B', '药品A'],
        'dosage': ['10mg', '20mg', '10mg', '30mg', '20mg', '10mg'],
        'dosage_unit': ['片', '片', '片', '支', '片', '片'],
        'usage': ['口服', '口服', '口服', '吸入', '口服', '口服'],
        # 正常延迟约0.5小时
        'order_time': pd.to_datetime([
            '2024-01-01 08:00:00', '2024-01-01 09:00:00',
            # 提前发药 -0.5小时
            '2024-01-01 10:00:00', '2024-01-01 11:00:00',
            # 延迟72小时（3天）
            '2024-01-01 12:00:00', '2024-01-01 13:00:00'
        ]),
        # 发药时间
        'dispense_time': pd.to_datetime([
            '2024-01-01 08:30:00',  # 0.5小时延迟，正常
            '2024-01-01 09:20:00',  # 0.33小时延迟，正常
            '2024-01-01 09:30:00',  # 提前0.5小时！
            '2024-01-01 10:30:00',  # 提前0.5小时！
            '2024-01-04 12:00:00',  # 72小时延迟，严重
            '2024-01-04 13:00:00'   # 72小时延迟，严重
        ])
    }
    return pd.DataFrame(data)


@pytest.fixture
def all_normal_orders():
    """创建全部正常发药的医嘱数据"""
    data = {
        'doctor_id': ['DR001', 'DR002'],
        'department_code': ['D01', 'D02'],
        'department_name': ['心内科', '神经内科'],
        'patient_id': ['P001', 'P002'],
        'visit_id': ['M001', 'M002'],
        'patient_type': ['门诊', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002'],
        'drug_name': ['药品A', '药品B'],
        'dosage': ['10mg', '20mg'],
        'dosage_unit': ['片', '片'],
        'usage': ['口服', '口服'],
        'order_time': pd.to_datetime(['2024-01-01 08:00:00', '2024-01-01 09:00:00']),
        'dispense_time': pd.to_datetime(['2024-01-01 08:30:00', '2024-01-01 09:30:00'])
    }
    return pd.DataFrame(data)


class TestDrugTimingAnalyzer:
    """DrugTimingAnalyzer 类的单元测试"""

    def test_init(self, sample_orders):
        """测试初始化"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        assert analyzer._orders is not None

    def test_set_orders(self, sample_orders):
        """测试设置医嘱数据"""
        analyzer = DrugTimingAnalyzer()
        result = analyzer.set_orders(sample_orders)
        assert result is analyzer  # 验证链式调用
        assert analyzer._orders is not None
        assert len(analyzer._orders) == len(sample_orders)

    def test_calculate_dispense_delay_normal(self, sample_orders):
        """测试正常发药延迟计算"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # 第一条记录：0.5小时延迟
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[0])
        assert 0.4 <= delay <= 0.6

        # 第二条记录：约0.33小时延迟
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[1])
        assert 0.3 <= delay <= 0.4

    def test_calculate_dispense_delay_early(self, sample_orders):
        """测试提前发药延迟计算（负数）"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # 第三条记录：提前0.5小时
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[2])
        assert delay == -0.5

        # 第四条记录：提前0.5小时
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[3])
        assert delay == -0.5

    def test_calculate_dispense_delay_long(self, sample_orders):
        """测试长期延迟计算"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # 第五条记录：72小时延迟
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[4])
        assert delay == 72.0

        # 第六条记录：72小时延迟
        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[5])
        assert delay == 72.0

    def test_calculate_dispense_delay_no_orders(self):
        """测试缺少医嘱数据时的错误处理"""
        analyzer = DrugTimingAnalyzer()

        with pytest.raises(ValueError, match="请先设置医嘱数据"):
            analyzer.calculate_dispense_delay(pd.Series())

    def test_get_delay_distribution(self, sample_orders):
        """测试延迟分布统计"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        dist = analyzer.get_delay_distribution()

        assert 'mean_delay' in dist
        assert 'median_delay' in dist
        assert 'std_delay' in dist
        assert 'min_delay' in dist
        assert 'max_delay' in dist
        assert 'total_count' in dist
        assert 'delay_percentiles' in dist
        assert 'normal_ratio' in dist
        assert 'early_ratio' in dist
        assert 'long_delay_ratio' in dist

        # 验证统计正确性
        assert dist['total_count'] == 6
        assert dist['early_count'] == 2  # 2条提前发药
        assert dist['long_delay_count'] == 2  # 2条长期延迟
        assert dist['min_delay'] == -0.5
        assert dist['max_delay'] == 72.0

    def test_get_delay_distribution_all_normal(self, all_normal_orders):
        """测试全部正常发药的延迟分布"""
        analyzer = DrugTimingAnalyzer(all_normal_orders)
        dist = analyzer.get_delay_distribution()

        assert dist['early_count'] == 0
        assert dist['long_delay_count'] == 0
        assert dist['normal_ratio'] == 1.0

    def test_detect_early_dispense(self, sample_orders):
        """测试提前发药检测"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        early_df = analyzer.detect_early_dispense()

        assert len(early_df) == 2
        assert 'early_hours' in early_df.columns
        assert all(early_df['early_hours'] < 0)

        # 按提前时间排序，最早的在前面
        assert early_df.iloc[0]['early_hours'] <= early_df.iloc[1]['early_hours']

    def test_detect_early_dispense_none(self, all_normal_orders):
        """测试无提前发药的情况"""
        analyzer = DrugTimingAnalyzer(all_normal_orders)
        early_df = analyzer.detect_early_dispense()

        assert len(early_df) == 0

    def test_detect_long_delay_orders(self, sample_orders):
        """测试长期延迟检测"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=48)

        assert len(long_delay_df) == 2
        assert 'delay_hours' in long_delay_df.columns
        assert 'delay_level' in long_delay_df.columns
        assert all(long_delay_df['delay_hours'] > 48)

        # 72小时 > 48小时（阈值），但是 72 不大于 72，所以是 warning 级别
        warning_records = long_delay_df[long_delay_df['delay_level'] == 'warning']
        assert len(warning_records) == 2

    def test_detect_long_delay_orders_custom_threshold(self, sample_orders):
        """测试自定义阈值的长期延迟检测"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # 使用24小时阈值
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=24)
        assert len(long_delay_df) == 2  # 72小时 > 24小时

        # 使用120小时阈值
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=120)
        assert len(long_delay_df) == 0  # 72小时 < 120小时

    def test_detect_long_delay_orders_none(self, all_normal_orders):
        """测试无长期延迟的情况"""
        analyzer = DrugTimingAnalyzer(all_normal_orders)
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=48)

        assert len(long_delay_df) == 0

    def test_detect_delay_levels(self):
        """测试延迟级别分类"""
        # 创建包含不同延迟级别的数据
        data = {
            'doctor_id': ['DR001', 'DR002', 'DR003', 'DR004'],
            'department_code': ['D01', 'D02', 'D03', 'D04'],
            'department_name': ['心内科', '神经内科', '呼吸内科', '消化内科'],
            'patient_id': ['P001', 'P002', 'P003', 'P004'],
            'visit_id': ['M001', 'M002', 'M003', 'M004'],
            'patient_type': ['门诊', '门诊', '门诊', '门诊'],
            'drug_code': ['DRUG001', 'DRUG002', 'DRUG003', 'DRUG004'],
            'drug_name': ['药品A', '药品B', '药品C', '药品D'],
            'dosage': ['10mg', '20mg', '30mg', '40mg'],
            'dosage_unit': ['片', '片', '支', '片'],
            'usage': ['口服', '口服', '吸入', '口服'],
            'order_time': pd.to_datetime([
                '2024-01-01 08:00:00',
                '2024-01-01 09:00:00',
                '2024-01-01 10:00:00',
                '2024-01-01 11:00:00'
            ]),
            'dispense_time': pd.to_datetime([
                # warning级别：48-72小时（>48且<=72）
                '2024-01-03 10:00:00',  # 50小时 > 48
                # serious级别：72-120小时
                '2024-01-05 09:00:00',  # 96小时
                # critical级别：>120小时
                '2024-01-10 10:00:00',  # 144小时
                # 正常
                '2024-01-01 12:00:00'   # 1小时
            ])
        }
        orders = pd.DataFrame(data)

        analyzer = DrugTimingAnalyzer(orders)
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=48)

        assert len(long_delay_df) == 3

        warning_records = long_delay_df[long_delay_df['delay_level'] == 'warning']
        assert len(warning_records) == 1

        serious_records = long_delay_df[long_delay_df['delay_level'] == 'serious']
        assert len(serious_records) == 1

        critical_records = long_delay_df[long_delay_df['delay_level'] == 'critical']
        assert len(critical_records) == 1

    def test_get_timing_report(self, sample_orders):
        """测试生成发药时间异常报告"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        report = analyzer.get_timing_report()

        assert 'summary' in report
        assert 'delay_distribution' in report
        assert 'early_dispense' in report
        assert 'long_delay' in report
        assert 'timing_anomalies_by_doctor' in report

        # 验证报告内容
        assert report['summary']['total_orders'] == 6
        assert report['early_dispense']['total_early_orders'] == 2
        assert report['long_delay']['total_long_delay_orders'] == 2

    def test_get_timing_report_all_normal(self, all_normal_orders):
        """测试正常数据的发药时间报告"""
        analyzer = DrugTimingAnalyzer(all_normal_orders)
        report = analyzer.get_timing_report()

        assert report['early_dispense']['total_early_orders'] == 0
        assert report['long_delay']['total_long_delay_orders'] == 0

    def test_get_doctor_timing_details(self, sample_orders):
        """测试获取指定医生的发药时间详情"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # 获取 DR001 的详情
        details = analyzer.get_doctor_timing_details('DR001')

        assert details['doctor_id'] == 'DR001'
        assert details['total_orders'] == 2
        assert details['early_count'] == 0
        assert details['long_delay_count'] == 0

    def test_get_doctor_timing_details_early(self, sample_orders):
        """测试获取有提前发药的医生详情"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # DR003 有提前发药
        details = analyzer.get_doctor_timing_details('DR003')

        assert details['early_count'] == 1
        assert len(details['early_details']) == 1

    def test_get_doctor_timing_details_long_delay(self, sample_orders):
        """测试获取有长期延迟的医生详情"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        # DR005 有长期延迟
        details = analyzer.get_doctor_timing_details('DR005')

        assert details['long_delay_count'] == 1
        assert len(details['long_delay_details']) == 1

    def test_get_doctor_timing_details_not_exist(self, sample_orders):
        """测试不存在的医生"""
        analyzer = DrugTimingAnalyzer(sample_orders)

        details = analyzer.get_doctor_timing_details('NONEXISTENT')
        assert 'error' in details

    def test_chain_calls(self, sample_orders):
        """测试链式调用"""
        analyzer = (DrugTimingAnalyzer()
                   .set_orders(sample_orders))

        delay = analyzer.calculate_dispense_delay(sample_orders.iloc[0])
        assert delay > 0

    def test_timing_score_calculation(self, sample_orders):
        """测试时间异常评分计算"""
        analyzer = DrugTimingAnalyzer(sample_orders)
        report = analyzer.get_timing_report()

        # DR003: 1次提前发药，1次正常
        # 评分 = min(100, (1*2 + 0) / 1 * 100) = 100... 等等，分母应该是总订单数
        # 实际上：1次提前 / 1次总订单 = 100%... 但代码是 early_count * 2 / total
        # DR003 只有1条订单，early_count=1, 评分 = min(100, 2/1*100) = 100
        dr003_score = report['timing_anomalies_by_doctor']['DR003']['timing_score']
        assert dr003_score == 100.0


class TestTimingEdgeCases:
    """时间异常检测的边界测试"""

    def test_zero_delay(self):
        """测试零延迟（开方和发药同时）"""
        data = {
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
            'dispense_time': pd.to_datetime(['2024-01-01 08:00:00'])
        }
        orders = pd.DataFrame(data)

        analyzer = DrugTimingAnalyzer(orders)
        delay = analyzer.calculate_dispense_delay(orders.iloc[0])
        assert delay == 0.0

    def test_exactly_48_hours_delay(self):
        """测试恰好48小时延迟"""
        data = {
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
            'dispense_time': pd.to_datetime(['2024-01-03 08:00:00'])
        }
        orders = pd.DataFrame(data)

        analyzer = DrugTimingAnalyzer(orders)
        delay = analyzer.calculate_dispense_delay(orders.iloc[0])
        assert delay == 48.0

        # 48小时恰好是阈值，不应被检测为长期延迟
        long_delay_df = analyzer.detect_long_delay_orders(threshold_hours=48)
        assert len(long_delay_df) == 0

    def test_single_order_doctor(self, all_normal_orders):
        """测试只有一条订单的医生"""
        analyzer = DrugTimingAnalyzer(all_normal_orders)
        report = analyzer.get_timing_report()

        # 验证每个医生的评分都能正常计算
        for doctor_id, score_data in report['timing_anomalies_by_doctor'].items():
            assert 'timing_score' in score_data
            assert 0 <= score_data['timing_score'] <= 100