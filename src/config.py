"""
配置管理模块
支持从 YAML 配置文件、环境变量和命令行参数加载配置
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass


# 默认配置
DEFAULT_CONFIG = {
    # 风险评分权重
    "weights": {
        "cross_dept": 0.4,
        "timing": 0.3,
        "association": 0.3
    },
    # 风险等级阈值
    "risk_thresholds": {
        "extreme": 80,
        "high": 60,
        "medium": 40,
        "low": 20
    },
    # 跨科开药检测阈值
    "cross_dept_threshold": 0.3,
    # 发药延迟阈值（小时）
    "timing_thresholds": {
        "warning": 48,
        "serious": 72,
        "critical": 120
    },
    # 关联规则挖掘参数
    "association_rules": {
        "min_support": 0.01,
        "min_confidence": 0.1,
        "max_length": 5
    },
    # 性能优化配置
    "performance": {
        "use_polars": True,
        "sample_size": 1000,
        "sample_strategy": "random",
        "fast_mode_min_support": 0.05,
        "enable_parallel": False,
        "n_workers": 4
    },
    # API 服务配置
    "api": {
        "host": "0.0.0.0",
        "port": 8000,
        "debug": False,
        "cors_origins": "*",
        "max_file_size_mb": 100
    },
    # 日志配置
    "logging": {
        "level": "INFO",
        "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        "date_format": "%Y-%m-%d %H:%M:%S",
        "file": "logs/api.log"
    },
    # 数据路径配置
    "data_paths": {
        "upload_dir": "data/uploads",
        "output_dir": "data/outputs",
        "patient_affiliation": "data/patient_affiliation.csv"
    },
    # LLM 配置（可选）
    "llm": {
        "enabled": False,
        "provider": "openai",
        "model": "gpt-4",
        "api_key": None,
        "base_url": None,
        "timeout": 30
    }
}


@dataclass
class RiskWeights:
    """风险评分权重配置"""
    cross_dept: float = 0.4
    timing: float = 0.3
    association: float = 0.3

    def to_dict(self) -> Dict[str, float]:
        return {
            "cross_dept": self.cross_dept,
            "timing": self.timing,
            "association": self.association
        }

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> "RiskWeights":
        return cls(
            cross_dept=data.get("cross_dept", 0.4),
            timing=data.get("timing", 0.3),
            association=data.get("association", 0.3)
        )

    def validate(self) -> bool:
        total = self.cross_dept + self.timing + self.association
        return abs(total - 1.0) < 0.001


@dataclass
class RiskThresholds:
    """风险等级阈值配置"""
    extreme: float = 80
    high: float = 60
    medium: float = 40
    low: float = 20

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> "RiskThresholds":
        return cls(
            extreme=data.get("extreme", 80),
            high=data.get("high", 60),
            medium=data.get("medium", 40),
            low=data.get("low", 20)
        )


@dataclass
class TimingThresholds:
    """发药延迟阈值配置"""
    warning: int = 48
    serious: int = 72
    critical: int = 120

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "TimingThresholds":
        return cls(
            warning=data.get("warning", 48),
            serious=data.get("serious", 72),
            critical=data.get("critical", 120)
        )


@dataclass
class AssociationRulesConfig:
    """关联规则挖掘配置"""
    min_support: float = 0.01
    min_confidence: float = 0.1
    max_length: int = 5

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AssociationRulesConfig":
        return cls(
            min_support=data.get("min_support", 0.01),
            min_confidence=data.get("min_confidence", 0.1),
            max_length=data.get("max_length", 5)
        )


@dataclass
class ApiConfig:
    """API 服务配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    cors_origins: str = "*"
    max_file_size_mb: int = 100

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ApiConfig":
        return cls(
            host=data.get("host", "0.0.0.0"),
            port=data.get("port", 8000),
            debug=data.get("debug", False),
            cors_origins=data.get("cors_origins", "*"),
            max_file_size_mb=data.get("max_file_size_mb", 100)
        )


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    date_format: str = "%Y-%m-%d %H:%M:%S"
    file: str = "logs/api.log"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LoggingConfig":
        return cls(
            level=data.get("level", "INFO"),
            format=data.get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
            date_format=data.get("date_format", "%Y-%m-%d %H:%M:%S"),
            file=data.get("file", "logs/api.log")
        )


@dataclass
class DataPathsConfig:
    """数据路径配置"""
    upload_dir: str = "data/uploads"
    output_dir: str = "data/outputs"
    patient_affiliation: str = "data/patient_affiliation.csv"

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> "DataPathsConfig":
        return cls(
            upload_dir=data.get("upload_dir", "data/uploads"),
            output_dir=data.get("output_dir", "data/outputs"),
            patient_affiliation=data.get("patient_affiliation", "data/patient_affiliation.csv")
        )


@dataclass
class LLMConfig:
    """LLM 配置"""
    enabled: bool = False
    provider: str = "openai"
    model: str = "gpt-4"
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    timeout: int = 30

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LLMConfig":
        return cls(
            enabled=data.get("enabled", False),
            provider=data.get("provider", "openai"),
            model=data.get("model", "gpt-4"),
            api_key=data.get("api_key"),
            base_url=data.get("base_url"),
            timeout=data.get("timeout", 30)
        )


@dataclass
class PerformanceConfig:
    """性能优化配置"""
    use_polars: bool = True
    sample_size: int = 1000
    sample_strategy: str = "random"
    fast_mode_min_support: float = 0.05
    enable_parallel: bool = False
    n_workers: int = 4

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PerformanceConfig":
        return cls(
            use_polars=data.get("use_polars", True),
            sample_size=data.get("sample_size", 1000),
            sample_strategy=data.get("sample_strategy", "random"),
            fast_mode_min_support=data.get("fast_mode_min_support", 0.05),
            enable_parallel=data.get("enable_parallel", False),
            n_workers=data.get("n_workers", 4)
        )


class Config:
    """全局配置管理器（单例模式）"""

    _instance: Optional["Config"] = None
    _initialized: bool = False

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        config_file: Optional[str] = None,
        overrides: Optional[Dict[str, Any]] = None
    ):
        """
        初始化配置管理器

        Args:
            config_file: 配置文件路径（YAML）
            overrides: 配置覆盖字典
        """
        if self._initialized:
            return

        self._config_file = config_file
        self._overrides = overrides or {}
        self._raw_config: Dict[str, Any] = {}

        # 加载配置
        self._load_config()

        # 解析为结构化配置对象
        self._parse_config()

        self._initialized = True

    def _load_config(self):
        """从文件和环境变量加载配置"""
        # 1. 从默认配置开始
        self._raw_config = self._deep_copy(DEFAULT_CONFIG)

        # 2. 从 YAML 文件加载
        if self._config_file and os.path.exists(self._config_file):
            with open(self._config_file, "r", encoding="utf-8") as f:
                file_config = yaml.safe_load(f)
                if file_config:
                    self._raw_config = self._merge_config(
                        self._raw_config,
                        file_config
                    )

        # 3. 从环境变量覆盖
        self._apply_env_overrides()

        # 4. 应用代码级覆盖
        if self._overrides:
            self._raw_config = self._merge_config(
                self._raw_config,
                self._overrides
            )

    def _apply_env_overrides(self):
        """应用环境变量覆盖"""
        env_mappings = {
            # 权重配置
            "PAR_WEIGHTS_CROSS_DEPT": ("weights", "cross_dept", "float"),
            "PAR_WEIGHTS_TIMING": ("weights", "timing", "float"),
            "PAR_WEIGHTS_ASSOCIATION": ("weights", "association", "float"),
            # 阈值配置
            "PAR_CROSS_DEPT_THRESHOLD": ("cross_dept_threshold", None, "float"),
            # API 配置
            "PAR_API_HOST": ("api", "host", "str"),
            "PAR_API_PORT": ("api", "port", "int"),
            "PAR_API_DEBUG": ("api", "debug", "bool"),
            # 日志配置
            "PAR_LOG_LEVEL": ("logging", "level", "str"),
            # 关联规则配置
            "PAR_MIN_SUPPORT": ("association_rules", "min_support", "float"),
            "PAR_MIN_CONFIDENCE": ("association_rules", "min_confidence", "float"),
            # LLM 配置
            "PAR_LLM_ENABLED": ("llm", "enabled", "bool"),
            "PAR_LLM_API_KEY": ("llm", "api_key", "str"),
            "PAR_LLM_PROVIDER": ("llm", "provider", "str"),
            "PAR_LLM_MODEL": ("llm", "model", "str"),
            # 性能配置
            "PAR_USE_POLARS": ("performance", "use_polars", "bool"),
            "PAR_SAMPLE_SIZE": ("performance", "sample_size", "int"),
            "PAR_SAMPLE_STRATEGY": ("performance", "sample_strategy", "str"),
            "PAR_FAST_MODE_MIN_SUPPORT": ("performance", "fast_mode_min_support", "float"),
            "PAR_ENABLE_PARALLEL": ("performance", "enable_parallel", "bool"),
            "PAR_N_WORKERS": ("performance", "n_workers", "int"),
        }

        for env_var, (section, key, type_) in env_mappings.items():
            value = os.environ.get(env_var)
            if value is None:
                continue

            # 类型转换
            if type_ == "int":
                value = int(value)
            elif type_ == "float":
                value = float(value)
            elif type_ == "bool":
                value = value.lower() in ("true", "1", "yes")
            # str 类型不需要转换

            if section and key:
                if section not in self._raw_config:
                    self._raw_config[section] = {}
                self._raw_config[section][key] = value
            elif section:
                self._raw_config[section] = value

    def _parse_config(self):
        """解析为结构化配置对象"""
        self.weights = RiskWeights.from_dict(
            self._raw_config.get("weights", DEFAULT_CONFIG["weights"])
        )
        self.risk_thresholds = RiskThresholds.from_dict(
            self._raw_config.get("risk_thresholds", DEFAULT_CONFIG["risk_thresholds"])
        )
        self.cross_dept_threshold = self._raw_config.get(
            "cross_dept_threshold",
            DEFAULT_CONFIG["cross_dept_threshold"]
        )
        self.timing_thresholds = TimingThresholds.from_dict(
            self._raw_config.get("timing_thresholds", DEFAULT_CONFIG["timing_thresholds"])
        )
        self.association_rules = AssociationRulesConfig.from_dict(
            self._raw_config.get("association_rules", DEFAULT_CONFIG["association_rules"])
        )
        self.api = ApiConfig.from_dict(
            self._raw_config.get("api", DEFAULT_CONFIG["api"])
        )
        self.logging = LoggingConfig.from_dict(
            self._raw_config.get("logging", DEFAULT_CONFIG["logging"])
        )
        self.data_paths = DataPathsConfig.from_dict(
            self._raw_config.get("data_paths", DEFAULT_CONFIG["data_paths"])
        )
        self.llm = LLMConfig.from_dict(
            self._raw_config.get("llm", DEFAULT_CONFIG["llm"])
        )
        self.performance = PerformanceConfig.from_dict(
            self._raw_config.get("performance", DEFAULT_CONFIG["performance"])
        )

    @staticmethod
    def _deep_copy(data: Any) -> Any:
        """深拷贝数据"""
        if isinstance(data, dict):
            return {k: Config._deep_copy(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [Config._deep_copy(item) for item in data]
        else:
            return data

    @staticmethod
    def _merge_config(base: Dict, override: Dict) -> Dict:
        """合并配置字典"""
        result = Config._deep_copy(base)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = Config._merge_config(result[key], value)
            else:
                result[key] = Config._deep_copy(value)
        return result

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键，支持点号分隔的路径，如 "weights.cross_dept"
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split(".")
        value = self._raw_config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def to_dict(self) -> Dict[str, Any]:
        """返回原始配置字典"""
        return self._raw_config

    def setup_logging(self, logger_name: Optional[str] = None):
        """
        配置日志系统

        Args:
            logger_name: 可选的日志器名称
        """
        log_format = self.logging.format
        date_format = self.logging.date_format

        logging.basicConfig(
            level=getattr(logging, self.logging.level.upper(), logging.INFO),
            format=log_format,
            datefmt=date_format,
            handlers=[
                logging.StreamHandler()
            ]
        )

        # 如果配置了日志文件，添加文件处理器
        if self.logging.file:
            log_file = Path(self.logging.file)
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(
                log_file,
                encoding="utf-8"
            )
            file_handler.setFormatter(
                logging.Formatter(log_format, datefmt=date_format)
            )
            logging.getLogger(logger_name or __name__).addHandler(file_handler)

        # 设置第三方库日志级别
        logging.getLogger("uvicorn").setLevel(logging.WARNING)
        logging.getLogger("fastapi").setLevel(logging.WARNING)

    def validate(self) -> List[str]:
        """
        验证配置有效性

        Returns:
            错误列表，如果为空则配置有效
        """
        errors = []

        # 验证权重和
        if not self.weights.validate():
            errors.append(
                f"风险评分权重之和不等于1: "
                f"cross_dept={self.weights.cross_dept}, "
                f"timing={self.weights.timing}, "
                f"association={self.weights.association}"
            )

        # 验证阈值范围
        if not (0 <= self.cross_dept_threshold <= 1):
            errors.append(
                f"跨科开药阈值必须在0-1之间: {self.cross_dept_threshold}"
            )

        # 验证风险等级阈值
        if not (
            self.risk_thresholds.extreme >= self.risk_thresholds.high >=
            self.risk_thresholds.medium >= self.risk_thresholds.low
        ):
            errors.append("风险等级阈值必须满足: extreme >= high >= medium >= low")

        # 验证延迟阈值
        if not (
            self.timing_thresholds.warning <= self.timing_thresholds.serious <=
            self.timing_thresholds.critical
        ):
            errors.append(
                "发药延迟阈值必须满足: warning <= serious <= critical"
            )

        # 验证关联规则参数
        if not (0 < self.association_rules.min_support <= 1):
            errors.append(
                f"最小支持度必须在0-1之间: {self.association_rules.min_support}"
            )
        if not (0 < self.association_rules.min_confidence <= 1):
            errors.append(
                f"最小置信度必须在0-1之间: {self.association_rules.min_confidence}"
            )

        return errors

    def __repr__(self) -> str:
        return (
            f"Config("
            f"weights={self.weights}, "
            f"cross_dept_threshold={self.cross_dept_threshold}, "
            f"api_port={self.api.port}"
            f")"
        )


def get_config(
    config_file: Optional[str] = None,
    overrides: Optional[Dict[str, Any]] = None,
    reset: bool = False
) -> Config:
    """
    获取全局配置实例

    Args:
        config_file: 配置文件路径
        overrides: 配置覆盖
        reset: 是否重置已存在的配置实例

    Returns:
        Config 实例
    """
    if reset:
        Config._instance = None
        Config._initialized = False

    # 如果没有实例，创建一个
    if Config._instance is None:
        # 尝试查找默认配置文件
        if config_file is None:
            default_paths = [
                "config.yaml",
                "config.yml",
                os.path.join("conf", "config.yaml"),
            ]
            for path in default_paths:
                if os.path.exists(path):
                    config_file = path
                    break

        Config(config_file=config_file, overrides=overrides)

    return Config._instance


def reset_config():
    """重置配置实例（用于测试）"""
    Config._instance = None
    Config._initialized = False


# 便捷函数
def load_config(config_file: Optional[str] = None) -> Config:
    """加载配置并返回实例"""
    return get_config(config_file=config_file)


def get_weights() -> RiskWeights:
    """获取风险评分权重"""
    return get_config().weights


def get_risk_thresholds() -> RiskThresholds:
    """获取风险阈值"""
    return get_config().risk_thresholds


def get_timing_thresholds() -> TimingThresholds:
    """获取发药延迟阈值"""
    return get_config().timing_thresholds


def get_association_rules_config() -> AssociationRulesConfig:
    """获取关联规则配置"""
    return get_config().association_rules


def get_cross_dept_threshold() -> float:
    """获取跨科开药阈值"""
    return get_config().cross_dept_threshold


def get_api_config() -> ApiConfig:
    """获取 API 配置"""
    return get_config().api


def get_logging_config() -> LoggingConfig:
    """获取日志配置"""
    return get_config().logging


def get_data_paths() -> DataPathsConfig:
    """获取数据路径配置"""
    return get_config().data_paths


def get_llm_config() -> LLMConfig:
    """获取 LLM 配置"""
    return get_config().llm


def get_performance_config() -> PerformanceConfig:
    """获取性能优化配置"""
    return get_config().performance