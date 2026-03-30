"""
日志和监控模块
实现结构化日志记录、性能计时和分析结果摘要日志
"""

import logging
import time
import functools
from pathlib import Path
from typing import Optional, Dict, Any, Callable, List
from datetime import datetime
from dataclasses import dataclass, field


# 默认日志目录
DEFAULT_LOG_DIR = Path("logs")


@dataclass
class AnalysisSummary:
    """分析结果摘要"""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    total_records: int = 0
    total_doctors: int = 0
    total_departments: int = 0
    high_risk_doctors: int = 0
    cross_dept_records: int = 0
    timing_anomalies: int = 0
    association_rules_found: int = 0
    error_count: int = 0
    warnings: List[str] = field(default_factory=list)

    def add_warning(self, warning: str):
        """添加警告信息"""
        self.warnings.append(warning)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        duration = None
        if self.end_time and self.start_time:
            duration = (self.end_time - self.start_time).total_seconds()

        return {
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": duration,
            "total_records": self.total_records,
            "total_doctors": self.total_doctors,
            "total_departments": self.total_departments,
            "high_risk_doctors": self.high_risk_doctors,
            "cross_dept_records": self.cross_dept_records,
            "timing_anomalies": self.timing_anomalies,
            "association_rules_found": self.association_rules_found,
            "error_count": self.error_count,
            "warnings": self.warnings
        }


class StructuredLogger:
    """结构化日志记录器"""

    def __init__(
        self,
        name: str,
        log_dir: Optional[Path] = None,
        level: int = logging.INFO,
        console_output: bool = True
    ):
        """
        初始化日志记录器

        Args:
            name: 日志记录器名称
            log_dir: 日志文件目录，默认 logs/
            level: 日志级别
            console_output: 是否输出到控制台
        """
        self.name = name
        self.log_dir = log_dir or DEFAULT_LOG_DIR
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        self.logger.handlers.clear()

        # 创建日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # 添加控制台输出
        if console_output:
            console_handler = logging.StreamHandler()
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)

        # 添加文件输出
        self._setup_file_handler(formatter, level)

    def _setup_file_handler(self, formatter: logging.Formatter, level: int):
        """设置文件处理器"""
        # 确保日志目录存在
        self.log_dir.mkdir(parents=True, exist_ok=True)

        # 创建文件处理器
        log_file = self.log_dir / f"{self.name}.log"

        try:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)
        except (IOError, OSError) as e:
            # 如果无法创建文件处理器，只输出到控制台
            self.logger.warning(f"无法创建日志文件 {log_file}: {e}")

    def debug(self, msg: str, **kwargs):
        """调试级别日志"""
        extra = self._build_extra(kwargs)
        self.logger.debug(msg, extra=extra)

    def info(self, msg: str, **kwargs):
        """信息级别日志"""
        extra = self._build_extra(kwargs)
        self.logger.info(msg, extra=extra)

    def warning(self, msg: str, **kwargs):
        """警告级别日志"""
        extra = self._build_extra(kwargs)
        self.logger.warning(msg, extra=extra)

    def error(self, msg: str, **kwargs):
        """错误级别日志"""
        extra = self._build_extra(kwargs)
        self.logger.error(msg, extra=extra)

    def critical(self, msg: str, **kwargs):
        """严重级别日志"""
        extra = self._build_extra(kwargs)
        self.logger.critical(msg, extra=extra)

    def log(self, level: int, msg: str, **kwargs):
        """
        通用的日志记录方法

        Args:
            level: 日志级别 (logging.DEBUG, logging.INFO, etc.)
            msg: 日志消息
        """
        extra = self._build_extra(kwargs)
        self.logger.log(level, msg, extra=extra)

    def _build_extra(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        """构建额外的日志上下文"""
        if not kwargs:
            return {}
        return {"extra_data": kwargs}


def timing_decorator(logger: Optional[StructuredLogger] = None, name: Optional[str] = None):
    """
    性能计时装饰器

    Args:
        logger: 日志记录器实例
        name: 计时任务名称，默认使用函数名

    Usage:
        @timing_decorator(my_logger)
        def my_function():
            pass

        @timing_decorator(name="自定义名称")
        def my_function():
            pass
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            task_name = name or f"{func.__module__}.{func.__name__}"
            start_time = time.time()

            if logger:
                logger.info(f"[计时开始] {task_name}")

            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start_time

                if logger:
                    logger.info(f"[计时结束] {task_name} - 耗时: {elapsed:.3f}秒")

                return result
            except Exception as e:
                elapsed = time.time() - start_time

                if logger:
                    logger.error(f"[计时错误] {task_name} - 耗时: {elapsed:.3f}秒 - 错误: {e}")

                raise

        return wrapper
    return decorator


class PerformanceMonitor:
    """性能监控器"""

    def __init__(self, logger: Optional[StructuredLogger] = None):
        """
        初始化性能监控器

        Args:
            logger: 日志记录器实例
        """
        self.logger = logger
        self._timings: Dict[str, List[float]] = {}

    def record(self, operation: str, duration: float):
        """
        记录操作耗时

        Args:
            operation: 操作名称
            duration: 耗时（秒）
        """
        if operation not in self._timings:
            self._timings[operation] = []
        self._timings[operation].append(duration)

        if self.logger:
            self.logger.debug(f"[性能] {operation}: {duration:.3f}秒")

    def get_stats(self, operation: str) -> Optional[Dict[str, float]]:
        """
        获取操作统计信息

        Args:
            operation: 操作名称

        Returns:
            统计信息字典（count, total, avg, min, max）
        """
        if operation not in self._timings or not self._timings[operation]:
            return None

        timings = self._timings[operation]
        return {
            "count": len(timings),
            "total": sum(timings),
            "avg": sum(timings) / len(timings),
            "min": min(timings),
            "max": max(timings)
        }

    def get_all_stats(self) -> Dict[str, Dict[str, float]]:
        """获取所有操作的统计信息"""
        return {op: self.get_stats(op) for op in self._timings if self.get_stats(op)}

    def print_summary(self):
        """打印性能摘要"""
        if self.logger:
            self.logger.info("[性能摘要]")
            for op, stats in self.get_all_stats().items():
                self.logger.info(
                    f"  {op}: 调用{stats['count']}次, "
                    f"平均{stats['avg']:.3f}秒, "
                    f"总耗时{stats['total']:.3f}秒"
                )


def log_analysis_summary(
    summary: AnalysisSummary,
    logger: Optional[StructuredLogger] = None,
    level: int = logging.INFO
):
    """
    记录分析结果摘要日志

    Args:
        summary: 分析摘要对象
        logger: 日志记录器
        level: 日志级别
    """
    if not logger:
        return

    logger.log(level, "=" * 50)
    logger.log(level, "分析结果摘要")
    logger.log(level, "=" * 50)
    logger.log(level, f"开始时间: {summary.start_time.strftime('%Y-%m-%d %H:%M:%S')}")

    if summary.end_time:
        duration = (summary.end_time - summary.start_time).total_seconds()
        logger.log(level, f"结束时间: {summary.end_time.strftime('%Y-%m-%d %H:%M:%S')}")
        logger.log(level, f"总耗时: {duration:.2f}秒")

    logger.log(level, "-" * 30)
    logger.log(level, "数据规模:")
    logger.log(level, f"  - 医嘱记录数: {summary.total_records}")
    logger.log(level, f"  - 医生数量: {summary.total_doctors}")
    logger.log(level, f"  - 科室数量: {summary.total_departments}")
    logger.log(level, "-" * 30)
    logger.log(level, "检测结果:")
    logger.log(level, f"  - 高风险医生数: {summary.high_risk_doctors}")
    logger.log(level, f"  - 跨科开药记录: {summary.cross_dept_records}")
    logger.log(level, f"  - 发药时间异常: {summary.timing_anomalies}")
    logger.log(level, f"  - 关联规则数: {summary.association_rules_found}")
    logger.log(level, "-" * 30)
    logger.log(level, f"错误数: {summary.error_count}")

    if summary.warnings:
        logger.log(level, "-" * 30)
        logger.log(level, "警告信息:")
        for warning in summary.warnings:
            logger.log(level, f"  - {warning}")

    logger.log(level, "=" * 50)


# 全局性能监控器实例
_global_monitor: Optional[PerformanceMonitor] = None


def get_performance_monitor() -> PerformanceMonitor:
    """获取全局性能监控器"""
    global _global_monitor
    if _global_monitor is None:
        _global_monitor = PerformanceMonitor()
    return _global_monitor


def setup_logger(
    name: str,
    log_dir: Optional[Path] = None,
    level: int = logging.INFO,
    console_output: bool = True
) -> StructuredLogger:
    """
    设置日志记录器的便捷函数

    Args:
        name: 日志记录器名称
        log_dir: 日志目录
        level: 日志级别
        console_output: 是否输出到控制台

    Returns:
        StructuredLogger 实例
    """
    return StructuredLogger(name, log_dir, level, console_output)


def get_logger(name: str) -> logging.Logger:
    """
    获取标准 logging.Logger 实例（用于与其他库集成）

    Args:
        name: 日志记录器名称

    Returns:
        logging.Logger 实例
    """
    return logging.getLogger(name)
