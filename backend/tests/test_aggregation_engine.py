"""AggregationEngine 单元测试

测试时段汇总、每日汇总和整体统计的计算逻辑。
"""

import pandas as pd
import numpy as np
import pytest

from services.excel_processor import AggregationEngine
from services.models import OverallSummary


@pytest.fixture
def engine():
    return AggregationEngine()


@pytest.fixture
def sample_df():
    """标准测试数据"""
    return pd.DataFrame({
        "日期": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-02", "2024-01-02"]),
        "时段": ["00:00-01:00", "01:00-02:00", "00:00-01:00", "01:00-02:00"],
        "电量": [100.0, 200.0, 150.0, 250.0],
        "电价": [300.0, 350.0, 320.0, 340.0],
    })


class TestPeriodSummary:
    """时段汇总计算测试"""

    def test_basic_grouping(self, engine, sample_df):
        """基本分组汇总"""
        result = engine.period_summary(sample_df)
        assert len(result) == 4
        assert list(result.columns) == ["日期", "时段", "总电量", "加权均价"]

    def test_sum_quantity(self, engine):
        """同一日期+时段的电量求和"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "00:00-01:00"],
            "电量": [100.0, 200.0],
            "电价": [300.0, 350.0],
        })
        result = engine.period_summary(df)
        assert len(result) == 1
        assert result.iloc[0]["总电量"] == 300.0

    def test_weighted_average_price(self, engine):
        """加权均价计算正确性"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "00:00-01:00"],
            "电量": [100.0, 200.0],
            "电价": [300.0, 350.0],
        })
        result = engine.period_summary(df)
        # 加权均价 = (100*300 + 200*350) / (100+200) = 100000/300 = 333.33
        expected = round((100 * 300 + 200 * 350) / 300, 2)
        assert result.iloc[0]["加权均价"] == expected

    def test_zero_quantity_weighted_price_none(self, engine):
        """总电量为 0 时加权均价为 None"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "00:00-01:00"],
            "电量": [0.0, 0.0],
            "电价": [300.0, 350.0],
        })
        result = engine.period_summary(df)
        assert result.iloc[0]["总电量"] == 0.0
        assert result.iloc[0]["加权均价"] is None

    def test_result_rounded_to_2_decimals(self, engine):
        """结果保留 2 位小数"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "00:00-01:00"],
            "电量": [100.0, 200.0],
            "电价": [333.333, 666.666],
        })
        result = engine.period_summary(df)
        # 总电量 = 300.0
        assert result.iloc[0]["总电量"] == 300.0
        # 加权均价 = (100*333.333 + 200*666.666) / 300 = 555.555 -> 555.56
        expected = round((100 * 333.333 + 200 * 666.666) / 300, 2)
        assert result.iloc[0]["加权均价"] == expected

    def test_sorted_by_date_and_period(self, engine):
        """结果按日期升序、时段升序排列"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-02", "2024-01-01", "2024-01-01"]),
            "时段": ["01:00-02:00", "01:00-02:00", "00:00-01:00"],
            "电量": [100.0, 200.0, 150.0],
            "电价": [300.0, 350.0, 320.0],
        })
        result = engine.period_summary(df)
        # 应该按日期升序，同日期内按时段升序
        assert result.iloc[0]["时段"] == "00:00-01:00"
        assert result.iloc[1]["时段"] == "01:00-02:00"
        assert result.iloc[2]["日期"] == pd.Timestamp("2024-01-02")

    def test_empty_dataframe(self, engine):
        """空 DataFrame 返回空结果"""
        df = pd.DataFrame(columns=["日期", "时段", "电量", "电价"])
        result = engine.period_summary(df)
        assert len(result) == 0
        assert list(result.columns) == ["日期", "时段", "总电量", "加权均价"]


class TestDailySummary:
    """每日汇总计算测试"""

    def test_basic_grouping(self, engine, sample_df):
        """基本按日期分组"""
        result = engine.daily_summary(sample_df)
        assert len(result) == 2
        assert list(result.columns) == ["日期", "日总电量", "日加权均价"]

    def test_daily_sum_quantity(self, engine, sample_df):
        """日总电量计算"""
        result = engine.daily_summary(sample_df)
        # 2024-01-01: 100 + 200 = 300
        assert result.iloc[0]["日总电量"] == 300.0
        # 2024-01-02: 150 + 250 = 400
        assert result.iloc[1]["日总电量"] == 400.0

    def test_daily_weighted_average_price(self, engine, sample_df):
        """日加权均价计算"""
        result = engine.daily_summary(sample_df)
        # 2024-01-01: (100*300 + 200*350) / 300 = 333.33
        expected_day1 = round((100 * 300 + 200 * 350) / 300, 2)
        assert result.iloc[0]["日加权均价"] == expected_day1
        # 2024-01-02: (150*320 + 250*340) / 400 = 332.5
        expected_day2 = round((150 * 320 + 250 * 340) / 400, 2)
        assert result.iloc[1]["日加权均价"] == expected_day2

    def test_zero_daily_quantity_weighted_price_none(self, engine):
        """日总电量为 0 时日加权均价为 None"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "01:00-02:00"],
            "电量": [0.0, 0.0],
            "电价": [300.0, 350.0],
        })
        result = engine.daily_summary(df)
        assert result.iloc[0]["日总电量"] == 0.0
        assert result.iloc[0]["日加权均价"] is None

    def test_sorted_by_date(self, engine):
        """结果按日期升序排列"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-03", "2024-01-01", "2024-01-02"]),
            "时段": ["00:00-01:00", "00:00-01:00", "00:00-01:00"],
            "电量": [100.0, 200.0, 150.0],
            "电价": [300.0, 350.0, 320.0],
        })
        result = engine.daily_summary(df)
        assert result.iloc[0]["日期"] == pd.Timestamp("2024-01-01")
        assert result.iloc[1]["日期"] == pd.Timestamp("2024-01-02")
        assert result.iloc[2]["日期"] == pd.Timestamp("2024-01-03")

    def test_result_rounded_to_2_decimals(self, engine):
        """结果保留 2 位小数"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "01:00-02:00", "02:00-03:00"],
            "电量": [100.0, 200.0, 300.0],
            "电价": [333.333, 666.666, 111.111],
        })
        result = engine.daily_summary(df)
        expected_qty = round(100 + 200 + 300, 2)
        assert result.iloc[0]["日总电量"] == expected_qty
        expected_price = round(
            (100 * 333.333 + 200 * 666.666 + 300 * 111.111) / 600, 2
        )
        assert result.iloc[0]["日加权均价"] == expected_price

    def test_empty_dataframe(self, engine):
        """空 DataFrame 返回空结果"""
        df = pd.DataFrame(columns=["日期", "时段", "电量", "电价"])
        result = engine.daily_summary(df)
        assert len(result) == 0
        assert list(result.columns) == ["日期", "日总电量", "日加权均价"]


class TestOverallSummary:
    """整体汇总统计测试"""

    def test_basic_calculation(self, engine, sample_df):
        """基本整体统计"""
        result = engine.overall_summary(sample_df, abnormal_count=0)
        assert isinstance(result, OverallSummary)
        # 总电量 = 100 + 200 + 150 + 250 = 700
        assert result.total_quantity == 700.0
        # 加权均价 = (100*300 + 200*350 + 150*320 + 250*340) / 700
        expected_price = round(
            (100 * 300 + 200 * 350 + 150 * 320 + 250 * 340) / 700, 2
        )
        assert result.weighted_avg_price == expected_price
        assert result.abnormal_count == 0

    def test_zero_total_quantity(self, engine):
        """总电量为 0 时整体加权均价为 0"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01"]),
            "时段": ["00:00-01:00"],
            "电量": [0.0],
            "电价": [300.0],
        })
        result = engine.overall_summary(df, abnormal_count=0)
        assert result.total_quantity == 0.0
        assert result.weighted_avg_price == 0.0

    def test_empty_dataframe(self, engine):
        """空 DataFrame 返回零值"""
        df = pd.DataFrame(columns=["日期", "时段", "电量", "电价"])
        result = engine.overall_summary(df, abnormal_count=5)
        assert result.total_quantity == 0.0
        assert result.weighted_avg_price == 0.0
        assert result.abnormal_count == 5

    def test_abnormal_count_passed_through(self, engine, sample_df):
        """异常条数正确传递"""
        result = engine.overall_summary(sample_df, abnormal_count=3)
        assert result.abnormal_count == 3

    def test_result_rounded_to_2_decimals(self, engine):
        """结果保留 2 位小数"""
        df = pd.DataFrame({
            "日期": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-01"]),
            "时段": ["00:00-01:00", "01:00-02:00", "02:00-03:00"],
            "电量": [100.0, 200.0, 300.0],
            "电价": [333.333, 666.666, 111.111],
        })
        result = engine.overall_summary(df, abnormal_count=0)
        assert result.total_quantity == 600.0
        expected_price = round(
            (100 * 333.333 + 200 * 666.666 + 300 * 111.111) / 600, 2
        )
        assert result.weighted_avg_price == expected_price
