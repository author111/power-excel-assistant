"""FieldValidator 单元测试"""

import numpy as np
import pandas as pd
import pytest

from services.excel_processor import FieldValidator


@pytest.fixture
def validator():
    return FieldValidator()


@pytest.fixture
def valid_df():
    """标准有效 DataFrame"""
    return pd.DataFrame({
        "日期": ["2024-01-01", "2024-01-02", "2024-01-03"],
        "时段": ["00:00-01:00", "01:00-02:00", "02:00-03:00"],
        "电量": [100.5, 200.0, 150.3],
        "电价": [350.0, 360.5, 340.0],
    })


class TestFieldValidatorColumnCheck:
    """测试列名校验"""

    def test_valid_columns_pass(self, validator, valid_df):
        """包含全部必要列名时校验通过"""
        result = validator.validate(valid_df)
        assert len(result.valid_df) == 3
        assert result.abnormal_count == 0
        assert result.total_rows == 3

    def test_columns_with_spaces_pass(self, validator):
        """列名前后有空格时仍能匹配"""
        df = pd.DataFrame({
            " 日期 ": ["2024-01-01"],
            " 时段": ["00:00-01:00"],
            "电量 ": [100.0],
            " 电价 ": [350.0],
        })
        result = validator.validate(df)
        assert len(result.valid_df) == 1

    def test_missing_single_column_raises(self, validator):
        """缺少单个必要列名时抛出 ValueError"""
        df = pd.DataFrame({
            "日期": ["2024-01-01"],
            "时段": ["00:00-01:00"],
            "电量": [100.0],
        })
        with pytest.raises(ValueError, match="缺少必要字段：电价"):
            validator.validate(df)

    def test_missing_multiple_columns_raises(self, validator):
        """缺少多个必要列名时抛出 ValueError 并列出所有缺少字段"""
        df = pd.DataFrame({
            "日期": ["2024-01-01"],
            "其他": ["abc"],
        })
        with pytest.raises(ValueError, match="缺少必要字段：时段、电量、电价"):
            validator.validate(df)

    def test_missing_all_columns_raises(self, validator):
        """缺少全部必要列名时抛出 ValueError"""
        df = pd.DataFrame({
            "A": [1],
            "B": [2],
        })
        with pytest.raises(ValueError, match="缺少必要字段：日期、时段、电量、电价"):
            validator.validate(df)


class TestFieldValidatorDateConversion:
    """测试日期列转换"""

    def test_yyyy_mm_dd_format(self, validator):
        """支持 YYYY-MM-DD 格式"""
        df = pd.DataFrame({
            "日期": ["2024-01-15"],
            "时段": ["00:00-01:00"],
            "电量": [100.0],
            "电价": [350.0],
        })
        result = validator.validate(df)
        assert result.valid_df["日期"].iloc[0] == pd.Timestamp("2024-01-15")

    def test_yyyy_slash_mm_slash_dd_format(self, validator):
        """支持 YYYY/MM/DD 格式"""
        df = pd.DataFrame({
            "日期": ["2024/01/15"],
            "时段": ["00:00-01:00"],
            "电量": [100.0],
            "电价": [350.0],
        })
        result = validator.validate(df)
        assert result.valid_df["日期"].iloc[0] == pd.Timestamp("2024-01-15")

    def test_invalid_date_marked_abnormal(self, validator):
        """无效日期标记为异常"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "not-a-date", "2024-01-03"],
            "时段": ["00:00-01:00", "01:00-02:00", "02:00-03:00"],
            "电量": [100.0, 200.0, 150.0],
            "电价": [350.0, 360.0, 340.0],
        })
        result = validator.validate(df)
        assert result.abnormal_count == 1
        assert len(result.valid_df) == 2
        assert result.total_rows == 3


class TestFieldValidatorNumericConversion:
    """测试数字列转换"""

    def test_valid_numeric_values(self, validator, valid_df):
        """有效数字值正常转换"""
        result = validator.validate(valid_df)
        assert result.valid_df["电量"].dtype == np.float64
        assert result.valid_df["电价"].dtype == np.float64

    def test_non_numeric_quantity_marked_abnormal(self, validator):
        """电量列非数字值标记为异常"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "2024-01-02"],
            "时段": ["00:00-01:00", "01:00-02:00"],
            "电量": [100.0, "abc"],
            "电价": [350.0, 360.0],
        })
        result = validator.validate(df)
        assert result.abnormal_count == 1
        assert len(result.valid_df) == 1

    def test_non_numeric_price_marked_abnormal(self, validator):
        """电价列非数字值标记为异常"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "2024-01-02"],
            "时段": ["00:00-01:00", "01:00-02:00"],
            "电量": [100.0, 200.0],
            "电价": [350.0, "xyz"],
        })
        result = validator.validate(df)
        assert result.abnormal_count == 1
        assert len(result.valid_df) == 1


class TestFieldValidatorPeriodConversion:
    """测试时段列转换"""

    def test_period_converted_to_string(self, validator, valid_df):
        """时段列转为字符串"""
        result = validator.validate(valid_df)
        assert result.valid_df["时段"].dtype == object

    def test_empty_period_marked_abnormal(self, validator):
        """空时段标记为异常"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "2024-01-02"],
            "时段": ["00:00-01:00", None],
            "电量": [100.0, 200.0],
            "电价": [350.0, 360.0],
        })
        result = validator.validate(df)
        assert result.abnormal_count == 1
        assert len(result.valid_df) == 1


class TestFieldValidatorAbnormalHandling:
    """测试异常数据处理"""

    def test_multiple_abnormal_fields_in_one_row(self, validator):
        """同一行多个字段异常只计为一条异常"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "invalid"],
            "时段": ["00:00-01:00", None],
            "电量": [100.0, "abc"],
            "电价": [350.0, "xyz"],
        })
        result = validator.validate(df)
        assert result.abnormal_count == 1
        assert result.total_rows == 2

    def test_all_rows_abnormal_raises(self, validator):
        """全部行异常时抛出 ValueError"""
        df = pd.DataFrame({
            "日期": ["invalid", "also-invalid"],
            "时段": [None, None],
            "电量": ["abc", "def"],
            "电价": ["xyz", "uvw"],
        })
        with pytest.raises(ValueError, match="所有数据行均校验失败，无有效数据可处理"):
            validator.validate(df)

    def test_row_count_conservation(self, validator):
        """有效行数 + 异常行数 = 总行数"""
        df = pd.DataFrame({
            "日期": ["2024-01-01", "invalid", "2024-01-03", "bad"],
            "时段": ["00:00-01:00", "01:00-02:00", "02:00-03:00", "03:00-04:00"],
            "电量": [100.0, 200.0, 150.0, "abc"],
            "电价": [350.0, 360.0, 340.0, 370.0],
        })
        result = validator.validate(df)
        assert len(result.valid_df) + result.abnormal_count == result.total_rows
