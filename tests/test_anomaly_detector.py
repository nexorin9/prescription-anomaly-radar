"""
医生跨科室开药异常检测模块单元测试
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

# 添加 src 目录到 path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from anomaly_detector import AnomalyDetector


@pytest.fixture
def sample_orders():
    """创建测试用医嘱数据"""
    data = {
        'doctor_id': ['DR001', 'DR001', 'DR001', 'DR002', 'DR002', 'DR003'],
        'department_code': ['D01', 'D01', 'D02', 'D01', 'D03', 'D03'],
        'department_name': ['心内科', '心内科', '神经内科', '心内科', '呼吸内科', '呼吸内科'],
        'patient_id': ['P001', 'P002', 'P003', 'P001', 'P004', 'P005'],
        'visit_id': ['M001', 'M002', 'M003', 'M001', 'M004', 'M005'],
        'patient_type': ['门诊', '门诊', '门诊', '门诊', '门诊', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002', 'DRUG001', 'DRUG001', 'DRUG003', 'DRUG002'],
        'drug_name': ['药品A', '药品B', '药品A', '药品A', '药品C', '药品B'],
        'dosage': ['10mg', '20mg', '10mg', '10mg', '30mg', '20mg'],
        'dosage_unit': ['片', '片', '片', '片', '支', '片'],
        'usage': ['口服', '口服', '口服', '口服', '吸入', '口服'],
        'order_time': pd.to_datetime(['2024-01-01 08:00:00', '2024-01-01 09:00:00',
                                       '2024-01-01 10:00:00', '2024-01-01 11:00:00',
                                       '2024-01-01 12:00:00', '2024-01-01 13:00:00']),
        'dispense_time': pd.to_datetime(['2024-01-01 08:30:00', '2024-01-01 09:30:00',
                                          '2024-01-01 10:30:00', '2024-01-01 11:30:00',
                                          '2024-01-01 12:30:00', '2024-01-01 13:30:00'])
    }
    return pd.DataFrame(data)


@pytest.fixture
def affiliation_map():
    """创建测试用患者归属映射"""
    return {
        'P001': {'patient_id': 'P001', 'affiliated_department_code': 'D01',
                 'affiliated_department_name': '心内科', 'primary_patient_type': '门诊',
                 'total_visits': 1, 'order_count': 1, 'weighted_count': 1},
        'P002': {'patient_id': 'P002', 'affiliated_department_code': 'D01',
                 'affiliated_department_name': '心内科', 'primary_patient_type': '门诊',
                 'total_visits': 1, 'order_count': 1, 'weighted_count': 1},
        'P003': {'patient_id': 'P003', 'affiliated_department_code': 'D03',  # P003 归属呼吸内科
                 'affiliated_department_name': '呼吸内科', 'primary_patient_type': '门诊',
                 'total_visits': 1, 'order_count': 1, 'weighted_count': 1},
        'P004': {'patient_id': 'P004', 'affiliated_department_code': 'D03',
                 'affiliated_department_name': '呼吸内科', 'primary_patient_type': '门诊',
                 'total_visits': 1, 'order_count': 1, 'weighted_count': 1},
        'P005': {'patient_id': 'P005', 'affiliated_department_code': 'D03',
                 'affiliated_department_name': '呼吸内科', 'primary_patient_type': '门诊',
                 'total_visits': 1, 'order_count': 1, 'weighted_count': 1},
    }


class TestAnomalyDetector:
    """AnomalyDetector 类的单元测试"""

    def test_init(self, sample_orders, affiliation_map):
        """测试初始化"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        assert detector._orders is not None
        assert detector._affiliation_map is not None

    def test_set_orders(self, sample_orders, affiliation_map):
        """测试设置医嘱数据"""
        detector = AnomalyDetector()
        detector.set_orders(sample_orders)
        assert detector._orders is not None
        assert len(detector._orders) == len(sample_orders)

    def test_set_affiliation_map(self, sample_orders, affiliation_map):
        """测试设置患者归属映射"""
        detector = AnomalyDetector()
        detector.set_orders(sample_orders)
        detector.set_affiliation_map(affiliation_map)
        assert detector._affiliation_map is not None
        assert len(detector._affiliation_map) == 5

    def test_detect_cross_dept_prescriptions(self, sample_orders, affiliation_map):
        """测试跨科室开药检测"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        cross_dept = detector.detect_cross_dept_prescriptions()

        # DR001 在 D01（心内科）给 P003 开药，但 P003 归属 D03（呼吸内科）
        # 这是跨科开药
        assert len(cross_dept) > 0
        assert 'is_cross_dept' in cross_dept.columns
        assert cross_dept['is_cross_dept'].all()

    def test_detect_cross_dept_no_cross(self, affiliation_map):
        """测试无跨科开药的情况"""
        # 所有患者都归属 D01 科室
        orders = pd.DataFrame({
            'doctor_id': ['DR001', 'DR002'],
            'department_code': ['D01', 'D01'],
            'department_name': ['心内科', '心内科'],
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
        })

        detector = AnomalyDetector(orders, affiliation_map)
        cross_dept = detector.detect_cross_dept_prescriptions()

        # 全部在本科室开药，不应有跨科记录
        assert len(cross_dept) == 0

    def test_calculate_cross_dept_index(self, sample_orders, affiliation_map):
        """测试跨科开药指数计算"""
        detector = AnomalyDetector(sample_orders, affiliation_map)

        # DR001: 总共3条医嘱，其中1条跨科（D01开给归属D03的P003）
        # 跨科指数应该 = 1/3 ≈ 0.333
        index = detector.calculate_cross_dept_index('DR001')
        assert 0.3 <= index <= 0.4

        # DR002: 2条医嘱，都开给P001（P001归属D01），无跨科
        index_dr002 = detector.calculate_cross_dept_index('DR002')
        assert index_dr002 == 0.0

        # DR003: 1条医嘱，开给P005（P005归属D03），同科室
        index_dr003 = detector.calculate_cross_dept_index('DR003')
        assert index_dr003 == 0.0

    def test_calculate_cross_dept_index_all_doctors(self, sample_orders, affiliation_map):
        """测试批量计算所有医生的跨科指数"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        indices = detector.calculate_cross_dept_index()

        assert isinstance(indices, dict)
        assert 'DR001' in indices
        assert 'DR002' in indices
        assert 'DR003' in indices

    def test_get_doctor_cross_dept_report(self, sample_orders, affiliation_map):
        """测试医生跨科开药报告生成"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        report = detector.get_doctor_cross_dept_report()

        assert 'doctor_id' in report.columns
        assert 'cross_dept_index' in report.columns
        assert 'total_orders' in report.columns
        assert 'cross_dept_orders' in report.columns
        assert len(report) == 3  # 3个医生

        # DR001 应该有跨科开药
        dr001_report = report[report['doctor_id'] == 'DR001'].iloc[0]
        assert dr001_report['cross_dept_orders'] > 0
        assert dr001_report['cross_dept_index'] > 0

    def test_get_high_risk_doctors(self, sample_orders, affiliation_map):
        """测试高风险医生筛选"""
        detector = AnomalyDetector(sample_orders, affiliation_map)

        # 使用默认阈值 0.3
        high_risk = detector.get_high_risk_doctors(threshold=0.3)
        assert len(high_risk) >= 1  # DR001 跨科指数约为 0.333

        # 使用更高阈值
        high_risk_strict = detector.get_high_risk_doctors(threshold=0.5)
        assert len(high_risk_strict) == 0  # 没有医生超过 0.5

    def test_get_cross_dept_details(self, sample_orders, affiliation_map):
        """测试获取指定医生的跨科开药明细"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        details = detector.get_cross_dept_details('DR001')

        assert len(details) > 0
        assert all(details['doctor_id'] == 'DR001')
        assert all(details['patient_affiliated_dept'] != details['order_dept'])

    def test_get_cross_dept_by_department(self, sample_orders, affiliation_map):
        """测试按科室统计跨科开药"""
        detector = AnomalyDetector(sample_orders, affiliation_map)
        dept_stats = detector.get_cross_dept_by_department()

        assert 'order_dept' in dept_stats.columns
        assert 'cross_dept_orders' in dept_stats.columns
        assert 'cross_dept_ratio' in dept_stats.columns

    def test_missing_affiliation_map(self, sample_orders):
        """测试缺少归属映射表时的错误处理"""
        detector = AnomalyDetector(sample_orders)

        with pytest.raises(ValueError, match="请先设置患者归属映射表"):
            detector.detect_cross_dept_prescriptions()

    def test_missing_orders(self, affiliation_map):
        """测试缺少医嘱数据时的错误处理"""
        detector = AnomalyDetector()

        with pytest.raises(ValueError, match="请先设置医嘱数据"):
            detector.detect_cross_dept_prescriptions(affiliation_map=affiliation_map)

    def test_chain_calls(self, sample_orders, affiliation_map):
        """测试链式调用"""
        detector = (AnomalyDetector()
                    .set_orders(sample_orders)
                    .set_affiliation_map(affiliation_map))

        cross_dept = detector.detect_cross_dept_prescriptions()
        assert len(cross_dept) > 0

        report = detector.get_doctor_cross_dept_report()
        assert len(report) > 0


class TestCrossDeptIndexCalculation:
    """跨科开药指数计算的边界测试"""

    def test_all_cross_dept(self, affiliation_map):
        """测试医生全部都是跨科开药的情况"""
        orders = pd.DataFrame({
            'doctor_id': ['DR100', 'DR100'],
            'department_code': ['D01', 'D02'],
            'department_name': ['心内科', '神经内科'],
            'patient_id': ['P001', 'P002'],  # P001, P002 都归属 D01
            'visit_id': ['M001', 'M002'],
            'patient_type': ['门诊', '门诊'],
            'drug_code': ['DRUG001', 'DRUG002'],
            'drug_name': ['药品A', '药品B'],
            'dosage': ['10mg', '20mg'],
            'dosage_unit': ['片', '片'],
            'usage': ['口服', '口服'],
            'order_time': pd.to_datetime(['2024-01-01 08:00:00', '2024-01-01 09:00:00']),
            'dispense_time': pd.to_datetime(['2024-01-01 08:30:00', '2024-01-01 09:30:00'])
        })

        detector = AnomalyDetector(orders, affiliation_map)
        index = detector.calculate_cross_dept_index('DR100')

        # DR100 在 D02 给 P002 开药（归属 D01），跨科
        # DR100 在 D01 给 P001 开药，同科
        # 所以指数应该是 0.5
        assert index == 0.5

    def test_no_orders_for_doctor(self, affiliation_map):
        """测试不存在的医生"""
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

        detector = AnomalyDetector(orders, affiliation_map)
        index = detector.calculate_cross_dept_index('NONEXISTENT')

        assert index == 0.0
