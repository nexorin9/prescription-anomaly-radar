"""
FastAPI 服务模块
提供 HIS 医嘱异常检测的 REST API 接口
"""

import os
import uuid
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import pandas as pd

from .data_loader import DataLoader
from .patient_affiliation import PatientAffiliation
from .anomaly_detector import AnomalyDetector
from .association_miner import AssociationMiner
from .drug_timing_analyzer import DrugTimingAnalyzer
from .risk_scorer import RiskScorer

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 全局状态存储
class AppState:
    """应用全局状态"""
    orders: Optional[pd.DataFrame] = None
    affiliation_map: Optional[Dict[str, Dict]] = None
    cross_dept_index: Optional[Dict[str, float]] = None
    timing_anomalies: Optional[Dict[str, Dict]] = None
    association_anomalies: Optional[Dict[str, float]] = None
    risk_scores: Optional[pd.DataFrame] = None
    data_loaded: bool = False
    csv_path: Optional[str] = None

    # 分析结果缓存
    analysis_results: Dict[str, Any] = {}

state = AppState()

# 上传文件配置
UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("启动处方异常检测 API 服务")
    yield
    logger.info("关闭处方异常检测 API 服务")


# 创建 FastAPI 应用
app = FastAPI(
    title="处方异常检测 API",
    description="科室代开药品异常检测器 - HIS 医嘱数据异常检测服务",
    version="1.0.0",
    lifespan=lifespan
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== Pydantic 模型 ====================

class UploadResponse(BaseModel):
    message: str
    file_id: str
    filename: str
    file_size: int
    records_count: int


class AnalysisRequest(BaseModel):
    min_support: float = 0.01
    min_confidence: float = 0.1
    cross_dept_threshold: float = 0.3


class RiskRankingResponse(BaseModel):
    total_doctors: int
    top_doctors: List[Dict[str, Any]]
    department_summary: List[Dict[str, Any]]
    risk_distribution: Dict[str, Any]


class ReportResponse(BaseModel):
    report_type: str
    data: Dict[str, Any]


# ==================== 工具函数 ====================

def run_full_analysis(
    orders: pd.DataFrame,
    min_support: float = 0.01,
    min_confidence: float = 0.1,
    cross_dept_threshold: float = 0.3
) -> Dict[str, Any]:
    """
    运行完整分析流程

    Args:
        orders: 医嘱 DataFrame
        min_support: 关联规则最小支持度
        min_confidence: 关联规则最小置信度
        cross_dept_threshold: 跨科开药指数阈值

    Returns:
        Dict: 完整分析结果
    """
    logger.info("开始运行完整分析流程")

    # 1. 患者科室归属分析
    logger.info("步骤 1/5: 构建患者科室归属映射")
    patient_affil = PatientAffiliation()
    patient_affil.fit(orders)
    affiliation_map = patient_affil.build_affiliation_map()

    # 2. 跨科室开药异常检测
    logger.info("步骤 2/5: 检测跨科室开药异常")
    anomaly_detector = AnomalyDetector()
    anomaly_detector.set_orders(orders)
    anomaly_detector.set_affiliation_map(affiliation_map)
    cross_dept_records = anomaly_detector.detect_cross_dept_prescriptions()
    cross_dept_index = anomaly_detector.calculate_cross_dept_index()
    cross_dept_report = anomaly_detector.get_doctor_cross_dept_report()

    # 3. 关联规则挖掘
    logger.info("步骤 3/5: 挖掘关联规则")
    assoc_miner = AssociationMiner()
    assoc_miner.set_orders(orders)
    assoc_miner.set_affiliation_map(affiliation_map)
    top_rules = assoc_miner.get_top_anomalous_rules(
        n=20,
        min_support=min_support,
        min_confidence=min_confidence
    )

    # 4. 发药时间异常检测
    logger.info("步骤 4/5: 检测发药时间异常")
    timing_analyzer = DrugTimingAnalyzer()
    timing_analyzer.set_orders(orders)
    timing_report = timing_analyzer.get_timing_report()
    timing_anomalies = timing_report.get('timing_anomalies_by_doctor', {})

    # 5. 综合风险评分
    logger.info("步骤 5/5: 计算综合风险评分")
    risk_scorer = RiskScorer()
    risk_scorer.set_orders(orders)
    risk_scorer.set_cross_dept_index(cross_dept_index)
    risk_scorer.set_timing_anomalies(timing_anomalies)
    # 关联规则异常评分：使用跨科开药指数作为代理指标
    association_scores = cross_dept_index.copy()
    risk_scorer.set_association_anomalies(association_scores)
    risk_scores = risk_scorer.calculate_all_risk_scores()
    dept_summary = risk_scorer.get_department_risk_summary()
    risk_distribution = risk_scorer.get_risk_distribution()

    # 构建返回结果
    result = {
        'summary': {
            'total_orders': len(orders),
            'total_doctors': orders['doctor_id'].nunique(),
            'total_patients': orders['patient_id'].nunique(),
            'total_departments': orders['department_code'].nunique(),
            'cross_dept_records': len(cross_dept_records),
            'association_rules': len(top_rules),
            'high_risk_doctors': len(risk_scores[risk_scores['risk_score'] >= 60]),
        },
        'cross_dept_report': cross_dept_report.to_dict('records'),
        'cross_dept_index': cross_dept_index,
        'association_rules': top_rules.to_dict('records') if len(top_rules) > 0 else [],
        'timing_report': timing_report,
        'risk_scores': risk_scores.to_dict('records'),
        'dept_summary': dept_summary.to_dict('records'),
        'risk_distribution': risk_distribution,
        'high_risk_doctors': risk_scorer.get_top_risk_doctors(n=10).to_dict('records'),
    }

    logger.info("分析流程完成")
    return result


# ==================== API 端点 ====================

@app.get("/", tags=["健康检查"])
async def root():
    """服务健康检查"""
    return {
        "service": "处方异常检测 API",
        "version": "1.0.0",
        "status": "running",
        "data_loaded": state.data_loaded
    }


@app.get("/health", tags=["健康检查"])
async def health_check():
    """详细健康检查"""
    return {
        "status": "healthy",
        "data_loaded": state.data_loaded,
        "csv_path": state.csv_path,
        "orders_count": len(state.orders) if state.orders is not None else 0
    }


@app.post("/upload", response_model=UploadResponse, tags=["数据管理"])
async def upload_file(file: UploadFile = File(...)):
    """
    上传 HIS 医嘱 CSV 文件

    - **file**: CSV 文件（最大 100MB）
    """
    # 检查文件类型
    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="只支持 CSV 文件格式")

    # 检查文件大小
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过限制（最大 {MAX_FILE_SIZE // (1024*1024)}MB）"
        )

    # 生成唯一文件 ID
    file_id = str(uuid.uuid4())[:8]
    filename = f"{file_id}_{file.filename}"
    file_path = UPLOAD_DIR / filename

    # 保存文件
    try:
        content = await file.read()
        with open(file_path, 'wb') as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败: {str(e)}")

    # 验证数据
    try:
        orders = pd.read_csv(file_path)
        required_columns = [
            'doctor_id', 'department_code', 'department_name',
            'patient_id', 'drug_code', 'drug_name', 'order_time', 'dispense_time'
        ]
        missing_cols = [col for col in required_columns if col not in orders.columns]
        if missing_cols:
            os.remove(file_path)
            raise HTTPException(
                status_code=400,
                detail=f"CSV 文件缺少必需列: {', '.join(missing_cols)}"
            )
    except pd.errors.EmptyDataError:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="CSV 文件为空")
    except Exception as e:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail=f"CSV 文件格式错误: {str(e)}")

    # 更新全局状态
    state.orders = orders
    state.csv_path = str(file_path)
    state.data_loaded = True

    # 清除旧的缓存
    state.analysis_results = {}

    logger.info(f"文件上传成功: {filename}, 记录数: {len(orders)}")

    return UploadResponse(
        message="文件上传成功",
        file_id=file_id,
        filename=filename,
        file_size=file_size,
        records_count=len(orders)
    )


@app.post("/analyze", tags=["分析"])
async def analyze(
    background_tasks: BackgroundTasks,
    min_support: float = Query(0.01, ge=0.001, le=1.0, description="关联规则最小支持度"),
    min_confidence: float = Query(0.1, ge=0.01, le=1.0, description="关联规则最小置信度"),
    cross_dept_threshold: float = Query(0.3, ge=0.0, le=1.0, description="跨科开药指数阈值")
):
    """
    运行完整分析流程

    - **min_support**: 关联规则最小支持度
    - **min_confidence**: 关联规则最小置信度
    - **cross_dept_threshold**: 跨科开药指数阈值
    """
    if not state.data_loaded or state.orders is None:
        raise HTTPException(
            status_code=400,
            detail="请先上传数据文件（POST /upload）"
        )

    # 运行分析
    result = run_full_analysis(
        orders=state.orders,
        min_support=min_support,
        min_confidence=min_confidence,
        cross_dept_threshold=cross_dept_threshold
    )

    # 更新全局状态
    state.affiliation_map = result.get('affiliation_map')
    state.cross_dept_index = result.get('cross_dept_index')
    state.timing_anomalies = result.get('timing_anomalies')
    state.association_anomalies = result.get('association_anomalies')
    state.risk_scores = pd.DataFrame(result.get('risk_scores', []))

    # 缓存分析结果
    state.analysis_results = result

    return {
        "message": "分析完成",
        "summary": result['summary'],
        "high_risk_doctors": result['high_risk_doctors'][:10],
        "risk_distribution": result['risk_distribution']
    }


@app.get("/report/{report_type}", tags=["报告"])
async def get_report(report_type: str):
    """
    获取指定类型的报告

    - **report_type**: 报告类型
      - `doctor`: 医生维度报告
      - `department`: 科室维度报告
      - `drug`: 药品维度报告
      - `timing`: 发药时间报告
      - `cross_dept`: 跨科开药报告
      - `association`: 关联规则报告
    """
    if not state.analysis_results:
        raise HTTPException(
            status_code=400,
            detail="请先运行分析（POST /analyze）"
        )

    report_map = {
        'doctor': 'cross_dept_report',
        'department': 'dept_summary',
        'drug': 'drug_stats',
        'timing': 'timing_report',
        'cross_dept': 'cross_dept_report',
        'association': 'association_rules'
    }

    if report_type not in report_map:
        raise HTTPException(
            status_code=400,
            detail=f"无效的报告类型。可选: {', '.join(report_map.keys())}"
        )

    key = report_map[report_type]
    data = state.analysis_results.get(key)

    if data is None:
        raise HTTPException(status_code=404, detail=f"未找到报告: {report_type}")

    return ReportResponse(report_type=report_type, data=data)


@app.get("/risk-ranking", response_model=RiskRankingResponse, tags=["风险评分"])
async def get_risk_ranking(top_n: int = Query(10, ge=1, le=100, description="返回前N名高风险医生")):
    """
    获取风险评分排名

    - **top_n**: 返回前N名高风险医生
    """
    if not state.analysis_results:
        raise HTTPException(
            status_code=400,
            detail="请先运行分析（POST /analyze）"
        )

    risk_scores = state.analysis_results.get('risk_scores', [])
    dept_summary = state.analysis_results.get('dept_summary', [])
    risk_distribution = state.analysis_results.get('risk_distribution', {})

    # 按风险评分排序
    sorted_scores = sorted(risk_scores, key=lambda x: x.get('risk_score', 0), reverse=True)

    return RiskRankingResponse(
        total_doctors=len(risk_scores),
        top_doctors=sorted_scores[:top_n],
        department_summary=dept_summary,
        risk_distribution=risk_distribution
    )


@app.post("/export", tags=["导出"])
async def export_report(
    report_format: str = Query("json", description="导出格式: json, csv"),
    report_type: str = Query("risk_scores", description="报告类型: risk_scores, cross_dept, timing, association")
):
    """
    导出报告文件

    - **report_format**: 导出格式（json, csv）
    - **report_type**: 报告类型
    """
    if not state.analysis_results:
        raise HTTPException(
            status_code=400,
            detail="请先运行分析（POST /analyze）"
        )

    export_dir = Path("data/exports")
    export_dir.mkdir(parents=True, exist_ok=True)

    report_type_map = {
        'risk_scores': ('risk_scores', '风险评分报告'),
        'cross_dept': ('cross_dept_report', '跨科开药报告'),
        'timing': ('timing_report', '发药时间报告'),
        'association': ('association_rules', '关联规则报告')
    }

    if report_type not in report_type_map:
        raise HTTPException(
            status_code=400,
            detail=f"无效的报告类型。可选: {', '.join(report_type_map.keys())}"
        )

    key, report_name = report_type_map[report_type]
    data = state.analysis_results.get(key)

    if data is None:
        raise HTTPException(status_code=404, detail=f"未找到报告数据: {report_type}")

    file_id = str(uuid.uuid4())[:8]

    try:
        if report_format == "csv":
            filename = f"{file_id}_{report_type}_{report_name}.csv"
            file_path = export_dir / filename
            if isinstance(data, list):
                if len(data) > 0:
                    df = pd.DataFrame(data)
                    df.to_csv(file_path, index=False, encoding='utf-8-sig')
                else:
                    raise HTTPException(status_code=404, detail="报告数据为空")
            else:
                raise HTTPException(status_code=400, detail="数据格式不支持 CSV 导出")
        else:
            filename = f"{file_id}_{report_type}_{report_name}.json"
            file_path = export_dir / filename
            import json
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)

        logger.info(f"报告导出成功: {filename}")

        return {
            "message": "导出成功",
            "filename": filename,
            "download_url": f"/download/{filename}",
            "file_size": os.path.getsize(file_path)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@app.get("/download/{filename}", tags=["导出"])
async def download_file(filename: str):
    """
    下载报告文件
    """
    file_path = Path("data/exports") / filename

    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='application/octet-stream'
    )


@app.get("/stats", tags=["统计"])
async def get_basic_stats():
    """获取已上传数据的基本统计信息"""
    if not state.data_loaded or state.orders is None:
        raise HTTPException(
            status_code=400,
            detail="请先上传数据文件（POST /upload）"
        )

    loader = DataLoader()
    loader.load_orders(state.csv_path)

    return {
        "data_summary": loader.get_summary(),
        "department_stats": loader.get_department_stats().to_dict('records'),
        "doctor_stats": loader.get_doctor_stats().to_dict('records'),
        "drug_stats": loader.get_drug_stats().to_dict('records')
    }


@app.delete("/data", tags=["数据管理"])
async def clear_data():
    """清除已上传的数据和分析结果"""
    global state

    state = AppState()

    # 清理上传目录中的文件
    for f in UPLOAD_DIR.glob("*"):
        try:
            f.unlink()
        except Exception:
            pass

    return {"message": "数据已清除"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
