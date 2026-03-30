"""
数据加载模块单元测试
"""

import pytest
import pandas as pd
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from data_loader import DataLoader


@pytest.fixture
def sample_data():
    """创建测试用模拟数据"""
    data = {
        'doctor_id': ['DR0101', 'DR0101', 'DR0102', 'DR0201', 'DR0201'],
        'department_code': ['D01', 'D01', 'D01', 'D02', 'D02'],
        'department_name': ['心内科', '心内科', '心内科', '神经内科', '神经内科'],
        'patient_id': ['P001', 'P002', 'P003', 'P004', 'P005'],
        'visit_id': ['M001', 'M002', 'M003', 'M004', 'M005'],
        'patient_type': ['门诊', '门诊', '住院', '门诊', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002', 'DRUG001', 'DRUG003', 'DRUG002'],
        'drug_name': ['药品A', '药品B', '药品A', '药品C', '药品B'],
        'dosage': ['10mg', '20mg', '10mg', '30mg', '20mg'],
        'dosage_unit': ['片', '片', '片', '片', '片'],
        'usage': ['口服', '口服', '口服', '口服', '口服'],
        'order_time': pd.to_datetime(['2024-01-01 08:00:00', '2024-01-01 09:00:00',
                                      '2024-01-01 10:00:00', '2024-01-01 11:00:00',
                                      '2024-01-01 12:00:00']),
        'dispense_time': pd.to_datetime(['2024-01-01 08:30:00', '2024-01-01 09:30:00',
                                         '2024-01-01 10:30:00', '2024-01-01 11:30:00',
                                         '2024-01-01 12:30:00'])
    }
    return pd.DataFrame(data)


@pytest.fixture
def data_loader(sample_data):
    """创建 DataLoader 实例并加载测试数据"""
    loader = DataLoader()
    # 使用 io StringIO 来模拟文件加载
    import io
    csv_content = sample_data.to_csv(index=False)
    loader.load_orders(io.StringIO(csv_content))
    return loader


class TestDataLoaderInit:
    """测试 DataLoader 初始化"""

    def test_init(self):
        """测试初始化"""
        loader = DataLoader()
        assert loader.orders is None
        assert loader.csv_path is None


class TestLoadOrders:
    """测试 load_orders 方法"""

    def test_load_orders_success(self, sample_data):
        """测试成功加载数据"""
        import io
        loader = DataLoader()
        csv_content = sample_data.to_csv(index=False)
        df = loader.load_orders(io.StringIO(csv_content))

        assert len(df) == 5
        assert 'order_time' in df.columns
        assert df['order_time'].dtype == 'datetime64[ns]'

    def test_load_orders_patient_type(self, sample_data):
        """测试 patient_type 列类型"""
        import io
        loader = DataLoader()
        csv_content = sample_data.to_csv(index=False)
        df = loader.load_orders(io.StringIO(csv_content))

        assert 'patient_type' in df.columns


class TestDepartmentStats:
    """测试 get_department_stats 方法"""

    def test_get_department_stats(self, data_loader):
        """测试科室统计"""
        stats = data_loader.get_department_stats()

        assert len(stats) == 2  # 2个科室
        assert 'department_code' in stats.columns
        assert 'order_count' in stats.columns
        assert 'doctor_count' in stats.columns

        # 心内科应该有3条记录
        cardio = stats[stats['department_code'] == 'D01']
        assert cardio['order_count'].values[0] == 3

    def test_get_department_stats_sorted(self, data_loader):
        """测试科室统计按开药量降序排列"""
        stats = data_loader.get_department_stats()
        order_counts = stats['order_count'].tolist()
        assert order_counts == sorted(order_counts, reverse=True)


class TestDoctorStats:
    """测试 get_doctor_stats 方法"""

    def test_get_doctor_stats(self, data_loader):
        """测试医生统计"""
        stats = data_loader.get_doctor_stats()

        assert len(stats) == 3  # 3个医生（DR0101有2条，DR0102有1条，DR0201有2条）
        assert 'doctor_id' in stats.columns
        assert 'order_count' in stats.columns
        assert 'patient_count' in stats.columns

    def test_get_doctor_stats_sorted(self, data_loader):
        """测试医生统计按开药量降序排列"""
        stats = data_loader.get_doctor_stats()
        order_counts = stats['order_count'].tolist()
        assert order_counts == sorted(order_counts, reverse=True)


class TestDrugStats:
    """测试 get_drug_stats 方法"""

    def test_get_drug_stats(self, data_loader):
        """测试药品统计"""
        stats = data_loader.get_drug_stats()

        assert len(stats) == 3  # 3种药品
        assert 'drug_code' in stats.columns
        assert 'drug_name' in stats.columns
        assert 'order_count' in stats.columns

        # 药品A和药品B各使用2次，药品C使用1次
        drug_a = stats[stats['drug_code'] == 'DRUG001']
        assert drug_a['order_count'].values[0] == 2

    def test_get_drug_stats_sorted(self, data_loader):
        """测试药品统计按使用频次降序排列"""
        stats = data_loader.get_drug_stats()
        order_counts = stats['order_count'].tolist()
        assert order_counts == sorted(order_counts, reverse=True)


class TestPatientDistribution:
    """测试 get_patient_distribution 方法"""

    def test_get_patient_distribution(self, data_loader):
        """测试患者分布"""
        stats = data_loader.get_patient_distribution()

        assert len(stats) == 2  # 2个科室
        assert 'department_code' in stats.columns
        assert 'patient_count' in stats.columns

    def test_patient_distribution_inpatient_outpatient(self, data_loader):
        """测试患者分布包含门诊和住院统计"""
        stats = data_loader.get_patient_distribution()

        assert 'inpatient_count' in stats.columns
        assert 'outpatient_count' in stats.columns


class TestSummary:
    """测试 get_summary 方法"""

    def test_get_summary(self, data_loader):
        """测试数据摘要"""
        summary = data_loader.get_summary()

        assert summary['total_orders'] == 5
        assert summary['total_doctors'] == 3
        assert summary['total_patients'] == 5
        assert summary['total_departments'] == 2
        assert summary['total_drugs'] == 3
        assert summary['inpatient_orders'] == 1
        assert summary['outpatient_orders'] == 4

    def test_get_summary_date_range(self, data_loader):
        """测试日期范围"""
        summary = data_loader.get_summary()

        assert 'date_range' in summary
        assert summary['date_range']['start'] is not None
        assert summary['date_range']['end'] is not None


class TestErrorHandling:
    """测试错误处理"""

    def test_get_stats_before_load(self):
        """测试在加载数据前获取统计应该抛出异常"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="请先调用 load_orders"):
            loader.get_department_stats()

    def test_get_doctor_stats_before_load(self):
        """测试在加载数据前获取医生统计应该抛出异常"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="请先调用 load_orders"):
            loader.get_doctor_stats()

    def test_get_drug_stats_before_load(self):
        """测试在加载数据前获取药品统计应该抛出异常"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="请先调用 load_orders"):
            loader.get_drug_stats()

    def test_get_patient_distribution_before_load(self):
        """测试在加载数据前获取患者分布应该抛出异常"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="请先调用 load_orders"):
            loader.get_patient_distribution()

    def test_get_summary_before_load(self):
        """测试在加载数据前获取摘要应该抛出异常"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="请先调用 load_orders"):
            loader.get_summary()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
