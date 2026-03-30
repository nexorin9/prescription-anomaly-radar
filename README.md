# 科室代开药品异常检测器

## 项目介绍

本项目用于检测 HIS 医嘱数据中的异常开药模式，识别医生跨患者开药的可疑行为（如帮他人开药、药品流向异常），生成科室/医生维度的可疑行为报告，供医务科和医保办核查。

## 背景与痛点

在医院实际业务中，存在以下风险：
- 医生帮非本科室患者开药（代人开药）
- 药品异常集中在特定医生
- 发药时间与开方时间异常

这些异常行为不仅违反医院管理规定，还可能涉及医保欺诈，需要有效工具进行监控和预警。

## 技术架构图

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          科室代开药品异常检测器                              │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                │
│  │   CLI 工具   │    │  FastAPI   │    │  Streamlit  │                │
│  │  (click)    │    │   服务      │    │   Web 界面   │                │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘                │
│         │                  │                  │                        │
│         └──────────────────┼──────────────────┘                        │
│                            │                                           │
│                            ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                      分析引擎 (Analysis Engine)                  │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │ 患者归属分析   │  │ 跨科开药检测  │  │ 关联规则挖掘  │         │    │
│  │  │PatientAffili │  │AnomalyDetect │  │AssociationMi │         │    │
│  │  │   ation      │  │    or        │  │    ner       │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │ 发药时间分析   │  │ 综合风险评分  │  │ 报告生成器   │         │    │
│  │  │DrugTiming    │  │ RiskScorer   │  │Report        │         │    │
│  │  │ Analyzer     │  │              │  │ Generator    │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                            │                                           │
│                            ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                      数据层 (Data Layer)                          │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │ CSV 文件加载   │  │ 数据验证清洗  │  │ 配置管理     │         │    │
│  │  │ DataLoader   │  │DataValidator │  │   Config     │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 数据流程

```
HIS 医嘱 CSV  ──► 数据加载 ──► 数据验证 ──► 患者归属分析
                                          │
                                          ▼
                                    跨科开药检测 ◄──► 关联规则挖掘
                                          │
                                          ▼
                                    发药时间分析
                                          │
                                          ▼
                                    综合风险评分
                                          │
                                          ▼
                              ┌───────────┼───────────┐
                              ▼           ▼           ▼
                           CLI 报告    API 响应    Streamlit
```

## 核心功能

- **跨科室开药检测**：识别医生为非归属科室患者开药的行为
- **关联规则挖掘**：使用 Apriori 算法发现异常开药模式
- **发药时间异常检测**：检测"开药后长时间未发药"或"发药时间早于开方时间"等异常
- **综合风险评分**：为每位医生计算可疑度评分（0-100分）
- **多种输出形式**：支持 CLI、API、Streamlit Web 界面、HTML 报告

## 技术栈

- **Python 3.11+**
- **pandas**：数据处理
- **mlxtend**：关联规则挖掘（Apriori 算法）
- **FastAPI**：API 服务
- **Streamlit**：Web 可视化界面
- **plotly / pyecharts**：图表可视化
- **click**：命令行工具

## 快速开始

### 环境要求

- Python 3.11 或更高版本
- Windows / Linux / macOS

### 安装依赖

```bash
pip install -r requirements.txt
```

### 生成模拟数据

```bash
# 在项目目录下运行
cd prescription-anomaly-radar

# 生成指定数量的模拟医嘱数据
python -m src simulate --generate 1000

# 指定输出路径
python -m src simulate --generate 500 --output data/my_orders.csv
```

## CLI 使用详解

### 命令列表

| 命令 | 说明 |
|------|------|
| `analyze` | 运行完整分析流程 |
| `risk-list` | 查看风险评分排名 |
| `doctor-report` | 生成医生详细报告 |
| `timing-check` | 检查发药时间异常 |
| `simulate` | 生成模拟数据 |

### analyze - 运行完整分析

```bash
# 基本用法：分析 CSV 文件并输出报告
python -m src analyze data/his_orders.csv

# 指定输出目录和格式
python -m src analyze data/his_orders.csv --output reports/ --format html

# 生成 JSON 格式报告
python -m src analyze data/his_orders.csv --output reports/ --format json

# 详细输出模式
python -m src analyze data/his_orders.csv --verbose
```

### risk-list - 风险评分排名

```bash
# 查看 TOP 10 高风险医生
python -m src risk-list data/his_orders.csv --top 10

# 指定输出格式
python -m src risk-list data/his_orders.csv --top 5 --format json

# 显示表格格式（默认）
python -m src risk-list data/his_orders.csv --top 20 --format table
```

### doctor-report - 医生详细报告

```bash
# 生成指定医生的详细风险报告
python -m src doctor-report data/his_orders.csv DR0101

# JSON 格式输出
python -m src doctor-report data/his_orders.csv DR0101 --format json

# 详细输出
python -m src doctor-report data/his_orders.csv DR0101 --verbose
```

### timing-check - 发药时间异常检查

```bash
# 检查所有发药时间异常
python -m src timing-check data/his_orders.csv

# 指定输出格式
python -m src timing-check data/his_orders.csv --format table

# JSON 格式
python -m src timing-check data/his_orders.csv --format json
```

### simulate - 生成模拟数据

```bash
# 生成 1000 条模拟数据（默认）
python -m src simulate --generate 1000

# 指定输出文件
python -m src simulate --generate 500 --output data/test_orders.csv

# 查看生成的数据统计
python -m src simulate --generate 100 --verbose
```

## API 调用详解

### 启动 API 服务

```bash
# 默认端口 8000
python -m src

# 指定端口和主机
python -m src --port 8080 --host 0.0.0.0
```

API 文档地址：`http://localhost:8000/docs`

### 上传医嘱数据

```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@data/his_orders.csv"
```

### 运行完整分析

```bash
curl -X POST "http://localhost:8000/analyze"
```

### 获取风险评分排名

```bash
# 获取 TOP 10
curl -X GET "http://localhost:8000/risk-ranking?top_n=10"

# 获取完整排名
curl -X GET "http://localhost:8000/risk-ranking"
```

### 获取指定报告

```bash
# 医生维度报告
curl -X GET "http://localhost:8000/report/doctor"

# 科室维度报告
curl -X GET "http://localhost:8000/report/department"

# 药品维度报告
curl -X GET "http://localhost:8000/report/drug"

# 发药时间异常报告
curl -X GET "http://localhost:8000/report/timing"

# 跨科开药报告
curl -X GET "http://localhost:8000/report/cross_dept"

# 关联规则报告
curl -X GET "http://localhost:8000/report/association"
```

### 导出报告

```bash
# 导出 JSON 格式
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{"format": "json"}' \
  -o report.json

# 导出 CSV 格式
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{"format": "csv"}' \
  -o report.csv
```

### 下载报告文件

```bash
curl -X GET "http://localhost:8000/download/report.html" -o report.html
```

### 获取数据统计

```bash
curl -X GET "http://localhost:8000/stats"
```

### 清除数据

```bash
curl -X DELETE "http://localhost:8000/data"
```

### 健康检查

```bash
# 简单检查
curl -X GET "http://localhost:8000/"

# 详细状态
curl -X GET "http://localhost:8000/health"
```

## Streamlit Web 界面

### 启动 Streamlit

```bash
# 在项目目录下运行
streamlit run src/app.py

# 指定端口
streamlit run src/app.py --server.port 8501

# 开启详细日志
streamlit run src/app.py --logger_level debug
```

访问地址：`http://localhost:8501`

### 功能说明

1. **文件上传**：上传 HIS 医嘱 CSV 文件
2. **风险评分排名**：查看 TOP N 高风险医生的风险评分
3. **风险分布**：查看风险评分的整体分布情况
4. **跨科开药分析**：分析跨科室开药的情况
5. **发药时间异常**：检测发药时间异常记录
6. **关联规则**：查看挖掘出的关联规则
7. **科室风险**：查看各科室的风险汇总
8. **医生详情**：查看单个医生的详细风险分析

### 侧边栏配置

- **风险阈值**：调整高风险的评分阈值
- **跨科阈值**：调整跨科开药的异常判定阈值
- **评分权重**：调整各指标的权重比例
- **显示数量**：调整显示的记录数量

## 模拟数据生成说明

### 数据规模

```bash
# 小规模测试数据（100 条）
python -m src simulate --generate 100

# 中等规模（1000 条）
python -m src simulate --generate 1000

# 大规模压力测试（10000 条）
python -m src simulate --generate 10000
```

### 模拟数据字段

| 字段 | 说明 | 示例 |
|------|------|------|
| 医生工号 | 医生唯一标识 | DR0101 |
| 科室代码 | 科室唯一标识 | DEPT01 |
| 患者ID | 患者唯一标识 | P001 |
| 住院/门诊号 | 就诊类型标识 | A001（住院）/ O001（门诊） |
| 药品编码 | 药品唯一标识 | D001 |
| 药品名 | 药品名称 | 阿司匹林 |
| 剂量 | 单次剂量 | 100mg |
| 用法 | 给药途径 | 口服/静脉注射 |
| 开方时间 | 医生开方时间 | 2024-01-15 09:30:00 |
| 发药时间 | 药房发药时间 | 2024-01-15 10:15:00 |

### 注入的异常模式

1. **跨科开药异常**：某医生为大量非本科室患者开药
2. **药品集中异常**：某医生异常大量开具某种药品
3. **时间异常**：发药时间早于开方时间，或延迟超过 48 小时

## 示例数据集

项目在 `data/` 目录中提供了可直接使用的示例数据集，方便快速上手和测试。

### 数据文件说明

| 文件 | 说明 | 记录数 | 包含异常 |
|------|------|--------|----------|
| `sample_orders.csv` | 正常医嘱样本 | 1000 条 | 否 |
| `anomalous_sample.csv` | 异常医嘱样本 | 100 条 | 是 |
| `his_orders.csv` | 完整模拟数据 | ~2100 条 | 是 |
| `patient_affiliation.csv` | 患者归属表 | - | - |

### sample_orders.csv（正常数据）

包含 1000 条正常医嘱记录，涵盖：
- 10 个科室、50 名医生、约 285 名患者
- 25 种常用药品
- 开药时间分布在 2024年1月-3月
- 发药延迟正常（30-120分钟）

### anomalous_sample.csv（异常数据）

包含 100 条异常医嘱记录，分为三种异常类型：

| 异常类型 | 描述 | 记录数 |
|----------|------|--------|
| 跨科开药 | D01心内科医生帮D05内分泌科患者开二甲双胍 | 40 条 |
| 药品集中 | D02神经内科医生大量开阿司匹林 | 30 条 |
| 提前发药 | 发药时间早于开方时间 | 10 条 |
| 超长延迟 | 发药延迟超过48小时 | 20 条 |

### 使用示例数据集

```bash
# 分析正常样本
python -m src analyze data/sample_orders.csv --output reports/

# 分析异常样本
python -m src analyze data/anomalous_sample.csv --output reports/

# 查看风险排名
python -m src risk-list data/his_orders.csv --top 10
```

### Jupyter Notebook 分析示例

项目提供了完整的 Jupyter Notebook 分析示例，位于 `examples/analysis_example.ipynb`。

```bash
# 安装 jupyter（如果尚未安装）
pip install jupyter

# 启动 notebook
jupyter notebook examples/analysis_example.ipynb
```

Notebook 中包含：
1. 数据加载与探索
2. 基础统计分析
3. 患者科室归属分析
4. 跨科开药异常检测
5. 关联规则挖掘
6. 发药时间异常检测
7. 综合风险评分
8. 风险可视化

## 配置说明

### 默认配置（config.yaml）

```yaml
# 分析参数
analysis:
  # 跨科开药异常阈值（比例）
  cross_dept_threshold: 0.3

  # 发药延迟阈值（小时）
  timing_threshold_hours: 48
  timing_warning_hours: 72
  timing_serious_hours: 120

  # 关联规则最小支持度
  min_support: 0.01
  min_confidence: 0.5

# 风险评分权重
risk_weights:
  cross_dept: 0.4      # 跨科开药权重
  timing: 0.3           # 发药时间权重
  association: 0.3      # 关联规则权重

# 风险等级划分
risk_levels:
  extremely_high: 80    # 极高风险
  high: 60              # 高风险
  medium: 40            # 中等风险
  low: 20               # 低风险

# API 配置
api:
  host: "0.0.0.0"
  port: 8000
  max_upload_size: 104857600  # 100MB

# Streamlit 配置
streamlit:
  port: 8501
  title: "科室代开药品异常检测器"

# 日志配置
logging:
  level: "INFO"
  file: "logs/app.log"
```

### 从环境变量覆盖

```bash
# 设置 API 端口
export API_PORT=8080

# 设置日志级别
export LOG_LEVEL=DEBUG

# 设置跨科阈值
export CROSS_DEPT_THRESHOLD=0.4
```

### 在代码中配置

```python
from src.config import Config

# 修改默认配置
config = Config()
config.cross_dept_threshold = 0.35
config.timing_threshold_hours = 72
config.risk_weights = {
    'cross_dept': 0.5,
    'timing': 0.25,
    'association': 0.25
}
```

## 输出报告解读

### 风险评分计算

综合风险评分 = 跨科开药指数×40% + 发药时间异常×30% + 关联规则异常×30%

**各维度计算方式**：

1. **跨科开药指数**：跨科开药量 / 总开药量
   - 范围：0.0 ~ 1.0
   - 超过 0.3 视为异常

2. **发药时间异常**：根据异常类型评分
   - 提前发药：20分/条
   - 延迟 48-72小时：15分/条
   - 延迟 72-120小时：25分/条
   - 延迟超过 120小时：40分/条
   - 标准化到 0-100

3. **关联规则异常**：根据规则置信度
   - 置信度 × 100

### 风险等级划分

| 等级 | 分数范围 | 说明 | 建议 |
|------|----------|------|------|
| 极高风险 | 80-100 | 严重异常，需立即核查 | 提交医务科/医保办处理 |
| 高风险 | 60-79 | 明显异常，重点关注 | 安排约谈核实 |
| 中等风险 | 40-59 | 存在可疑迹象 | 加强后续监控 |
| 低风险 | 20-39 | 轻度异常 | 常规关注 |
| 正常 | 0-19 | 无明显异常 | 正常流程 |

### 报告各部分说明

**摘要卡片**：
- 总医嘱数、医生数、患者数、科室数
- 检出的跨科开药记录数、占比
- 风险评分分布

**风险排名图**：
- TOP 20 高风险医生的评分条形图
- 颜色区分风险等级

**跨科开药分析**：
- 科室维度的跨科开药比例
- 高风险医生的跨科明细

**发药时间异常**：
- 延迟分布统计
- 异常记录清单

**关联规则**：
- 挖掘出的异常关联规则
- 规则网络图

### 报告使用建议

1. **日常监控**：每周运行一次，关注新增的高风险医生
2. **专项检查**：针对特定科室或医生生成详细报告
3. **数据核实**：对异常记录进行人工核实
4. **结果存档**：保留分析报告供后续追溯

## 项目结构

```
prescription-anomaly-radar/
├── data/                        # 数据目录
│   ├── his_orders.csv          # HIS 医嘱数据
│   ├── patient_affiliation.csv  # 患者归属表
│   ├── sample_orders.csv        # 正常示例数据 (1000条)
│   └── anomalous_sample.csv     # 异常示例数据 (100条)
├── examples/                    # 示例 notebooks
│   └── analysis_example.ipynb   # 完整分析流程示例
├── src/
│   ├── __init__.py
│   ├── __main__.py             # 主入口
│   ├── data_loader.py          # 数据加载模块
│   ├── patient_affiliation.py  # 患者科室归属模块
│   ├── anomaly_detector.py     # 异常检测模块
│   ├── association_miner.py    # 关联规则挖掘模块
│   ├── drug_timing_analyzer.py # 发药时间分析模块
│   ├── risk_scorer.py          # 综合风险评分模块
│   ├── report_generator.py     # HTML 报告生成模块
│   ├── api.py                  # FastAPI 服务
│   ├── cli.py                  # CLI 命令行工具
│   ├── app.py                  # Streamlit Web 应用
│   └── config.py               # 配置管理
├── templates/
│   └── report.html              # HTML 报告模板
├── tests/                       # 单元测试
│   ├── conftest.py
│   ├── test_data_loader.py
│   ├── test_patient_affiliation.py
│   ├── test_anomaly_detector.py
│   ├── test_association_miner.py
│   ├── test_drug_timing_analyzer.py
│   ├── test_risk_scorer.py
│   └── test_report_generator.py
├── .env.example                # 环境变量示例
├── .gitignore                   # Git 忽略配置
├── .dockerignore                # Docker 忽略配置
├── Dockerfile                   # Docker 构建文件
├── docker-compose.yml           # Docker Compose 配置
├── entrypoint.sh                # 容器启动脚本
├── requirements.txt
├── README.md
└── buymeacoffee.png           # 打赏图片
```

## 使用场景

- **医务科日常监控**：定期扫描全院医嘱数据，发现异常行为
- **医保办审核核查**：在医保结算前进行风险筛查
- **等级评审准备**：生成质控指标数据
- **飞行检查自查**：提前发现并整改问题
- **科研数据预处理**：提取可疑案例供进一步研究

## 运行测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行指定模块测试
pytest tests/test_anomaly_detector.py -v

# 生成测试覆盖率报告
pytest tests/ --cov=src --cov-report=html
```

## Docker 部署

### 环境要求

- Docker 20.10+
- Docker Compose 2.0+

### 快速启动

```bash
# 克隆项目后，进入项目目录
cd prescription-anomaly-radar

# 启动所有服务（FastAPI + Streamlit）
docker-compose up -d

# 仅启动 API 服务
docker-compose up -d api

# 仅启动 Streamlit 服务
docker-compose up -d streamlit
```

### 访问地址

- **FastAPI 服务**: http://localhost:8000
- **API 文档**: http://localhost:8000/docs
- **Streamlit Web 界面**: http://localhost:8501

### Docker 命令详解

```bash
# 构建镜像
docker-compose build

# 启动服务（后台运行）
docker-compose up -d

# 启动服务并查看日志
docker-compose up

# 查看运行状态
docker-compose ps

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down

# 重新构建并启动
docker-compose up -d --build

# 删除所有数据卷（清理数据）
docker-compose down -v
```

### 自定义配置

通过环境变量自定义配置：

```bash
# 自定义 API 端口
API_PORT=8080 docker-compose up -d

# 自定义 Streamlit 端口
STREAMLIT_PORT=8502 docker-compose up -d

# 设置日志级别
LOG_LEVEL=DEBUG docker-compose up -d
```

### 数据持久化

数据存储在 Docker 卷中，挂载到宿主机的 `./data` 目录：

```
./data/           # 医嘱数据文件
./logs/           # 日志文件
```

### 进入容器调试

```bash
# 进入 API 容器
docker exec -it prescription-api /bin/bash

# 进入 Streamlit 容器
docker exec -it prescription-streamlit /bin/bash
```

### 健康检查

服务启动后会自动进行健康检查：

- API 健康检查: `curl http://localhost:8000/health`
- Docker 健康状态: `docker ps` 查看 `STATUS` 列

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |