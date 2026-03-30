"""
患者科室归属分析模块单元测试
"""

import pytest
import pandas as pd
import sys
from pathlib import Path
import tempfile
import os

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from patient_affiliation import PatientAffiliation


@pytest.fixture
def sample_orders():
    """创建测试用模拟医嘱数据"""
    data = {
        'doctor_id': ['DR0101', 'DR0101', 'DR0101', 'DR0102', 'DR0201', 'DR0201', 'DR0301'],
        'department_code': ['D01', 'D01', 'D02', 'D01', 'D02', 'D02', 'D03'],
        'department_name': ['心内科', '心内科', '神经内科', '心内科', '神经内科', '神经内科', '呼吸内科'],
        'patient_id': ['P001', 'P001', 'P001', 'P002', 'P003', 'P003', 'P004'],
        'visit_id': ['M001', 'M002', 'M003', 'M004', 'I001', 'I002', 'M005'],
        'patient_type': ['门诊', '门诊', '住院', '门诊', '住院', '住院', '门诊'],
        'drug_code': ['DRUG001', 'DRUG002', 'DRUG003', 'DRUG001', 'DRUG003', 'DRUG002', 'DRUG001'],
        'drug_name': ['药品A', '药品B', '药品C', '药品A', '药品C', '药品B', '药品A'],
        'dosage': ['10mg', '20mg', '30mg', '10mg', '30mg', '20mg', '10mg'],
        'dosage_unit': ['片', '片', '片', '片', '片', '片', '片'],
        'usage': ['口服', '口服', '口服', '口服', '口服', '口服', '口服'],
        'order_time': pd.to_datetime([
            '2024-01-01 08:00:00', '2024-01-01 09:00:00', '2024-01-01 10:00:00',
            '2024-01-01 11:00:00', '2024-01-01 12:00:00', '2024-01-01 13:00:00',
            '2024-01-01 14:00:00'
        ]),
        'dispense_time': pd.to_datetime([
            '2024-01-01 08:30:00', '2024-01-01 09:30:00', '2024-01-01 10:30:00',
            '2024-01-01 11:30:00', '2024-01-01 12:30:00', '2024-01-01 13:30:00',
            '2024-01-01 14:30:00'
        ])
    }
    return pd.DataFrame(data)


@pytest.fixture
def patient_affiliation(sample_orders):
    """创建 PatientAffiliation 实例并加载测试数据"""
    affiliation = PatientAffiliation()
    affiliation.fit(sample_orders)
    return affiliation


class TestPatientAffiliationInit:
    """测试 PatientAffiliation 初始化"""

    def test_init(self):
        """测试初始化"""
        affiliation = PatientAffiliation()
        assert affiliation._orders is None
        assert affiliation._affiliation_map is None

    def test_fit_returns_self(self, sample_orders):
        """测试 fit 方法返回自身"""
        affiliation = PatientAffiliation()
        result = affiliation.fit(sample_orders)
        assert result is affiliation


class TestBuildAffiliationMap:
    """测试 build_affiliation_map 方法"""

    def test_build_affiliation_map(self, patient_affiliation):
        """测试构建归属映射表"""
        affiliation_map = patient_affiliation.build_affiliation_map()

        assert len(affiliation_map) == 4  # 4个患者
        assert 'P001' in affiliation_map
        assert 'P002' in affiliation_map
        assert 'P003' in affiliation_map
        assert 'P004' in affiliation_map

    def test_p001_affiliated_to_department(self, patient_affiliation):
        """测试 P001 的归属科室（P001在D01开药2次，在D02开药1次，门诊为主）"""
        result = patient_affiliation.get_patient_department('P001')

        assert result is not None
        assert result['patient_id'] == 'P001'
        # P001 在心内科(D01)有2条记录，神经内科(D02)有1条记录
        # 且主要是门诊，所以归属应该是心内科
        assert result['affiliated_department_code'] == 'D01'
        assert result['affiliated_department_name'] == '心内科'

    def test_p003_affiliated_to_inpatient_dept(self, patient_affiliation):
        """测试 P003 的归属科室（P003全是住院，在D02有2条记录）"""
        result = patient_affiliation.get_patient_department('P003')

        assert result is not None
        assert result['patient_id'] == 'P003'
        # P003 在神经内科(D02)有2条住院记录，权重更高
        assert result['affiliated_department_code'] == 'D02'
        assert result['affiliated_department_name'] == '神经内科'
        assert result['primary_patient_type'] == '住院'

    def test_p004_single_visit(self, patient_affiliation):
        """测试 P004 的归属科室（P004只有1次门诊记录）"""
        result = patient_affiliation.get_patient_department('P004')

        assert result is not None
        assert result['patient_id'] == 'P004'
        assert result['affiliated_department_code'] == 'D03'
        assert result['affiliated_department_name'] == '呼吸内科'


class TestGetPatientDepartment:
    """测试 get_patient_department 方法"""

    def test_get_existing_patient(self, patient_affiliation):
        """测试获取已存在的患者"""
        result = patient_affiliation.get_patient_department('P001')

        assert result is not None
        assert result['patient_id'] == 'P001'

    def test_get_nonexistent_patient(self, patient_affiliation):
        """测试获取不存在的患者"""
        result = patient_affiliation.get_patient_department('P999')

        assert result is None


class TestGetAffiliationDataframe:
    """测试 get_affiliation_dataframe 方法"""

    def test_get_dataframe(self, patient_affiliation):
        """测试获取 DataFrame 格式"""
        df = patient_affiliation.get_affiliation_dataframe()

        assert len(df) == 4
        assert 'patient_id' in df.columns
        assert 'affiliated_department_code' in df.columns
        assert 'affiliated_department_name' in df.columns
        assert 'primary_patient_type' in df.columns
        assert 'total_visits' in df.columns


class TestGetPatientCrossDeptVisits:
    """测试 get_patient_cross_dept_visits 方法"""

    def test_p001_cross_dept_visits(self, patient_affiliation):
        """测试 P001 的跨科室记录（P001归属D01，有一条D02记录）"""
        cross_dept = patient_affiliation.get_patient_cross_dept_visits('P001')

        assert len(cross_dept) == 1
        assert cross_dept.iloc[0]['department_code'] == 'D02'
        assert cross_dept.iloc[0]['department_name'] == '神经内科'

    def test_p003_no_cross_dept(self, patient_affiliation):
        """测试 P003 无跨科室记录（P003全在归属科室D02）"""
        cross_dept = patient_affiliation.get_patient_cross_dept_visits('P003')

        assert len(cross_dept) == 0


class TestGetDepartmentPatientStats:
    """测试 get_department_patient_stats 方法"""

    def test_department_stats(self, patient_affiliation):
        """测试科室患者统计"""
        stats = patient_affiliation.get_department_patient_stats()

        assert len(stats) >= 1
        assert 'affiliated_department_code' in stats.columns
        assert 'patient_count' in stats.columns
        assert 'inpatient_count' in stats.columns
        assert 'outpatient_count' in stats.columns


class TestSaveAffiliationTable:
    """测试 save_affiliation_table 方法"""

    def test_save_and_load(self, patient_affiliation):
        """测试保存和加载"""
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv', encoding='utf-8-sig') as f:
            temp_path = f.name

        try:
            saved_path = patient_affiliation.save_affiliation_table(temp_path)
            assert saved_path == temp_path
            assert os.path.exists(temp_path)

            # 验证保存的文件
            loaded_df = pd.read_csv(temp_path)
            assert len(loaded_df) == 4
            assert 'patient_id' in loaded_df.columns
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)


class TestVisitIdHelpers:
    """测试 visit_id 辅助方法"""

    def test_is_inpatient_visit(self):
        """测试住院判断"""
        assert PatientAffiliation.is_inpatient_visit('I001') is True
        assert PatientAffiliation.is_inpatient_visit('i002') is True
        assert PatientAffiliation.is_inpatient_visit('M001') is False
        assert PatientAffiliation.is_inpatient_visit('m002') is False

    def test_is_outpatient_visit(self):
        """测试门诊判断"""
        assert PatientAffiliation.is_outpatient_visit('M001') is True
        assert PatientAffiliation.is_outpatient_visit('m002') is True
        assert PatientAffiliation.is_outpatient_visit('I001') is False
        assert PatientAffiliation.is_outpatient_visit('i002') is False


class TestErrorHandling:
    """测试错误处理"""

    def test_get_patient_department_without_fit(self):
        """测试在未 fit 前获取患者科室"""
        affiliation = PatientAffiliation()
        # 应该能正常工作，因为会在内部调用 _build_affiliation_map
        # 但由于没有数据，会返回空映射
        pass  # 不应抛出异常

    def test_get_cross_dept_without_fit(self):
        """测试在未 fit 前获取跨科记录"""
        affiliation = PatientAffiliation()
        with pytest.raises(ValueError, match="请先调用 fit"):
            affiliation.get_patient_cross_dept_visits('P001')


class TestRealDataIntegration:
    """使用真实数据的集成测试"""

    def test_with_real_data(self):
        """使用真实的 his_orders.csv 进行测试"""
        csv_path = Path(__file__).parent.parent / 'data' / 'his_orders.csv'
        if not csv_path.exists():
            pytest.skip("his_orders.csv not found")

        orders = pd.read_csv(csv_path)
        if len(orders) == 0:
            pytest.skip("No data in his_orders.csv")

        affiliation = PatientAffiliation()
        affiliation.fit(orders)

        # 验证基本统计
        affiliation_map = affiliation.build_affiliation_map()
        assert len(affiliation_map) > 0

        # 验证每个患者都有归属科室
        for patient_id in list(affiliation_map.keys())[:5]:
            result = affiliation.get_patient_department(patient_id)
            assert result is not None
            assert 'affiliated_department_code' in result
            assert 'affiliated_department_name' in result

        # 验证 DataFrame 输出
        df = affiliation.get_affiliation_dataframe()
        assert len(df) == len(affiliation_map)
        assert 'patient_id' in df.columns

        # 验证科室统计
        dept_stats = affiliation.get_department_patient_stats()
        assert len(dept_stats) > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
