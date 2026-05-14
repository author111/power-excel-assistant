"""Excel 处理服务

包含文件校验、字段校验、汇总计算和报表生成的核心处理逻辑。
"""

import datetime
import os

import numpy as np
import pandas as pd

from .models import OverallSummary, ProcessResult, ValidationResult


# 文件大小限制：10MB
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


class FileValidator:
    """文件级别校验

    负责验证上传文件的大小、可读性和内容非空。
    """

    def validate(self, file_path: str) -> pd.DataFrame:
        """校验文件可读性，返回 DataFrame。

        Args:
            file_path: Excel 文件的路径

        Returns:
            pd.DataFrame: 读取成功的 DataFrame

        Raises:
            ValueError: 文件大小超过限制、读取失败或内容为空时抛出
        """
        # 1. 检查文件大小
        file_size = os.path.getsize(file_path)
        if file_size > MAX_FILE_SIZE_BYTES:
            raise ValueError("文件大小超过限制，请上传 10MB 以内的文件")

        # 2. 尝试读取 Excel 文件
        try:
            df = pd.read_excel(file_path)
        except Exception:
            raise ValueError("Excel 文件读取失败，请确认文件格式是否正确")

        # 3. 检查 DataFrame 是否为空
        if len(df) == 0:
            raise ValueError("上传文件为空，请检查后重新上传")

        return df


class FieldValidator:
    """字段级别校验和数据清洗

    负责验证 DataFrame 中必要字段的存在性，执行数据类型转换，
    并标记无法转换的异常数据行。
    """

    REQUIRED_COLUMNS = ["日期", "时段", "电量", "电价"]

    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """校验列名和数据类型，返回有效数据和异常统计。

        Args:
            df: 从 Excel 读取的原始 DataFrame

        Returns:
            ValidationResult: 包含有效数据行、异常条数和总行数

        Raises:
            ValueError: 缺少必要字段或全部数据行均异常时抛出
        """
        total_rows = len(df)

        # 1. 列名 strip 后匹配
        df.columns = df.columns.str.strip()

        # 2. 检查必要列名是否存在
        missing_columns = [
            col for col in self.REQUIRED_COLUMNS if col not in df.columns
        ]
        if missing_columns:
            missing_str = "、".join(missing_columns)
            raise ValueError(
                f"缺少必要字段：{missing_str}。请使用标准模板重新上传"
            )

        # 3. 数据类型转换
        # 日期列：支持 YYYY-MM-DD 和 YYYY/MM/DD
        df["日期"] = pd.to_datetime(df["日期"], errors="coerce")

        # 时段列：转为字符串
        df["时段"] = df["时段"].astype(str)

        # 电量列：转为数字
        df["电量"] = pd.to_numeric(df["电量"], errors="coerce")

        # 电价列：转为数字
        df["电价"] = pd.to_numeric(df["电价"], errors="coerce")

        # 4. 标记异常行
        # 日期为 NaT
        date_invalid = df["日期"].isna()
        # 时段为空/nan（astype(str) 后 nan 变为 "nan"，空值变为 "nan" 或空字符串）
        period_invalid = df["时段"].isin(["nan", "None", ""]) | df["时段"].str.strip().eq("")
        # 电量为 NaN
        quantity_invalid = df["电量"].isna()
        # 电价为 NaN
        price_invalid = df["电价"].isna()

        # 任一字段异常则标记该行为异常
        is_abnormal = date_invalid | period_invalid | quantity_invalid | price_invalid

        # 5. 分离有效行和异常行
        valid_df = df[~is_abnormal].reset_index(drop=True)
        abnormal_count = int(is_abnormal.sum())

        # 6. 全部行异常时抛出错误
        if len(valid_df) == 0:
            raise ValueError("所有数据行均校验失败，无有效数据可处理")

        return ValidationResult(
            valid_df=valid_df,
            abnormal_count=abnormal_count,
            total_rows=total_rows,
        )


class AggregationEngine:
    """汇总计算引擎

    负责按时段和日期进行分组汇总计算，包括加权均价计算。
    """

    def period_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """按日期+时段分组汇总。

        对有效数据按"日期 + 时段"分组，计算每组的总电量和加权均价。
        加权均价 = SUM(电量 × 电价) / SUM(电量)，总电量为 0 时加权均价为 None。

        Args:
            df: 经过字段校验后的有效数据 DataFrame，包含日期、时段、电量、电价列

        Returns:
            pd.DataFrame: 包含日期、时段、总电量、加权均价四列，按日期升序、时段升序排列
        """
        if df.empty:
            return pd.DataFrame(columns=["日期", "时段", "总电量", "加权均价"])

        # 计算电量×电价用于加权均价
        df = df.copy()
        df["电量电价积"] = df["电量"] * df["电价"]

        # 按日期+时段分组
        grouped = df.groupby(["日期", "时段"], sort=False).agg(
            总电量=("电量", "sum"),
            电量电价积_sum=("电量电价积", "sum"),
        ).reset_index()

        # 计算加权均价，总电量为 0 时设为 None
        grouped["加权均价"] = grouped.apply(
            lambda row: round(row["电量电价积_sum"] / row["总电量"], 2)
            if row["总电量"] != 0
            else None,
            axis=1,
        )

        # 总电量保留 2 位小数
        grouped["总电量"] = grouped["总电量"].apply(lambda x: round(x, 2))

        # 按日期升序、时段升序排列
        grouped = grouped.sort_values(["日期", "时段"], ascending=[True, True]).reset_index(drop=True)

        # 只保留需要的列
        result = grouped[["日期", "时段", "总电量", "加权均价"]]

        return result

    def daily_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """按日期分组汇总。

        对有效数据按"日期"分组，计算每日的总电量和加权均价。
        日加权均价 = SUM(电量 × 电价) / SUM(电量)，日总电量为 0 时日加权均价为 None。

        Args:
            df: 经过字段校验后的有效数据 DataFrame，包含日期、时段、电量、电价列

        Returns:
            pd.DataFrame: 包含日期、日总电量、日加权均价三列，按日期升序排列
        """
        if df.empty:
            return pd.DataFrame(columns=["日期", "日总电量", "日加权均价"])

        # 计算电量×电价用于加权均价
        df = df.copy()
        df["电量电价积"] = df["电量"] * df["电价"]

        # 按日期分组
        grouped = df.groupby("日期", sort=False).agg(
            日总电量=("电量", "sum"),
            电量电价积_sum=("电量电价积", "sum"),
        ).reset_index()

        # 计算日加权均价，日总电量为 0 时设为 None
        grouped["日加权均价"] = grouped.apply(
            lambda row: round(row["电量电价积_sum"] / row["日总电量"], 2)
            if row["日总电量"] != 0
            else None,
            axis=1,
        )

        # 日总电量保留 2 位小数
        grouped["日总电量"] = grouped["日总电量"].apply(lambda x: round(x, 2))

        # 按日期升序排列
        grouped = grouped.sort_values("日期", ascending=True).reset_index(drop=True)

        # 只保留需要的列
        result = grouped[["日期", "日总电量", "日加权均价"]]

        return result

    def overall_summary(self, df: pd.DataFrame, abnormal_count: int) -> OverallSummary:
        """计算整体统计。

        计算全部有效数据的总电量和整体加权均价。
        总电量为 0 时整体加权均价设为 0。

        Args:
            df: 经过字段校验后的有效数据 DataFrame，包含日期、时段、电量、电价列
            abnormal_count: 字段校验阶段标记的异常数据条数

        Returns:
            OverallSummary: 包含总电量、整体加权均价、异常数据条数
        """
        if df.empty:
            return OverallSummary(
                total_quantity=0.0,
                weighted_avg_price=0.0,
                abnormal_count=abnormal_count,
            )

        total_quantity = round(df["电量"].sum(), 2)

        if total_quantity == 0:
            weighted_avg_price = 0.0
        else:
            weighted_avg_price = round(
                (df["电量"] * df["电价"]).sum() / total_quantity, 2
            )

        return OverallSummary(
            total_quantity=total_quantity,
            weighted_avg_price=weighted_avg_price,
            abnormal_count=abnormal_count,
        )


class ReportGenerator:
    """结果 Excel 生成

    负责生成包含多个 Sheet 的结果 Excel 文件，包括原始数据、
    时段汇总、每日汇总和处理说明。
    """

    def generate(
        self,
        original_df: pd.DataFrame,
        period_df: pd.DataFrame,
        daily_df: pd.DataFrame,
        overall: OverallSummary,
        original_filename: str,
        output_dir: str,
    ) -> str:
        """生成多 Sheet 结果 Excel，返回文件路径。

        Args:
            original_df: 原始数据 DataFrame
            period_df: 时段汇总 DataFrame（列：日期、时段、总电量、加权均价）
            daily_df: 每日汇总 DataFrame（列：日期、日总电量、日加权均价）
            overall: OverallSummary 对象
            original_filename: 原始文件名（如 "成交记录.xlsx"）
            output_dir: 输出目录路径

        Returns:
            str: 生成的文件完整路径

        Raises:
            ValueError: 文件生成过程中发生异常时抛出
        """
        try:
            # 构造输出文件名：去除 .xlsx 后缀 + "_处理结果.xlsx"
            base_name = original_filename
            if base_name.lower().endswith(".xlsx"):
                base_name = base_name[: -len(".xlsx")]
            output_filename = f"{base_name}_处理结果.xlsx"
            output_path = os.path.join(output_dir, output_filename)

            # 确保输出目录存在
            os.makedirs(output_dir, exist_ok=True)

            # 构造处理说明 DataFrame
            info_data = {
                "项目": [
                    "原始文件名",
                    "处理时间",
                    "总电量",
                    "整体加权均价",
                    "异常数据条数",
                    "计算说明",
                ],
                "内容": [
                    original_filename,
                    datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    f"{overall.total_quantity} MWh",
                    f"{overall.weighted_avg_price} 元/MWh",
                    overall.abnormal_count,
                    "加权均价 = SUM(电量 × 电价) / SUM(电量)",
                ],
            }
            info_df = pd.DataFrame(info_data)

            # 使用 pandas ExcelWriter + openpyxl engine 写入多 Sheet
            with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
                original_df.to_excel(writer, sheet_name="原始数据", index=False)
                period_df.to_excel(writer, sheet_name="时段汇总", index=False)
                daily_df.to_excel(writer, sheet_name="每日汇总", index=False)
                info_df.to_excel(writer, sheet_name="处理说明", index=False)

            return output_path

        except Exception:
            raise ValueError("文件处理失败，请检查数据格式")


class ExcelProcessor:
    """Excel 处理主类

    协调 FileValidator → FieldValidator → AggregationEngine → ReportGenerator
    完成完整的 Excel 文件处理流程。
    """

    def __init__(self):
        self.file_validator = FileValidator()
        self.field_validator = FieldValidator()
        self.aggregation_engine = AggregationEngine()
        self.report_generator = ReportGenerator()

    def process(self, file_path: str, original_filename: str, output_dir: str) -> ProcessResult:
        """执行完整处理流程，返回处理结果。

        Args:
            file_path: 上传文件的临时路径
            original_filename: 用户上传的原始文件名
            output_dir: 结果文件输出目录

        Returns:
            ProcessResult: 包含处理状态、下载链接和汇总信息
        """
        # 1. 文件校验
        df = self.file_validator.validate(file_path)
        # 2. 字段校验
        validation_result = self.field_validator.validate(df)
        # 3. 时段汇总
        period_df = self.aggregation_engine.period_summary(validation_result.valid_df)
        # 4. 每日汇总
        daily_df = self.aggregation_engine.daily_summary(validation_result.valid_df)
        # 5. 整体统计
        overall = self.aggregation_engine.overall_summary(
            validation_result.valid_df, validation_result.abnormal_count
        )
        # 6. 生成报表
        output_path = self.report_generator.generate(
            df, period_df, daily_df, overall, original_filename, output_dir
        )
        # 7. 构造结果文件名
        result_filename = os.path.basename(output_path)
        return ProcessResult(
            success=True,
            message="处理成功",
            download_url=f"/api/download/{result_filename}",
            summary=overall,
            output_path=output_path,
        )
