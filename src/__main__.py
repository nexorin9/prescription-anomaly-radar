"""
科室代开药品异常检测器 - 主入口文件

支持两种运行模式：
1. API 模式（默认）：启动 FastAPI 服务
2. CLI 模式：使用 --cli 参数启动命令行工具

使用方法：
    # 启动 API 服务（默认端口 8000）
    python -m prescription_anomaly_radar

    # 启动 API 服务（指定端口）
    python -m prescription_anomaly_radar --port 8080

    # 使用 CLI 模式
    python -m prescription_anomaly_radar --cli --help
"""

import sys
import logging
import argparse
from pathlib import Path

# 添加项目根目录到路径
_project_root = Path(__file__).parent.parent
sys.path.insert(0, str(_project_root))


def setup_logging(level: str = "INFO"):
    """
    配置日志系统

    Args:
        level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
    """
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format=log_format,
        datefmt=date_format,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )

    # 设置第三方库日志级别
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("fastapi").setLevel(logging.WARNING)


def run_api(port: int = 8000, host: str = "0.0.0.0", log_level: str = "INFO"):
    """
    启动 FastAPI 服务

    Args:
        port: 服务端口
        host: 服务主机
        log_level: 日志级别
    """
    import uvicorn
    from src.api import app

    logger = logging.getLogger(__name__)
    logger.info("启动处方异常检测 API 服务...")
    logger.info(f"服务地址: http://{host}:{port}")
    logger.info(f"API 文档: http://{host}:{port}/docs")

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level=log_level.lower()
    )


def run_cli(args: list = None):
    """
    运行 CLI 命令行工具

    Args:
        args: CLI 参数列表
    """
    from src.cli import cli

    # 将参数传递给 click CLI
    cli.main(args=args, standalone_mode=False)


def main():
    """主入口函数"""
    # 检查是否使用 CLI 模式
    cli_mode = "--cli" in sys.argv

    if cli_mode:
        # CLI 模式：只处理顶层参数 --log-level，其余全部传给 click CLI
        parsed_kwargs = {}

        argv = sys.argv[1:]  # 去掉模块路径
        cli_start_idx = argv.index("--cli")
        cli_args = argv[cli_start_idx + 1:]  # --cli 之后的所有内容

        # 从 --cli 之前的参数中提取顶层选项
        pre_cli_args = argv[:cli_start_idx]
        i = 0
        while i < len(pre_cli_args):
            arg = pre_cli_args[i]
            if arg == "--log-level" and i + 1 < len(pre_cli_args):
                parsed_kwargs["log_level"] = pre_cli_args[i + 1]
                i += 2
                continue
            i += 1

        log_level = parsed_kwargs.get("log_level", "INFO")
        setup_logging(log_level)
    else:
        # API 模式：使用 argparse 完整解析
        parser = argparse.ArgumentParser(
            prog="prescription-anomaly-radar",
            description="科室代开药品异常检测器 - HIS 医嘱数据异常检测工具",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
示例:
  python -m prescription_anomaly_radar                    # 启动 API 服务
  python -m prescription_anomaly_radar --port 8080       # 指定端口启动
  python -m prescription_anomaly_radar --cli --help      # 查看 CLI 帮助
  python -m prescription_anomaly_radar --cli risk-list data/his_orders.csv --top 5
            """
        )

        parser.add_argument(
            "--port",
            type=int,
            default=8000,
            help="API 服务端口（默认: 8000）"
        )

        parser.add_argument(
            "--host",
            type=str,
            default="0.0.0.0",
            help="API 服务主机（默认: 0.0.0.0）"
        )

        parser.add_argument(
            "--log-level",
            type=str,
            default="INFO",
            choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
            help="日志级别（默认: INFO）"
        )

        parser.add_argument(
            "--version",
            action="version",
            version="%(prog)s 1.0.0"
        )

        args = parser.parse_args()
        setup_logging(args.log_level)

    # 全局异常处理
    def global_exception_handler(exc_type, exc_value, exc_traceback):
        """全局未捕获异常处理"""
        logger = logging.getLogger(__name__)
        if issubclass(exc_type, KeyboardInterrupt):
            logger.info("用户中断服务")
            sys.exit(0)
        elif issubclass(exc_type, SystemExit):
            raise
        else:
            logger.critical(
                f"未捕获的异常: {exc_type.__name__}: {exc_value}",
                exc_info=(exc_type, exc_value, exc_traceback)
            )
            sys.exit(1)

    # 设置全局异常处理器
    sys.excepthook = global_exception_handler

    # 根据参数选择运行模式
    if cli_mode:
        logging.getLogger(__name__).info("启动 CLI 命令行模式")
        run_cli(cli_args)
    else:
        logging.getLogger(__name__).info("启动 API 服务模式")
        run_api(port=args.port, host=args.host, log_level=args.log_level)


if __name__ == "__main__":
    main()
