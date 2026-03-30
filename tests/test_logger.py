"""
日志和监控模块单元测试
"""

import pytest
import time
import tempfile
from pathlib import Path
from datetime import datetime
import shutil
import logging

from src.logger import (
    StructuredLogger,
    AnalysisSummary,
    timing_decorator,
    PerformanceMonitor,
    log_analysis_summary,
    setup_logger,
    get_performance_monitor,
    get_logger
)


class TestStructuredLogger:
    """StructuredLogger 测试"""

    def test_init_with_default_params(self):
        """测试默认初始化"""
        logger = StructuredLogger("test_default")
        assert logger.name == "test_default"
        assert logger.logger is not None

    def test_init_with_custom_log_dir(self):
        """测试自定义日志目录"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            logger = StructuredLogger("test_custom_dir", log_dir=log_dir)
            assert logger.log_dir == log_dir

    def test_init_with_console_only(self):
        """测试仅控制台输出"""
        logger = StructuredLogger("test_console_only", console_output=True)
        assert len(logger.logger.handlers) >= 1

    def test_debug_log(self):
        """测试调试级别日志"""
        logger = StructuredLogger("test_debug", console_output=False)
        # 不应抛出异常
        logger.debug("debug message")

    def test_info_log(self):
        """测试信息级别日志"""
        logger = StructuredLogger("test_info", console_output=False)
        logger.info("info message")

    def test_warning_log(self):
        """测试警告级别日志"""
        logger = StructuredLogger("test_warning", console_output=False)
        logger.warning("warning message")

    def test_error_log(self):
        """测试错误级别日志"""
        logger = StructuredLogger("test_error", console_output=False)
        logger.error("error message")

    def test_critical_log(self):
        """测试严重级别日志"""
        logger = StructuredLogger("test_critical", console_output=False)
        logger.critical("critical message")

    def test_log_with_extra_data(self):
        """测试带额外数据的日志"""
        logger = StructuredLogger("test_extra", console_output=False)
        logger.info("message with data", key="value", number=123)


class TestAnalysisSummary:
    """AnalysisSummary 测试"""

    def test_create_empty_summary(self):
        """测试创建空摘要"""
        summary = AnalysisSummary()
        assert summary.total_records == 0
        assert summary.high_risk_doctors == 0
        assert len(summary.warnings) == 0

    def test_add_warning(self):
        """测试添加警告"""
        summary = AnalysisSummary()
        summary.add_warning("测试警告")
        assert len(summary.warnings) == 1
        assert summary.warnings[0] == "测试警告"

    def test_to_dict(self):
        """测试转换为字典"""
        summary = AnalysisSummary(
            total_records=100,
            total_doctors=10,
            total_departments=5,
            high_risk_doctors=3
        )
        summary.end_time = datetime.now()

        data = summary.to_dict()
        assert data["total_records"] == 100
        assert data["total_doctors"] == 10
        assert data["total_departments"] == 5
        assert data["high_risk_doctors"] == 3
        assert "duration_seconds" in data


class TestTimingDecorator:
    """timing_decorator 测试"""

    def test_decorator_without_logger(self):
        """测试不带日志记录器的装饰器"""
        @timing_decorator()
        def simple_function():
            time.sleep(0.01)
            return 42

        result = simple_function()
        assert result == 42

    def test_decorator_with_logger(self):
        """测试带日志记录器的装饰器"""
        logger = StructuredLogger("test_timing", console_output=False)

        @timing_decorator(logger=logger)
        def timed_function():
            time.sleep(0.01)
            return "done"

        result = timed_function()
        assert result == "done"

    def test_decorator_with_custom_name(self):
        """测试带自定义名称的装饰器"""
        @timing_decorator(name="custom_task")
        def named_function():
            time.sleep(0.01)
            return True

        result = named_function()
        assert result is True

    def test_decorator_preserves_function_name(self):
        """测试装饰器保留函数名"""
        @timing_decorator()
        def my_function():
            return 1

        assert my_function.__name__ == "my_function"


class TestPerformanceMonitor:
    """PerformanceMonitor 测试"""

    def test_record_single_timing(self):
        """测试记录单次耗时"""
        monitor = PerformanceMonitor()
        monitor.record("operation1", 1.5)

        stats = monitor.get_stats("operation1")
        assert stats is not None
        assert stats["count"] == 1
        assert stats["total"] == 1.5
        assert stats["avg"] == 1.5
        assert stats["min"] == 1.5
        assert stats["max"] == 1.5

    def test_record_multiple_timings(self):
        """测试记录多次耗时"""
        monitor = PerformanceMonitor()
        monitor.record("operation2", 1.0)
        monitor.record("operation2", 2.0)
        monitor.record("operation2", 3.0)

        stats = monitor.get_stats("operation2")
        assert stats["count"] == 3
        assert stats["total"] == 6.0
        assert stats["avg"] == 2.0
        assert stats["min"] == 1.0
        assert stats["max"] == 3.0

    def test_get_nonexistent_operation(self):
        """测试获取不存在的操作统计"""
        monitor = PerformanceMonitor()
        stats = monitor.get_stats("nonexistent")
        assert stats is None

    def test_get_all_stats(self):
        """测试获取所有操作统计"""
        monitor = PerformanceMonitor()
        monitor.record("op1", 1.0)
        monitor.record("op2", 2.0)

        all_stats = monitor.get_all_stats()
        assert "op1" in all_stats
        assert "op2" in all_stats


class TestLogAnalysisSummary:
    """log_analysis_summary 测试"""

    def test_log_summary_with_logger(self):
        """测试记录分析摘要"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            logger = StructuredLogger("test_summary", log_dir=log_dir)

            summary = AnalysisSummary(
                total_records=100,
                total_doctors=10,
                total_departments=5,
                high_risk_doctors=3,
                cross_dept_records=20,
                timing_anomalies=5,
                association_rules_found=15
            )
            summary.end_time = datetime.now()
            summary.add_warning("测试警告")

            # 不应抛出异常
            log_analysis_summary(summary, logger)

    def test_log_summary_without_logger(self):
        """测试不传日志记录器时不抛出异常"""
        summary = AnalysisSummary()
        summary.end_time = datetime.now()
        log_analysis_summary(summary, None)


class TestSetupLogger:
    """setup_logger 便捷函数测试"""

    def test_setup_logger_returns_structured_logger(self):
        """测试返回 StructuredLogger 实例"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"
            logger = setup_logger("test_setup", log_dir=log_dir)
            assert isinstance(logger, StructuredLogger)
            assert logger.name == "test_setup"


class TestGetLogger:
    """get_logger 函数测试"""

    def test_get_logger_returns_standard_logger(self):
        """测试返回标准 logging.Logger"""
        logger = get_logger("standard_logger")
        assert isinstance(logger, logging.Logger)


class TestIntegration:
    """集成测试"""

    def test_full_logging_workflow(self):
        """测试完整日志工作流"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_dir = Path(tmpdir) / "logs"

            # 创建日志记录器
            logger = setup_logger("integration_test", log_dir=log_dir)

            # 创建性能监控器
            monitor = get_performance_monitor()

            # 记录操作
            start = time.time()
            logger.info("开始分析")
            monitor.record("data_loading", 0.5)

            time.sleep(0.01)
            monitor.record("analysis", 0.3)

            logger.info("分析完成")
            elapsed = time.time() - start

            # 创建摘要
            summary = AnalysisSummary(
                total_records=100,
                total_doctors=10,
                high_risk_doctors=2
            )
            summary.end_time = datetime.now()

            # 记录摘要
            log_analysis_summary(summary, logger)

            # 验证日志文件创建
            log_file = log_dir / "integration_test.log"
            assert log_file.exists()
