"""
HIS 医嘱数据验证和清洗模块
对输入的 HIS 医嘱数据进行格式验证和清洗
"""

import pandas as pd
from pathlib import Path
from typing import Optional, Dict, List, Tuple, Any
from dataclasses import dataclass, field


@dataclass
class ValidationError:
    """验证错误信息"""
    field: str
    record_index: int
    error_type: str
    error_message: str
    original_value: Any = None


@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool
    total_records: int = 0
    valid_records: int = 0
    invalid_records: int = 0
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def add_error(self, error: ValidationError):
        self.errors.append(error)
        self.is_valid = False

    def add_warning(self, warning: str):
        self.warnings.append(warning)


@dataclass
class CleaningResult:
    """清洗结果"""
    original_count: int = 0
    after_cleaning_count: int = 0
    duplicates_removed: int = 0
    nulls_filled: Dict[str, int] = field(default_factory=dict)
    date_errors_fixed: int = 0
    format_errors_fixed: Dict[str, int] = field(default_factory=dict)
    outliers_handled: int = 0


class DataValidator:
    """HIS 医嘱数据验证器"""

    # 必填字段列表
    REQUIRED_FIELDS = [
        'doctor_id', 'department_code', 'department_name',
        'patient_id', 'visit_id', 'patient_type',
        'drug_code', 'drug_name', 'dosage', 'dosage_unit', 'usage',
        'order_time', 'dispense_time'
    ]

    # 数值字段
    NUMERIC_FIELDS = ['dosage']

    # 日期字段
    DATE_FIELDS = ['order_time', 'dispense_time']

    # 枚举字段及有效值
    ENUM_FIELDS = {
        'patient_type': ['门诊', '住院']
    }

    # 字段最大长度
    MAX_LENGTH = {
        'doctor_id': 20,
        'department_code': 10,
        'department_name': 50,
        'patient_id': 20,
        'visit_id': 20,
        'patient_type': 10,
        'drug_code': 20,
        'drug_name': 100,
        'dosage': 20,
        'dosage_unit': 20,
        'usage': 50,
    }

    def __init__(self):
        self._validation_result: Optional[ValidationResult] = None
        self._cleaning_result: Optional[CleaningResult] = None
        self._df: Optional[pd.DataFrame] = None

    def validate_order_record(self, record: Dict) -> Tuple[bool, List[str]]:
        """
        验证单条医嘱记录的完整性

        Args:
            record: 医嘱记录字典

        Returns:
            Tuple[bool, List[str]]: (是否有效, 错误信息列表)
        """
        errors = []

        # 检查必填字段
        for field_name in self.REQUIRED_FIELDS:
            if field_name not in record:
                errors.append(f"缺少必填字段: {field_name}")
                continue

            value = record[field_name]

            # 检查空值
            if value is None or (isinstance(value, str) and value.strip() == ''):
                errors.append(f"字段 {field_name} 不能为空")
                continue

            # 检查数值字段
            if field_name in self.NUMERIC_FIELDS:
                try:
                    float(value)
                except (ValueError, TypeError):
                    errors.append(f"字段 {field_name} 必须是数值，当前值: {value}")

            # 检查枚举字段
            if field_name in self.ENUM_FIELDS:
                if value not in self.ENUM_FIELDS[field_name]:
                    errors.append(
                        f"字段 {field_name} 值必须在 {self.ENUM_FIELDS[field_name]} 之中，当前值: {value}"
                    )

            # 检查字段长度
            if field_name in self.MAX_LENGTH:
                if len(str(value)) > self.MAX_LENGTH[field_name]:
                    errors.append(
                        f"字段 {field_name} 长度超过限制 ({self.MAX_LENGTH[field_name]})，当前值: {value}"
                    )

        # 检查日期格式
        for date_field in self.DATE_FIELDS:
            if date_field in record and record[date_field]:
                try:
                    pd.to_datetime(record[date_field])
                except Exception:
                    errors.append(f"字段 {date_field} 日期格式错误: {record[date_field]}")

        # 检查发药时间是否早于开方时间
        if ('order_time' in record and 'dispense_time' in record and
            record['order_time'] and record['dispense_time']):
            try:
                order_time = pd.to_datetime(record['order_time'])
                dispense_time = pd.to_datetime(record['dispense_time'])
                if dispense_time < order_time:
                    errors.append(
                        f"发药时间 ({dispense_time}) 早于开方时间 ({order_time})，时间逻辑错误"
                    )
            except Exception:
                pass  # 日期解析错误已在上面检查

        return len(errors) == 0, errors

    def validate_csv(self, csv_path: str) -> ValidationResult:
        """
        验证 CSV 文件格式

        Args:
            csv_path: CSV 文件路径

        Returns:
            ValidationResult: 验证结果
        """
        result = ValidationResult(is_valid=True, total_records=0)
        self._validation_result = result  # 保存到实例变量

        # 检查文件是否存在
        if not Path(csv_path).exists():
            result.add_error(ValidationError(
                field="file",
                record_index=-1,
                error_type="file_not_found",
                error_message=f"文件不存在: {csv_path}"
            ))
            return result

        # 检查文件是否为空
        if Path(csv_path).stat().st_size == 0:
            result.add_error(ValidationError(
                field="file",
                record_index=-1,
                error_type="empty_file",
                error_message="文件为空"
            ))
            return result

        # 尝试读取 CSV
        try:
            df = pd.read_csv(csv_path, encoding='utf-8')
        except Exception as e:
            result.add_error(ValidationError(
                field="file",
                record_index=-1,
                error_type="read_error",
                error_message=f"读取 CSV 文件失败: {str(e)}"
            ))
            return result

        result.total_records = len(df)

        # 检查必填字段
        missing_fields = set(self.REQUIRED_FIELDS) - set(df.columns)
        if missing_fields:
            result.add_error(ValidationError(
                field="columns",
                record_index=-1,
                error_type="missing_required_fields",
                error_message=f"缺少必填字段: {missing_fields}"
            ))

        # 检查空值情况
        for field_name in self.REQUIRED_FIELDS:
            if field_name in df.columns:
                null_count = df[field_name].isnull().sum()
                if null_count > 0:
                    result.add_warning(f"字段 {field_name} 存在 {null_count} 个空值")

        # 逐条验证记录
        for idx, row in df.iterrows():
            record = row.to_dict()
            is_valid, errors = self.validate_order_record(record)

            if not is_valid:
                result.invalid_records += 1
                for error_msg in errors:
                    result.add_error(ValidationError(
                        field="record",
                        record_index=idx,
                        error_type="validation_error",
                        error_message=error_msg,
                        original_value=str(record)
                    ))
            else:
                result.valid_records += 1

        return result

    def clean_data(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, CleaningResult]:
        """
        清洗数据（去重、补全、格式标准化）

        Args:
            df: 原始 DataFrame

        Returns:
            Tuple[pd.DataFrame, CleaningResult]: (清洗后的 DataFrame, 清洗结果)
        """
        result = CleaningResult()
        result.original_count = len(df)
        cleaned_df = df.copy()

        # 1. 去重处理
        before_dedup = len(cleaned_df)
        # 基于所有字段的去重
        cleaned_df = cleaned_df.drop_duplicates()
        result.duplicates_removed = before_dedup - len(cleaned_df)

        # 2. 空值处理
        for field_name in self.REQUIRED_FIELDS:
            if field_name not in cleaned_df.columns:
                continue

            null_count = cleaned_df[field_name].isnull().sum()
            if null_count > 0:
                result.nulls_filled[field_name] = int(null_count)

                if field_name in self.NUMERIC_FIELDS:
                    # 数值字段用中位数填充
                    median_val = cleaned_df[field_name].median()
                    # 如果中位数也是NaN（全是空值或单条空值），使用默认值0
                    if pd.isna(median_val):
                        median_val = 0.0
                    cleaned_df[field_name] = cleaned_df[field_name].fillna(median_val)
                elif field_name in self.ENUM_FIELDS:
                    # 枚举字段用第一个有效值填充
                    valid_values = cleaned_df[field_name].dropna().unique()
                    if len(valid_values) > 0:
                        cleaned_df[field_name] = cleaned_df[field_name].fillna(valid_values[0])
                elif field_name in self.DATE_FIELDS:
                    # 日期字段删除该记录（不宜填充假日期）
                    cleaned_df = cleaned_df[cleaned_df[field_name].notna()]
                else:
                    # 其他字段用空字符串填充
                    cleaned_df[field_name] = cleaned_df[field_name].fillna('')

        # 3. 日期格式标准化
        for date_field in self.DATE_FIELDS:
            if date_field in cleaned_df.columns:
                before_date_parse = len(cleaned_df)
                try:
                    cleaned_df[date_field] = pd.to_datetime(
                        cleaned_df[date_field],
                        errors='coerce'
                    )
                    # 将无效日期转为 NaT，然后删除这些记录
                    invalid_dates = cleaned_df[date_field].isna()
                    cleaned_df = cleaned_df[~invalid_dates]
                    result.date_errors_fixed = before_date_parse - len(cleaned_df)
                except Exception:
                    pass

        # 4. 数值字段格式标准化
        for num_field in self.NUMERIC_FIELDS:
            if num_field in cleaned_df.columns:
                before_parse = len(cleaned_df)
                cleaned_df[num_field] = pd.to_numeric(cleaned_df[num_field], errors='coerce')
                # 用中位数填充无法转换的数值
                median_val = cleaned_df[num_field].median()
                # 如果中位数也是NaN，使用默认值0
                if pd.isna(median_val):
                    median_val = 0.0
                cleaned_df[num_field] = cleaned_df[num_field].fillna(median_val)
                result.format_errors_fixed[num_field] = before_parse - cleaned_df[num_field].isna().sum()

        # 5. 字符串字段去除首尾空白
        string_fields = ['doctor_id', 'department_code', 'department_name',
                         'patient_id', 'visit_id', 'patient_type',
                         'drug_code', 'drug_name', 'dosage_unit', 'usage']
        for field_name in string_fields:
            if field_name in cleaned_df.columns:
                cleaned_df[field_name] = cleaned_df[field_name].astype(str).str.strip()

        # 6. 枚举字段值标准化
        for enum_field, valid_values in self.ENUM_FIELDS.items():
            if enum_field in cleaned_df.columns:
                # 将不在有效值列表中的值转为第一个有效值
                invalid_mask = ~cleaned_df[enum_field].isin(valid_values)
                invalid_count = invalid_mask.sum()
                if invalid_count > 0:
                    result.format_errors_fixed[enum_field] = int(invalid_count)
                    cleaned_df.loc[invalid_mask, enum_field] = valid_values[0]

        # 7. 异常值处理：发药时间早于开方时间的记录标记或删除
        if 'order_time' in cleaned_df.columns and 'dispense_time' in cleaned_df.columns:
            len(cleaned_df)
            # 计算时间差（小时）
            time_diff = (cleaned_df['dispense_time'] - cleaned_df['order_time']).dt.total_seconds() / 3600
            # 标记异常：发药时间早于开方时间（负值）或超过30天
            outlier_mask = (time_diff < 0) | (time_diff > 720)
            result.outliers_handled = outlier_mask.sum()
            # 删除极端异常记录（保留正常范围内的数据）
            cleaned_df = cleaned_df[~outlier_mask]

        result.after_cleaning_count = len(cleaned_df)

        return cleaned_df, result

    def get_validation_report(self) -> Dict[str, Any]:
        """
        返回验证结果摘要

        Returns:
            Dict: 验证结果摘要
        """
        if self._validation_result is None:
            return {
                'status': 'not_validated',
                'message': '尚未进行数据验证'
            }

        result = self._validation_result

        report = {
            'status': 'valid' if result.is_valid else 'invalid',
            'total_records': result.total_records,
            'valid_records': result.valid_records,
            'invalid_records': result.invalid_records,
            'validation_rate': f"{(result.valid_records / result.total_records * 100):.2f}%" if result.total_records > 0 else "N/A",
            'errors': [],
            'warnings': result.warnings
        }

        # 按错误类型分组
        error_types = {}
        for error in result.errors:
            if error.error_type not in error_types:
                error_types[error.error_type] = []
            error_types[error.error_type].append({
                'field': error.field,
                'record_index': error.record_index,
                'message': error.error_message
            })

        report['errors_by_type'] = error_types
        report['error_count'] = len(result.errors)
        report['warning_count'] = len(result.warnings)

        return report

    def get_cleaning_report(self) -> Dict[str, Any]:
        """
        返回清洗结果摘要

        Returns:
            Dict: 清洗结果摘要
        """
        if self._cleaning_result is None:
            return {
                'status': 'not_cleaned',
                'message': '尚未进行数据清洗'
            }

        result = self._cleaning_result

        return {
            'status': 'cleaned',
            'original_count': result.original_count,
            'after_cleaning_count': result.after_cleaning_count,
            'records_removed': result.original_count - result.after_cleaning_count,
            'duplicates_removed': result.duplicates_removed,
            'nulls_filled': result.nulls_filled,
            'date_errors_fixed': result.date_errors_fixed,
            'format_errors_fixed': result.format_errors_fixed,
            'outliers_handled': result.outliers_handled,
            'cleaning_rate': f"{(result.after_cleaning_count / result.original_count * 100):.2f}%" if result.original_count > 0 else "N/A"
        }

    def validate_and_clean(
        self,
        csv_path: Optional[str] = None,
        df: Optional[pd.DataFrame] = None
    ) -> Tuple[Optional[pd.DataFrame], ValidationResult, CleaningResult]:
        """
        验证并清洗数据（完整流程）

        Args:
            csv_path: CSV 文件路径（与 df 二选一）
            df: 原始 DataFrame（与 csv_path 二选一）

        Returns:
            Tuple[DataFrame, ValidationResult, CleaningResult]: (清洗后的 DataFrame, 验证结果, 清洗结果)
        """
        # 加载数据
        if csv_path:
            self._validation_result = self.validate_csv(csv_path)
            if self._validation_result.total_records == 0:
                return None, self._validation_result, CleaningResult()
            df = pd.read_csv(csv_path, encoding='utf-8')
        elif df is not None:
            self._validation_result = ValidationResult(is_valid=True, total_records=len(df))
            self._validation_result.valid_records = len(df)
        else:
            raise ValueError("必须提供 csv_path 或 df 参数")

        self._df = df

        # 清洗数据
        cleaned_df, self._cleaning_result = self.clean_data(df)

        return cleaned_df, self._validation_result, self._cleaning_result

    @property
    def validation_result(self) -> Optional[ValidationResult]:
        """获取验证结果"""
        return self._validation_result

    @property
    def cleaning_result(self) -> Optional[CleaningResult]:
        """获取清洗结果"""
        return self._cleaning_result


def validate_and_clean_file(csv_path: str) -> Tuple[Optional[pd.DataFrame], Dict[str, Any], Dict[str, Any]]:
    """
    便捷函数：验证并清洗 CSV 文件

    Args:
        csv_path: CSV 文件路径

    Returns:
        Tuple[DataFrame, validation_report, cleaning_report]: 清洗后的数据及报告
    """
    validator = DataValidator()
    cleaned_df, validation_result, cleaning_result = validator.validate_and_clean(csv_path=csv_path)
    return cleaned_df, validator.get_validation_report(), validator.get_cleaning_report()
