"""
LLM 解释模块测试
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from src.llm_explainer import (
    LLMExplainer,
    LLMResponse,
    explain_doctor,
    explain_department,
    explain_rule
)


class TestLLMResponse:
    """测试 LLMResponse 数据类"""

    def test_successful_response(self):
        """测试成功响应"""
        response = LLMResponse(
            success=True,
            content="测试内容",
            provider="openai",
            model="gpt-4",
            tokens_used=100,
            duration_ms=500
        )
        assert response.success is True
        assert response.content == "测试内容"
        assert response.provider == "openai"
        assert response.model == "gpt-4"
        assert response.tokens_used == 100
        assert response.duration_ms == 500

    def test_failed_response(self):
        """测试失败响应"""
        response = LLMResponse(
            success=False,
            error="API Error",
            provider="openai",
            model="gpt-4"
        )
        assert response.success is False
        assert response.error == "API Error"
        assert response.content is None


class TestLLMExplainerInit:
    """测试 LLMExplainer 初始化"""

    def test_init_with_default_config(self):
        """测试使用默认配置初始化"""
        explainer = LLMExplainer()
        assert explainer._config is not None
        assert explainer._client is None
        assert explainer._initialized is False

    def test_init_with_custom_config(self):
        """测试使用自定义配置初始化"""
        from src.config import LLMConfig
        config = LLMConfig(enabled=False, provider="openai", model="gpt-3.5")
        explainer = LLMExplainer(config)
        assert explainer._config == config
        assert explainer._config.enabled is False


class TestLLMExplainerDefaultExplanations:
    """测试默认解释"""

    def test_default_doctor_explanation(self):
        """测试默认医生解释"""
        explainer = LLMExplainer()
        assert "跨科室开药" in explainer.DEFAULT_DOCTOR_EXPLANATION
        assert "发药时间" in explainer.DEFAULT_DOCTOR_EXPLANATION
        assert "医务科" in explainer.DEFAULT_DOCTOR_EXPLANATION

    def test_default_department_explanation(self):
        """测试默认科室解释"""
        explainer = LLMExplainer()
        assert "科室" in explainer.DEFAULT_DEPARTMENT_EXPLANATION
        assert "高风险医生" in explainer.DEFAULT_DEPARTMENT_EXPLANATION

    def test_default_association_rule_explanation(self):
        """测试默认关联规则解释"""
        explainer = LLMExplainer()
        assert "关联规则" in explainer.DEFAULT_ASSOCIATION_RULE_EXPLANATION
        assert "开药模式" in explainer.DEFAULT_ASSOCIATION_RULE_EXPLANATION


class TestLLMExplainerInitialization:
    """测试 LLM 客户端初始化"""

    @patch('src.llm_explainer.get_llm_config')
    def test_init_without_api_key(self, mock_get_config):
        """测试未配置 API Key 时初始化失败"""
        from src.config import LLMConfig
        mock_get_config.return_value = LLMConfig(enabled=False, api_key=None)

        explainer = LLMExplainer()
        result = explainer._initialize()

        assert result is False
        assert explainer._client is None

    @patch('src.llm_explainer.get_llm_config')
    def test_init_with_openai_api_key(self, mock_get_config):
        """测试配置 OpenAI API Key 时的初始化"""
        from src.config import LLMConfig
        mock_get_config.return_value = LLMConfig(
            enabled=True,
            provider="openai",
            api_key="test-key",
            model="gpt-4"
        )

        with patch('src.llm_explainer.LLMExplainer._init_openai') as mock_init:
            mock_init.return_value = MagicMock()
            explainer = LLMExplainer()
            result = explainer._initialize()

            # 由于 mock，返回 False（_init_openai 内部导入 openai 会失败）
            # 但 _initialized 标志会被设置
            assert explainer._initialized is True


class TestBuildPrompts:
    """测试提示构建"""

    def test_build_doctor_prompt(self):
        """测试构建医生解释提示"""
        explainer = LLMExplainer()
        doctor_record = {
            'doctor_id': 'DR0101',
            'department_name': '心内科',
            'risk_score': 75,
            'risk_level': '高风险',
            'cross_dept_index': 0.5,
            'timing_score': 30,
            'association_score': 40,
            'total_orders': 100,
            'cross_dept_orders': 50,
            'timing_anomaly_count': 5
        }

        prompt = explainer._build_doctor_prompt(doctor_record)

        assert 'DR0101' in prompt
        assert '心内科' in prompt
        assert '75' in prompt
        assert '50' in prompt  # 50% 跨科开药
        assert '5' in prompt  # 5条时间异常

    def test_build_department_prompt(self):
        """测试构建科室解释提示"""
        explainer = LLMExplainer()
        dept_record = {
            'department_name': '心内科',
            'doctor_count': 10,
            'avg_risk_score': 65.5,
            'max_risk_score': 85.0,
            'high_risk_doctor_count': 3,
            'medium_risk_doctor_count': 4,
            'total_orders': 5000
        }

        prompt = explainer._build_department_prompt(dept_record)

        assert '心内科' in prompt
        assert '10' in prompt
        assert '65.5' in prompt
        assert '3' in prompt  # 3个高风险医生

    def test_build_association_rule_prompt(self):
        """测试构建关联规则解释提示"""
        explainer = LLMExplainer()
        rule = {
            'antecedent': 'DR0101 + 二甲双胍',
            'consequent': '跨科开药',
            'support': 0.05,
            'confidence': 0.8,
            'lift': 2.5
        }

        prompt = explainer._build_association_rule_prompt(rule)

        assert 'DR0101 + 二甲双胍' in prompt
        assert '跨科开药' in prompt
        assert '80' in prompt  # 80% 置信度


class TestExplainDoctorAnomaly:
    """测试医生异常解释"""

    def test_explain_doctor_with_fallback(self):
        """测试使用降级策略生成医生解释"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))
        doctor_record = {
            'doctor_id': 'DR0101',
            'department_name': '心内科',
            'risk_score': 75,
            'risk_level': '高风险'
        }

        result = explainer.explain_doctor_anomaly(doctor_record)

        # 应该返回默认解释
        assert "跨科室开药" in result
        assert "发药时间" in result

    @patch.object(LLMExplainer, '_call_llm')
    def test_explain_doctor_with_llm(self, mock_call_llm):
        """测试使用 LLM 生成医生解释"""
        from src.config import LLMConfig

        mock_call_llm.return_value = LLMResponse(
            success=True,
            content="该医生存在明显的跨科室开药行为，需要重点关注。",
            provider="openai",
            model="gpt-4"
        )

        explainer = LLMExplainer(LLMConfig(enabled=True, api_key="test-key"))
        explainer._initialized = True
        explainer._client = MagicMock()

        doctor_record = {
            'doctor_id': 'DR0101',
            'department_name': '心内科',
            'risk_score': 75,
            'risk_level': '高风险',
            'cross_dept_index': 0.5,
            'timing_score': 30,
            'association_score': 40,
            'total_orders': 100,
            'cross_dept_orders': 50,
            'timing_anomaly_count': 5
        }

        result = explainer.explain_doctor_anomaly(doctor_record)

        assert "该医生存在明显的跨科室开药行为" in result
        mock_call_llm.assert_called_once()

    @patch.object(LLMExplainer, '_call_llm')
    def test_explain_doctor_llm_failure(self, mock_call_llm):
        """测试 LLM 调用失败时降级"""
        from src.config import LLMConfig

        mock_call_llm.return_value = LLMResponse(
            success=False,
            error="API Error"
        )

        explainer = LLMExplainer(LLMConfig(enabled=True, api_key="test-key"))
        explainer._initialized = True
        explainer._client = MagicMock()

        doctor_record = {
            'doctor_id': 'DR0101',
            'department_name': '心内科',
            'risk_score': 75,
            'risk_level': '高风险'
        }

        result = explainer.explain_doctor_anomaly(doctor_record)

        # 应该返回默认解释
        assert "跨科室开药" in result


class TestExplainDepartmentRisk:
    """测试科室风险解释"""

    def test_explain_department_with_fallback(self):
        """测试使用降级策略生成科室解释"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))
        dept_record = {
            'department_name': '心内科',
            'doctor_count': 10,
            'avg_risk_score': 65.5
        }

        result = explainer.explain_department_risk(dept_record)

        assert "科室" in result
        assert "高风险医生" in result

    @patch.object(LLMExplainer, '_call_llm')
    def test_explain_department_with_llm(self, mock_call_llm):
        """测试使用 LLM 生成科室解释"""
        from src.config import LLMConfig

        mock_call_llm.return_value = LLMResponse(
            success=True,
            content="该科室整体风险可控，但需关注部分高风险医生。",
            provider="openai",
            model="gpt-4"
        )

        explainer = LLMExplainer(LLMConfig(enabled=True, api_key="test-key"))
        explainer._initialized = True
        explainer._client = MagicMock()

        dept_record = {
            'department_name': '心内科',
            'doctor_count': 10,
            'avg_risk_score': 65.5,
            'max_risk_score': 85.0,
            'high_risk_doctor_count': 3,
            'medium_risk_doctor_count': 4,
            'total_orders': 5000
        }

        result = explainer.explain_department_risk(dept_record)

        assert "该科室整体风险可控" in result
        mock_call_llm.assert_called_once()


class TestExplainAssociationRule:
    """测试关联规则解释"""

    def test_explain_rule_with_fallback(self):
        """测试使用降级策略生成关联规则解释"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))
        rule = {
            'antecedent': 'DR0101 + 二甲双胍',
            'consequent': '跨科开药',
            'support': 0.05,
            'confidence': 0.8,
            'lift': 2.5
        }

        result = explainer.explain_association_rule(rule)

        assert "关联规则" in result
        assert "开药模式" in result

    @patch.object(LLMExplainer, '_call_llm')
    def test_explain_rule_with_llm(self, mock_call_llm):
        """测试使用 LLM 生成关联规则解释"""
        from src.config import LLMConfig

        mock_call_llm.return_value = LLMResponse(
            success=True,
            content="该关联规则表示医生在为特定患者开药时存在明显倾向。",
            provider="openai",
            model="gpt-4"
        )

        explainer = LLMExplainer(LLMConfig(enabled=True, api_key="test-key"))
        explainer._initialized = True
        explainer._client = MagicMock()

        rule = {
            'antecedent': 'DR0101 + 二甲双胍',
            'consequent': '跨科开药',
            'support': 0.05,
            'confidence': 0.8,
            'lift': 2.5
        }

        result = explainer.explain_association_rule(rule)

        assert "该关联规则表示医生在为特定患者开药时存在明显倾向" in result
        mock_call_llm.assert_called_once()


class TestBatchExplain:
    """测试批量解释"""

    def test_batch_explain_doctors_fallback(self):
        """测试批量生成医生解释（降级模式）"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))

        doctor_records = [
            {'doctor_id': 'DR0101', 'department_name': '心内科', 'risk_score': 75},
            {'doctor_id': 'DR0102', 'department_name': '神经内科', 'risk_score': 60}
        ]

        results = explainer.batch_explain_doctors(doctor_records)

        assert 'DR0101' in results
        assert 'DR0102' in results
        assert "跨科室开药" in results['DR0101']
        assert "跨科室开药" in results['DR0102']

    def test_batch_explain_departments_fallback(self):
        """测试批量生成科室解释（降级模式）"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))

        dept_records = [
            {'department_name': '心内科', 'doctor_count': 10, 'avg_risk_score': 65.5},
            {'department_name': '神经内科', 'doctor_count': 8, 'avg_risk_score': 55.0}
        ]

        results = explainer.batch_explain_departments(dept_records)

        assert '心内科' in results
        assert '神经内科' in results
        assert "高风险医生" in results['心内科']


class TestIsAvailable:
    """测试 LLM 可用性检查"""

    def test_is_available_false_when_disabled(self):
        """测试未启用时不可用"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))
        assert explainer.is_available() is False

    @patch.object(LLMExplainer, '_initialize')
    def test_is_available_false_when_client_none(self, mock_init):
        """测试客户端初始化失败时不可用"""
        from src.config import LLMConfig

        mock_init.return_value = False

        explainer = LLMExplainer(LLMConfig(enabled=True, api_key="test-key"))
        assert explainer.is_available() is False


class TestConvenienceFunctions:
    """测试便捷函数"""

    def test_explain_doctor_convenience_function(self):
        """测试 explain_doctor 便捷函数"""
        from src.config import LLMConfig

        doctor_record = {
            'doctor_id': 'DR0101',
            'department_name': '心内科',
            'risk_score': 75
        }

        result = explain_doctor(doctor_record, LLMConfig(enabled=False))

        assert "跨科室开药" in result

    def test_explain_department_convenience_function(self):
        """测试 explain_department 便捷函数"""
        from src.config import LLMConfig

        dept_record = {
            'department_name': '心内科',
            'avg_risk_score': 65.5
        }

        result = explain_department(dept_record, LLMConfig(enabled=False))

        assert "科室" in result

    def test_explain_rule_convenience_function(self):
        """测试 explain_rule 便捷函数"""
        from src.config import LLMConfig

        rule = {
            'antecedent': 'DR0101 + 二甲双胍',
            'consequent': '跨科开药',
            'support': 0.05,
            'confidence': 0.8
        }

        result = explain_rule(rule, LLMConfig(enabled=False))

        assert "关联规则" in result


class TestLLMCallLogging:
    """测试 LLM 调用日志"""

    def test_log_llm_call(self):
        """测试 LLM 调用日志记录"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=True))

        response = LLMResponse(
            success=True,
            content="测试内容",
            provider="openai",
            model="gpt-4",
            tokens_used=100,
            duration_ms=500
        )

        # 应该不抛出异常
        explainer._log_llm_call("explain_doctor_anomaly", "DR0101", response)


class TestEdgeCases:
    """测试边界情况"""

    def test_explain_doctor_missing_fields(self):
        """测试医生记录缺少字段"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))

        doctor_record = {}

        result = explainer.explain_doctor_anomaly(doctor_record)

        assert "未知" in result or "跨科室开药" in result

    def test_explain_department_missing_fields(self):
        """测试科室记录缺少字段"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))

        dept_record = {}

        result = explainer.explain_department_risk(dept_record)

        assert "未知" in result or "科室" in result

    def test_explain_rule_missing_fields(self):
        """测试关联规则缺少字段"""
        from src.config import LLMConfig

        explainer = LLMExplainer(LLMConfig(enabled=False))

        rule = {}

        result = explainer.explain_association_rule(rule)

        assert "关联规则" in result or "未知" in result
