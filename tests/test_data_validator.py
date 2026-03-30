"""
数据验证和清洗模块单元测试
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import tempfile

from src.data_validator import (
    DataValidator,
    ValidationError,
    ValidationResult,
    CleaningResult,
    validate_and_clean_file
)


class TestDataValidatorInit:
    """测试 DataValidator 初始化"""

    def test_init(self):
        """测试初始化"""
        validator = DataValidator()
        assert validator._validation_result is None
        assert validator._cleaning_result is None
        assert validator._df is None

    def test_required_fields(self):
        """测试必填字段定义"""
        validator = DataValidator()
        assert 'doctor_id' in validator.REQUIRED_FIELDS
        assert 'department_code' in validator.REQUIRED_FIELDS
        assert 'patient_id' in validator.REQUIRED_FIELDS
        assert 'order_time' in validator.REQUIRED_FIELDS
        assert 'dispense_time' in validator.REQUIRED_FIELDS


class TestValidateOrderRecord:
    """测试单条记录验证"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()
        self.valid_record = {
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }

    def test_valid_record(self):
        """测试有效记录"""
        is_valid, errors = self.validator.validate_order_record(self.valid_record)
        assert is_valid is True
        assert len(errors) == 0

    def test_missing_required_field(self):
        """测试缺少必填字段"""
        record = self.valid_record.copy()
        del record['doctor_id']
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('doctor_id' in e for e in errors)

    def test_empty_required_field(self):
        """测试必填字段为空"""
        record = self.valid_record.copy()
        record['doctor_id'] = ''
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('不能为空' in e for e in errors)

    def test_invalid_numeric_field(self):
        """测试无效数值字段"""
        record = self.valid_record.copy()
        record['dosage'] = 'invalid_number'
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('必须是数值' in e for e in errors)

    def test_invalid_enum_field(self):
        """测试无效枚举字段"""
        record = self.valid_record.copy()
        record['patient_type'] = '无效类型'
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('必须在' in e for e in errors)

    def test_invalid_date_format(self):
        """测试无效日期格式"""
        record = self.valid_record.copy()
        record['order_time'] = 'not_a_date'
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('日期格式错误' in e for e in errors)

    def test_dispense_before_order(self):
        """测试发药时间早于开方时间"""
        record = self.valid_record.copy()
        record['order_time'] = '2024-01-01 10:00:00'
        record['dispense_time'] = '2024-01-01 08:00:00'
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('发药时间' in e and '早于' in e for e in errors)

    def test_field_too_long(self):
        """测试字段长度超限"""
        record = self.valid_record.copy()
        record['doctor_id'] = 'A' * 100  # 超过20字符限制
        is_valid, errors = self.validator.validate_order_record(record)
        assert is_valid is False
        assert any('长度超过限制' in e for e in errors)


class TestValidateCsv:
    """测试 CSV 文件验证"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()
        # 创建临时测试文件
        self.temp_dir = tempfile.mkdtemp()
        self.valid_csv = os.path.join(self.temp_dir, 'valid.csv')
        self.invalid_csv = os.path.join(self.temp_dir, 'invalid.csv')

        # 创建有效数据
        valid_data = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])
        valid_data.to_csv(self.valid_csv, index=False)

        # 创建包含无效数据的 CSV
        invalid_data = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',  # 缺少 patient_id
            'department_name': '心内科',
            'patient_id': '',  # 空值
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])
        invalid_data.to_csv(self.invalid_csv, index=False)

    def test_file_not_found(self):
        """测试文件不存在"""
        result = self.validator.validate_csv('/nonexistent/file.csv')
        assert result.is_valid is False
        assert any(e.error_type == 'file_not_found' for e in result.errors)

    def test_empty_file(self):
        """测试空文件"""
        empty_file = os.path.join(self.temp_dir, 'empty.csv')
        with open(empty_file, 'w') as f:
            f.write('')
        result = self.validator.validate_csv(empty_file)
        assert result.is_valid is False
        assert any(e.error_type == 'empty_file' for e in result.errors)

    def test_valid_csv(self):
        """测试有效 CSV"""
        result = self.validator.validate_csv(self.valid_csv)
        assert result.is_valid is True
        assert result.total_records == 1
        assert result.valid_records == 1
        assert result.invalid_records == 0

    def test_missing_required_columns(self):
        """测试缺少必填列"""
        # 创建缺少列的 CSV
        missing_col_csv = os.path.join(self.temp_dir, 'missing_col.csv')
        df = pd.DataFrame([{'doctor_id': 'DR0101'}])
        df.to_csv(missing_col_csv, index=False)

        result = self.validator.validate_csv(missing_col_csv)
        assert result.is_valid is False
        assert any(e.error_type == 'missing_required_fields' for e in result.errors)

    def teardown_method(self):
        """清理测试文件"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)


class TestCleanData:
    """测试数据清洗"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()

    def test_remove_duplicates(self):
        """测试去重"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }] * 3)  # 3条完全相同的记录

        cleaned_df, result = self.validator.clean_data(df)
        assert result.duplicates_removed == 2
        assert len(cleaned_df) == 1

    def test_fill_null_numerical(self):
        """测试数值字段空值填充"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': None,  # 空值
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])

        cleaned_df, result = self.validator.clean_data(df)
        assert 'dosage' in result.nulls_filled
        assert pd.notna(cleaned_df['dosage'].iloc[0])

    def test_remove_invalid_dates(self):
        """测试删除无效日期记录"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': 'invalid_date',
            'dispense_time': '2024-01-01 08:30:00'
        }])

        cleaned_df, result = self.validator.clean_data(df)
        assert result.date_errors_fixed >= 0
        assert len(cleaned_df) == 0  # 无效日期记录被删除

    def test_string_strip(self):
        """测试字符串去除首尾空白"""
        df = pd.DataFrame([{
            'doctor_id': '  DR0101  ',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])

        cleaned_df, result = self.validator.clean_data(df)
        assert cleaned_df['doctor_id'].iloc[0] == 'DR0101'

    def test_remove_time_anomaly_records(self):
        """测试删除发药时间异常记录"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 10:00:00',
            'dispense_time': '2024-01-01 08:00:00'  # 发药早于开方
        }])

        cleaned_df, result = self.validator.clean_data(df)
        assert result.outliers_handled == 1
        assert len(cleaned_df) == 0


class TestGetReports:
    """测试报告生成"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()

    def test_validation_report_not_validated(self):
        """测试未验证时的报告"""
        report = self.validator.get_validation_report()
        assert report['status'] == 'not_validated'

    def test_cleaning_report_not_cleaned(self):
        """测试未清洗时的报告"""
        report = self.validator.get_cleaning_report()
        assert report['status'] == 'not_cleaned'

    def test_validation_report_after_validate(self):
        """测试验证后的报告"""
        import tempfile
        import os

        # 创建临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            df = pd.DataFrame([{
                'doctor_id': 'DR0101',
                'department_code': 'D01',
                'department_name': '心内科',
                'patient_id': 'P000001',
                'visit_id': 'M000001',
                'patient_type': '门诊',
                'drug_code': 'DRUG001',
                'drug_name': '阿司匹林肠溶片',
                'dosage': 100.0,
                'dosage_unit': 'mg',
                'usage': '口服',
                'order_time': '2024-01-01 08:00:00',
                'dispense_time': '2024-01-01 08:30:00'
            }])
            df.to_csv(f, index=False)
            temp_path = f.name

        try:
            self.validator.validate_csv(temp_path)
            report = self.validator.get_validation_report()
            assert report['status'] == 'valid'
            assert report['total_records'] == 1
            assert report['valid_records'] == 1
        finally:
            os.unlink(temp_path)


class TestValidateAndClean:
    """测试完整验证清洗流程"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()

    def test_validate_and_clean_with_csv(self):
        """测试使用 CSV 文件的完整流程"""
        import tempfile
        import os

        # 创建临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            df = pd.DataFrame([{
                'doctor_id': 'DR0101',
                'department_code': 'D01',
                'department_name': '心内科',
                'patient_id': 'P000001',
                'visit_id': 'M000001',
                'patient_type': '门诊',
                'drug_code': 'DRUG001',
                'drug_name': '阿司匹林肠溶片',
                'dosage': 100.0,
                'dosage_unit': 'mg',
                'usage': '口服',
                'order_time': '2024-01-01 08:00:00',
                'dispense_time': '2024-01-01 08:30:00'
            }])
            df.to_csv(f, index=False)
            temp_path = f.name

        try:
            cleaned_df, val_result, clean_result = self.validator.validate_and_clean(csv_path=temp_path)
            assert cleaned_df is not None
            assert val_result.is_valid is True
            assert clean_result.original_count == 1
        finally:
            os.unlink(temp_path)

    def test_validate_and_clean_with_dataframe(self):
        """测试使用 DataFrame 的完整流程"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])

        cleaned_df, val_result, clean_result = self.validator.validate_and_clean(df=df)
        assert cleaned_df is not None
        assert val_result.is_valid is True
        assert clean_result.original_count == 1


class TestValidateAndCleanFile:
    """测试便捷函数"""

    def test_validate_and_clean_file(self):
        """测试便捷函数"""
        import tempfile
        import os

        # 创建临时文件
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            df = pd.DataFrame([{
                'doctor_id': 'DR0101',
                'department_code': 'D01',
                'department_name': '心内科',
                'patient_id': 'P000001',
                'visit_id': 'M000001',
                'patient_type': '门诊',
                'drug_code': 'DRUG001',
                'drug_name': '阿司匹林肠溶片',
                'dosage': 100.0,
                'dosage_unit': 'mg',
                'usage': '口服',
                'order_time': '2024-01-01 08:00:00',
                'dispense_time': '2024-01-01 08:30:00'
            }])
            df.to_csv(f, index=False)
            temp_path = f.name

        try:
            cleaned_df, val_report, clean_report = validate_and_clean_file(temp_path)
            assert cleaned_df is not None
            assert val_report['status'] == 'valid'
            assert clean_report['status'] == 'cleaned'
        finally:
            os.unlink(temp_path)


class TestEdgeCases:
    """测试边界情况"""

    def setup_method(self):
        """设置测试数据"""
        self.validator = DataValidator()

    def test_empty_dataframe(self):
        """测试空 DataFrame"""
        df = pd.DataFrame()
        cleaned_df, result = self.validator.clean_data(df)
        assert result.original_count == 0
        assert result.after_cleaning_count == 0

    def test_record_with_all_nulls(self):
        """测试全空记录"""
        df = pd.DataFrame([{
            'doctor_id': None,
            'department_code': None,
            'department_name': None,
            'patient_id': None,
            'visit_id': None,
            'patient_type': None,
            'drug_code': None,
            'drug_name': None,
            'dosage': None,
            'dosage_unit': None,
            'usage': None,
            'order_time': None,
            'dispense_time': None
        }])

        cleaned_df, result = self.validator.clean_data(df)
        # 空值记录被删除或填充
        assert result.nulls_filled is not None

    def test_special_characters_in_strings(self):
        """测试字符串中的特殊字符"""
        df = pd.DataFrame([{
            'doctor_id': 'DR0101',
            'department_code': 'D01',
            'department_name': '心内科',
            'patient_id': 'P000001',
            'visit_id': 'M000001',
            'patient_type': '门诊',
            'drug_code': 'DRUG001',
            'drug_name': '阿司匹林肠溶片（含糖）',
            'dosage': 100.0,
            'dosage_unit': 'mg',
            'usage': '口服',
            'order_time': '2024-01-01 08:00:00',
            'dispense_time': '2024-01-01 08:30:00'
        }])

        cleaned_df, result = self.validator.clean_data(df)
        assert len(cleaned_df) == 1
        assert '（含糖）' in cleaned_df['drug_name'].iloc[0]
