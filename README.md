# 电力交易 Excel 自动化助手

面向电力交易员的 Excel 自动处理工具。上传成交记录 Excel 后，系统自动完成时段汇总、每日汇总、加权均价计算，并导出标准 Excel 报表。

## 功能

- 上传 Excel 文件（标准模板：日期 | 时段 | 电量 | 电价）
- 按日期 + 时段分组汇总，计算加权均价
- 按日期汇总，计算日加权均价
- 生成包含 4 个 Sheet 的结果 Excel（原始数据、时段汇总、每日汇总、处理说明）
- 一键下载处理结果

## 技术栈

- 后端：Python FastAPI + pandas + openpyxl
- 前端：React 18 + Vite + axios

## 本地运行

### 后端

```bash
cd power-excel-assistant/backend
pip install -r requirements.txt
uvicorn main:app --reload
```

后端地址：http://127.0.0.1:8000

API 文档：http://127.0.0.1:8000/docs

### 前端

```bash
cd power-excel-assistant/frontend
npm install
npm run dev
```

前端地址：http://127.0.0.1:5173

## 使用方式

1. 打开 http://127.0.0.1:5173
2. 点击上传区域选择 .xlsx 文件
3. 点击"开始处理"
4. 查看处理结果摘要
5. 点击"下载结果 Excel"

## 输入模板要求

Excel 文件 Sheet1 必须包含以下列名：

| 列名 | 说明 |
|------|------|
| 日期 | 交易日期（YYYY-MM-DD 或 YYYY/MM/DD） |
| 时段 | 时段标识（如 00:00-01:00） |
| 电量 | 成交电量 (MWh) |
| 电价 | 成交电价 (元/MWh) |

## 计算规则

- 加权均价 = SUM(电量 × 电价) / SUM(电量)
- 总电量为 0 时，加权均价显示为空或 0

## 项目结构

```
power-excel-assistant/
├── backend/
│   ├── main.py                    # FastAPI 入口
│   ├── requirements.txt           # Python 依赖
│   ├── services/
│   │   ├── __init__.py
│   │   ├── models.py              # 数据模型
│   │   └── excel_processor.py     # 核心处理逻辑
│   ├── tests/                     # 单元测试
│   ├── uploads/                   # 临时上传目录
│   └── outputs/                   # 结果输出目录
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       └── styles.css
└── README.md
```
