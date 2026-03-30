"""
配置管理模块单元测试
"""

import pytest
import os
import tempfile
import yaml
from pathlib import Path

# 确保可以导入 config 模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import (
    Config,
    RiskWeights,
    RiskThresholds,
    TimingThresholds,
    AssociationRulesConfig,
    ApiConfig,
    LoggingConfig,
    DataPathsConfig,
    LLMConfig,
    get_config,
    reset_config,
    DEFAULT_CONFIG
)


class TestRiskWeights:
    """测试风险权重配置"""

    def test_default_values(self):
        """测试默认值"""
        weights = RiskWeights()
        assert weights.cross_dept == 0.4
        assert weights.timing == 0.3
        assert weights.association == 0.3

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"cross_dept": 0.5, "timing": 0.3, "association": 0.2}
        weights = RiskWeights.from_dict(data)
        assert weights.cross_dept == 0.5
        assert weights.timing == 0.3
        assert weights.association == 0.2

    def test_to_dict(self):
        """测试转换为字典"""
        weights = RiskWeights(0.5, 0.3, 0.2)
        result = weights.to_dict()
        assert result == {"cross_dept": 0.5, "timing": 0.3, "association": 0.2}

    def test_validate_valid(self):
        """测试有效权重验证"""
        weights = RiskWeights(0.4, 0.3, 0.3)
        assert weights.validate() is True

    def test_validate_invalid(self):
        """测试无效权重验证"""
        weights = RiskWeights(0.5, 0.3, 0.3)
        assert weights.validate() is False

    def test_from_dict_with_defaults(self):
        """测试从字典创建时使用默认值"""
        data = {"cross_dept": 0.5}
        weights = RiskWeights.from_dict(data)
        assert weights.cross_dept == 0.5
        assert weights.timing == 0.3  # 默认值
        assert weights.association == 0.3  # 默认值


class TestRiskThresholds:
    """测试风险阈值配置"""

    def test_default_values(self):
        """测试默认值"""
        thresholds = RiskThresholds()
        assert thresholds.extreme == 80
        assert thresholds.high == 60
        assert thresholds.medium == 40
        assert thresholds.low == 20

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"extreme": 90, "high": 70, "medium": 50, "low": 30}
        thresholds = RiskThresholds.from_dict(data)
        assert thresholds.extreme == 90
        assert thresholds.high == 70


class TestTimingThresholds:
    """测试发药延迟阈值配置"""

    def test_default_values(self):
        """测试默认值"""
        thresholds = TimingThresholds()
        assert thresholds.warning == 48
        assert thresholds.serious == 72
        assert thresholds.critical == 120

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"warning": 24, "serious": 48, "critical": 72}
        thresholds = TimingThresholds.from_dict(data)
        assert thresholds.warning == 24
        assert thresholds.critical == 72


class TestAssociationRulesConfig:
    """测试关联规则配置"""

    def test_default_values(self):
        """测试默认值"""
        config = AssociationRulesConfig()
        assert config.min_support == 0.01
        assert config.min_confidence == 0.1
        assert config.max_length == 5

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"min_support": 0.02, "min_confidence": 0.2, "max_length": 3}
        config = AssociationRulesConfig.from_dict(data)
        assert config.min_support == 0.02
        assert config.max_length == 3


class TestApiConfig:
    """测试 API 配置"""

    def test_default_values(self):
        """测试默认值"""
        config = ApiConfig()
        assert config.host == "0.0.0.0"
        assert config.port == 8000
        assert config.debug is False
        assert config.max_file_size_mb == 100

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"host": "127.0.0.1", "port": 9000, "debug": True}
        config = ApiConfig.from_dict(data)
        assert config.host == "127.0.0.1"
        assert config.port == 9000
        assert config.debug is True


class TestLoggingConfig:
    """测试日志配置"""

    def test_default_values(self):
        """测试默认值"""
        config = LoggingConfig()
        assert config.level == "INFO"
        assert config.file == "logs/api.log"

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"level": "DEBUG", "file": "logs/app.log"}
        config = LoggingConfig.from_dict(data)
        assert config.level == "DEBUG"
        assert config.file == "logs/app.log"


class TestDataPathsConfig:
    """测试数据路径配置"""

    def test_default_values(self):
        """测试默认值"""
        config = DataPathsConfig()
        assert config.upload_dir == "data/uploads"
        assert config.output_dir == "data/outputs"

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"upload_dir": "/tmp/uploads", "output_dir": "/tmp/outputs"}
        config = DataPathsConfig.from_dict(data)
        assert config.upload_dir == "/tmp/uploads"


class TestLLMConfig:
    """测试 LLM 配置"""

    def test_default_values(self):
        """测试默认值"""
        config = LLMConfig()
        assert config.enabled is False
        assert config.provider == "openai"
        assert config.model == "gpt-4"
        assert config.api_key is None

    def test_from_dict(self):
        """测试从字典创建"""
        data = {"enabled": True, "provider": "zhipu", "api_key": "test-key"}
        config = LLMConfig.from_dict(data)
        assert config.enabled is True
        assert config.api_key == "test-key"


class TestConfig:
    """测试配置管理器"""

    def setup_method(self):
        """每个测试前重置配置"""
        reset_config()

    def teardown_method(self):
        """每个测试后重置配置"""
        reset_config()

    def test_singleton_pattern(self):
        """测试单例模式"""
        config1 = Config()
        config2 = Config()
        assert config1 is config2

    def test_default_config(self):
        """测试默认配置"""
        config = Config()
        assert config.weights.cross_dept == 0.4
        assert config.cross_dept_threshold == 0.3
        assert config.api.port == 8000

    def test_config_from_dict(self):
        """测试从字典创建配置"""
        overrides = {
            "cross_dept_threshold": 0.5,
            "api": {"port": 9000}
        }
        config = Config(overrides=overrides)
        assert config.cross_dept_threshold == 0.5
        assert config.api.port == 9000
        assert config.weights.cross_dept == 0.4  # 未覆盖的保持默认值

    def test_config_from_yaml_file(self):
        """测试从 YAML 文件加载配置"""
        config_content = """
weights:
  cross_dept: 0.5
  timing: 0.3
  association: 0.2

cross_dept_threshold: 0.4

api:
  port: 8888
"""
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".yaml",
            delete=False,
            encoding="utf-8"
        ) as f:
            f.write(config_content)
            temp_file = f.name

        try:
            config = Config(config_file=temp_file)
            assert config.weights.cross_dept == 0.5
            assert config.weights.association == 0.2
            assert config.cross_dept_threshold == 0.4
            assert config.api.port == 8888
        finally:
            os.unlink(temp_file)

    def test_get_method(self):
        """测试 get 方法"""
        config = Config()
        assert config.get("weights.cross_dept") == 0.4
        assert config.get("api.port") == 8000
        assert config.get("nonexistent", "default") == "default"

    def test_validate_valid_config(self):
        """测试有效配置验证"""
        config = Config()
        errors = config.validate()
        assert len(errors) == 0

    def test_validate_invalid_weights(self):
        """测试无效权重验证"""
        overrides = {"weights": {"cross_dept": 0.5, "timing": 0.5, "association": 0.5}}
        config = Config(overrides=overrides)
        errors = config.validate()
        assert len(errors) > 0
        assert any("权重" in e or "weight" in e.lower() for e in errors)

    def test_validate_invalid_threshold(self):
        """测试无效阈值验证"""
        overrides = {"cross_dept_threshold": 1.5}
        config = Config(overrides=overrides)
        errors = config.validate()
        assert len(errors) > 0

    def test_to_dict(self):
        """测试转换为字典"""
        config = Config()
        config_dict = config.to_dict()
        assert isinstance(config_dict, dict)
        assert "weights" in config_dict
        assert "api" in config_dict

    def test_env_var_overrides(self):
        """测试环境变量覆盖"""
        os.environ["PAR_CROSS_DEPT_THRESHOLD"] = "0.45"
        os.environ["PAR_API_PORT"] = "9999"
        try:
            config = Config()
            assert config.cross_dept_threshold == 0.45
            assert config.api.port == 9999
        finally:
            del os.environ["PAR_CROSS_DEPT_THRESHOLD"]
            del os.environ["PAR_API_PORT"]


class TestGetConfigFunction:
    """测试 get_config 便捷函数"""

    def setup_method(self):
        """每个测试前重置配置"""
        reset_config()

    def teardown_method(self):
        """每个测试后重置配置"""
        reset_config()

    def test_get_config_creates_instance(self):
        """测试 get_config 创建配置实例"""
        config = get_config()
        assert config is not None
        assert isinstance(config, Config)

    def test_get_config_same_instance(self):
        """测试 get_config 返回相同实例"""
        config1 = get_config()
        config2 = get_config()
        assert config1 is config2

    def test_get_config_with_reset(self):
        """测试 get_config 重置功能"""
        config1 = get_config()
        config2 = get_config(reset=True)
        assert config1 is not config2


class TestConvenienceFunctions:
    """测试便捷函数"""

    def setup_method(self):
        """每个测试前重置配置"""
        reset_config()

    def teardown_method(self):
        """每个测试后重置配置"""
        reset_config()

    def test_get_weights(self):
        """测试 get_weights 函数"""
        from src.config import get_weights
        weights = get_weights()
        assert isinstance(weights, RiskWeights)
        assert weights.cross_dept == 0.4

    def test_get_cross_dept_threshold(self):
        """测试 get_cross_dept_threshold 函数"""
        from src.config import get_cross_dept_threshold
        threshold = get_cross_dept_threshold()
        assert threshold == 0.3

    def test_get_api_config(self):
        """测试 get_api_config 函数"""
        from src.config import get_api_config
        api_config = get_api_config()
        assert isinstance(api_config, ApiConfig)
        assert api_config.port == 8000

    def test_get_timing_thresholds(self):
        """测试 get_timing_thresholds 函数"""
        from src.config import get_timing_thresholds
        thresholds = get_timing_thresholds()
        assert isinstance(thresholds, TimingThresholds)
        assert thresholds.warning == 48


class TestConfigRepr:
    """测试配置 __repr__ 方法"""

    def setup_method(self):
        reset_config()

    def teardown_method(self):
        reset_config()

    def test_repr(self):
        """测试 __repr__ 输出"""
        config = Config()
        repr_str = repr(config)
        assert "Config" in repr_str
        assert "cross_dept_threshold" in repr_str


if __name__ == "__main__":
    pytest.main([__file__, "-v"])