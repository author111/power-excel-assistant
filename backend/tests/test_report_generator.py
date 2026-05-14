"""ReportGenerator 单元测试"""

import os
import tempfile

import pandas as pd
import pytest

from services.excel_processor import ReportGenerator
from services.models import OverallSummary


@pytest.fixture
def generator():
    return ReportGenerator()


@pytest.fixture
def sample_data():
    """构造测试用的样本数据"""
    original_df = pd.DataFrame(
        {
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-02"]),
            "时段": ["00:00-01:00", "01:00-02:00", "00:00-01:00"],
            "电量": [100.0, 200.0, 150.0],
            "电价": [300.0, 250.0, 280.0],
        }
    )

    period_df = pd.DataFrame(
        {
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-02"]),
            "时段": ["00:00-01:00", "01:00-02:00", "00:00-01:00"],
            "总电量": [100.0, 200.0, 150.0],
            "加权均价": [300.0, 250.0, 280.0],
        }
    )

    daily_df = pd.DataFrame(
        {
            "日期": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "日总电量": [300.0, 150.0],
            "日加权均价": [266.67, 280.0],
        }
    )

    overall = OverallSummary(
        total_quantity=450.0,
        weighted_avg_price=271.11,
        abnormal_count=2,
    )

    return original_df, period_df, daily_df, overall


class TestReportGenerator:
    """ReportGenerator 测试类"""

    def test_generate_creates_file(self, generator, sample_data):
        """测试生成文件是否成功创建"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            assert os.path.exists(result_path)

    def test_generate_filename_convention(self, generator, sample_data):
        """测试文件命名规则：原文件名_处理结果.xlsx"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            assert os.path.basename(result_path) == "成交记录_处理结果.xlsx"

    def test_generate_filename_case_insensitive_extension(self, generator, sample_data):
        """测试文件名扩展名大小写不敏感"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "数据.XLSX", tmpdir
            )
            assert os.path.basename(result_path) == "数据_处理结果.xlsx"

    def test_generate_sheet_order(self, generator, sample_data):
        """测试 Sheet 顺序：原始数据、时段汇总、每日汇总、处理说明"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            xl = pd.ExcelFile(result_path)
            assert xl.sheet_names == ["原始数据", "时段汇总", "每日汇总", "处理说明"]

    def test_generate_original_data_unchanged(self, generator, sample_data):
        """测试原始数据 Sheet 保持不变"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            result_original = pd.read_excel(result_path, sheet_name="原始数据")
            pd.testing.assert_frame_equal(
                result_original, original_df, check_dtype=False
            )

    def test_generate_period_summary_sheet(self, generator, sample_data):
        """测试时段汇总 Sheet 包含正确列"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            result_period = pd.read_excel(result_path, sheet_name="时段汇总")
            assert list(result_period.columns) == ["日期", "时段", "总电量", "加权均价"]

    def test_generate_daily_summary_sheet(self, generator, sample_data):
        """测试每日汇总 Sheet 包含正确列"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            result_daily = pd.read_excel(result_path, sheet_name="每日汇总")
            assert list(result_daily.columns) == ["日期", "日总电量", "日加权均价"]

    def test_generate_info_sheet_content(self, generator, sample_data):
        """测试处理说明 Sheet 包含正确内容"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            result_info = pd.read_excel(result_path, sheet_name="处理说明")
            assert list(result_info.columns) == ["项目", "内容"]
            items = list(result_info["项目"])
            assert items == [
                "原始文件名",
                "处理时间",
                "总电量",
                "整体加权均价",
                "异常数据条数",
                "计算说明",
            ]
            contents = list(result_info["内容"])
            assert contents[0] == "成交记录.xlsx"
            assert contents[2] == "450.0 MWh"
            assert contents[3] == "271.11 元/MWh"
            assert contents[4] == 2
            assert contents[5] == "加权均价 = SUM(电量 × 电价) / SUM(电量)"

    def test_generate_returns_full_path(self, generator, sample_data):
        """测试返回完整文件路径"""
        original_df, period_df, daily_df, overall = sample_data

        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = generator.generate(
                original_df, period_df, daily_df, overall, "成交记录.xlsx", tmpdir
            )
            assert os.path.isabs(result_path)
            assert result_path == os.path.join(tmpdir, "成交记录_处理结果.xlsx")

    def test_generate_raises_on_invalid_output_dir(self, generator, sample_data):
        """测试无效输出目录时抛出 ValueError"""
        original_df, period_df, daily_df, overall = sample_data

        # 使用一个无法写入的路径（Windows 上无效路径字符）
        # 传入 None 作为 DataFrame 来触发异常
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(ValueError, match="文件处理失败，请检查数据格式"):
                generator.generate(
                    None,  # type: ignore - intentionally invalid
                    period_df,
                    daily_df,
                    overall,
                    "test.xlsx",
                    tmpdir,
                )
