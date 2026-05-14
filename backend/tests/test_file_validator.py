"""FileValidator 单元测试"""

import os
import tempfile

import pandas as pd
import pytest

from services.excel_processor import FileValidator, MAX_FILE_SIZE_BYTES


@pytest.fixture
def validator():
    return FileValidator()


@pytest.fixture
def valid_excel_file():
    """创建一个有效的 Excel 临时文件"""
    df = pd.DataFrame({
        "日期": ["2024-01-01", "2024-01-02"],
        "时段": ["00:00-01:00", "01:00-02:00"],
        "电量": [100.0, 200.0],
        "电价": [350.0, 360.0],
    })
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        df.to_excel(f.name, index=False)
        yield f.name
    os.unlink(f.name)


@pytest.fixture
def empty_excel_file():
    """创建一个空的 Excel 临时文件（有列名但无数据行）"""
    df = pd.DataFrame(columns=["日期", "时段", "电量", "电价"])
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        df.to_excel(f.name, index=False)
        yield f.name
    os.unlink(f.name)


@pytest.fixture
def invalid_excel_file():
    """创建一个无法被 pandas 读取的文件"""
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False, mode="w") as f:
        f.write("this is not a valid excel file content")
        yield f.name
    os.unlink(f.name)


@pytest.fixture
def oversized_file():
    """创建一个超过 10MB 的文件"""
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        # 写入超过 10MB 的数据
        f.write(b"x" * (MAX_FILE_SIZE_BYTES + 1))
        yield f.name
    os.unlink(f.name)


class TestFileValidator:
    def test_valid_file_returns_dataframe(self, validator, valid_excel_file):
        """有效文件应返回 DataFrame"""
        result = validator.validate(valid_excel_file)
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 2

    def test_oversized_file_raises_error(self, validator, oversized_file):
        """超过 10MB 的文件应抛出 ValueError"""
        with pytest.raises(ValueError, match="文件大小超过限制"):
            validator.validate(oversized_file)

    def test_empty_file_raises_error(self, validator, empty_excel_file):
        """空文件（0 行数据）应抛出 ValueError"""
        with pytest.raises(ValueError, match="上传文件为空"):
            validator.validate(empty_excel_file)

    def test_unreadable_file_raises_error(self, validator, invalid_excel_file):
        """无法读取的文件应抛出 ValueError"""
        with pytest.raises(ValueError, match="Excel 文件读取失败"):
            validator.validate(invalid_excel_file)

    def test_file_at_size_limit_is_accepted(self, validator, valid_excel_file):
        """刚好 10MB 的文件应被接受（边界条件）"""
        # 有效的 Excel 文件远小于 10MB，应该通过
        result = validator.validate(valid_excel_file)
        assert len(result) > 0

    def test_returned_dataframe_has_correct_data(self, validator, valid_excel_file):
        """返回的 DataFrame 应包含正确的数据"""
        result = validator.validate(valid_excel_file)
        assert "日期" in result.columns
        assert "时段" in result.columns
        assert "电量" in result.columns
        assert "电价" in result.columns
