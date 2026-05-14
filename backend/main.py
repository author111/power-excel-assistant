"""电力交易 Excel 自动化助手 - 后端 API

FastAPI 应用入口，提供文件上传处理和结果下载接口。
"""

import asyncio
import os
import time
import uuid

from fastapi import FastAPI, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from services.excel_processor import ExcelProcessor

# 目录配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")

# 确保目录存在
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)

# FastAPI 应用实例
app = FastAPI(title="电力交易 Excel 自动化助手")

# CORS 中间件配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.post("/api/process-excel")
async def process_excel(file: UploadFile) -> JSONResponse:
    """接收上传的 Excel 文件，执行完整处理流程。

    Args:
        file: 上传的文件（multipart/form-data，参数名为 file）

    Returns:
        JSONResponse: 处理结果，包含 success、message、download_url、summary
    """
    # 保存上传文件到 uploads/ 目录
    original_filename = file.filename or "unknown.xlsx"
    # 使用 uuid 避免文件名冲突
    unique_id = uuid.uuid4().hex[:8]
    save_filename = f"{unique_id}_{original_filename}"
    file_path = os.path.join(UPLOADS_DIR, save_filename)

    try:
        # 写入临时文件
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        # 调用 ExcelProcessor 处理
        processor = ExcelProcessor()
        result = processor.process(file_path, original_filename, OUTPUTS_DIR)

        # 成功响应
        return JSONResponse(
            content={
                "success": True,
                "message": result.message,
                "download_url": result.download_url,
                "summary": {
                    "total_quantity": float(result.summary.total_quantity),
                    "weighted_avg_price": float(result.summary.weighted_avg_price),
                    "abnormal_count": int(result.summary.abnormal_count),
                },
            },
            status_code=200,
        )

    except ValueError as e:
        # 业务逻辑错误（文件校验、字段校验等）
        return JSONResponse(
            content={"success": False, "message": str(e)},
            status_code=200,
        )

    except Exception as e:
        # 未知异常
        import traceback
        traceback.print_exc()
        return JSONResponse(
            content={"success": False, "message": "文件处理失败，请检查数据格式"},
            status_code=500,
        )

    finally:
        # 清理上传的临时文件
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass


@app.get("/api/download/{filename}")
async def download_file(filename: str) -> FileResponse:
    """根据文件名返回结果文件流。

    校验路径安全性，防止路径遍历攻击。

    Args:
        filename: 结果文件名

    Returns:
        FileResponse: 文件流响应
    """
    # 路径遍历防护
    if (
        ".." in filename
        or "/" in filename
        or "\\" in filename
        or os.path.isabs(filename)
    ):
        return JSONResponse(
            content={"success": False, "message": "文件名包含非法字符"},
            status_code=400,
        )

    # 构造文件路径
    file_path = os.path.join(OUTPUTS_DIR, filename)

    # 检查文件是否存在
    if not os.path.exists(file_path):
        return JSONResponse(
            content={"success": False, "message": "结果文件下载失败，请重新处理"},
            status_code=404,
        )

    # 返回文件流
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# --- 临时文件自动清理 ---


async def cleanup_old_files():
    """定时清理超过 1 小时的临时文件。

    每 10 分钟检查一次 uploads/ 和 outputs/ 目录，
    删除修改时间超过 3600 秒（1 小时）的文件。
    """
    while True:
        await asyncio.sleep(600)  # 每 10 分钟检查一次
        current_time = time.time()
        for directory in [UPLOADS_DIR, OUTPUTS_DIR]:
            if not os.path.exists(directory):
                continue
            for filename in os.listdir(directory):
                file_path = os.path.join(directory, filename)
                if os.path.isfile(file_path):
                    if current_time - os.path.getmtime(file_path) > 3600:
                        try:
                            os.remove(file_path)
                        except OSError:
                            pass


@app.on_event("startup")
async def startup_event():
    """应用启动时创建后台清理任务。"""
    asyncio.create_task(cleanup_old_files())
