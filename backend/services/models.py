"""数据模型定义

包含 Excel 处理流程中使用的核心数据结构。
"""

from dataclasses import dataclass
from typing import Optional

import pandas as pd


@dataclass
class ValidationResult:
    """字段校验结果"""

    valid_df: pd.DataFrame  # 有效数据行
    abnormal_count: int  # 异常数据条数
    total_rows: int  # 原始总行数


@dataclass
class OverallSummary:
    """整体汇总统计"""

    total_quantity: float  # 总电量 (MWh)，保留2位小数
    weighted_avg_price: float  # 整体加权均价 (元/MWh)，保留2位小数
    abnormal_count: int  # 异常数据条数


@dataclass
class ProcessResult:
    """完整处理结果"""

    success: bool
    message: str
    download_url: Optional[str] = None
    summary: Optional[OverallSummary] = None
    output_path: Optional[str] = None
