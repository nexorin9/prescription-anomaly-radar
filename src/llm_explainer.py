"""
LLM 解释模块
使用 LLM 为异常检测结果生成自然语言解释（可选功能，未配置 API Key 时降级）
"""

import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime

from .config import get_llm_config, LLMConfig

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """LLM 调用响应"""
    success: bool
    content: Optional[str] = None
    error: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    tokens_used: Optional[int] = None
    duration_ms: Optional[int] = None


class LLMExplainer:
    """LLM 解释器，为异常检测结果生成自然语言解释"""

    # 默认解释模板
    DEFAULT_DOCTOR_EXPLANATION = (
        "该医生的风险评分较高，主要原因可能包括："
        "1) 存在跨科室开药行为，可能为非本科室患者开具本科室药品；"
        "2) 发药时间存在异常，如延迟时间过长或提前发药；"
        "3) 开药模式与关联规则存在异常，可能存在药品过度集中或不合理用药组合。"
        "建议医务科或医保办进行人工核查，确认是否存在代开药品等违规行为。"
    )

    DEFAULT_DEPARTMENT_EXPLANATION = (
        "该科室的风险评分处于较高水平，可能原因包括："
        "1) 科室内存在多名高风险医生；"
        "2) 科室整体跨科开药指数偏高；"
        "3) 科室患者流向存在异常，部分患者未在本科室就诊。"
        "建议加强对本科室的处方审核和用药监控。"
    )

    DEFAULT_ASSOCIATION_RULE_EXPLANATION = (
        "该关联规则表示一种异常的开药模式组合："
        "当医生开具某类药品时，同时伴随较高的跨科开药行为，"
        "可能存在为特定患者群体集中开药的情况。"
        "这种模式需要进一步的人工核查以确认是否存在违规行为。"
    )

    def __init__(self, config: Optional[LLMConfig] = None):
        """
        初始化 LLM 解释器

        Args:
            config: LLM 配置，如果为 None 则从全局配置获取
        """
        self._config = config or get_llm_config()
        self._client = None
        self._initialized = False

    def _initialize(self) -> bool:
        """
        初始化 LLM 客户端

        Returns:
            bool: 初始化是否成功
        """
        if self._initialized:
            return self._client is not None

        self._initialized = True

        if not self._config.enabled or not self._config.api_key:
            logger.info("LLM 未启用或未配置 API Key，将使用默认解释")
            return False

        try:
            if self._config.provider == "openai":
                self._client = self._init_openai()
            elif self._config.provider == "zhipu":
                self._client = self._init_zhipu()
            elif self._config.provider == "dashscope":
                self._client = self._init_dashscope()
            else:
                logger.warning(f"不支持的 LLM 提供商: {self._config.provider}")
                return False

            logger.info(f"LLM 客户端初始化成功: {self._config.provider}/{self._config.model}")
            return True
        except Exception as e:
            logger.error(f"LLM 客户端初始化失败: {e}")
            return False

    def _init_openai(self):
        """初始化 OpenAI 客户端"""
        try:
            from openai import OpenAI
            client = OpenAI(
                api_key=self._config.api_key,
                base_url=self._config.base_url,
                timeout=self._config.timeout
            )
            return client
        except ImportError:
            logger.warning("openai 库未安装，请运行: pip install openai")
            return None

    def _init_zhipu(self):
        """初始化智谱 AI 客户端"""
        try:
            from zhipuai import ZhipuAI
            client = ZhipuAI(
                api_key=self._config.api_key,
                timeout=self._config.timeout
            )
            return client
        except ImportError:
            logger.warning("zhipuai 库未安装，请运行: pip install zhipuai")
            return None

    def _init_dashscope(self):
        """初始化阿里云 DashScope 客户端"""
        try:
            import dashscope
            dashscope.api_key = self._config.api_key
            return dashscope
        except ImportError:
            logger.warning("dashscope 库未安装，请运行: pip install dashscope")
            return None

    def _call_openai(self, prompt: str, system_prompt: str) -> LLMResponse:
        """调用 OpenAI API"""
        if self._client is None:
            return LLMResponse(success=False, error="OpenAI 客户端未初始化")

        start_time = datetime.now()
        try:
            response = self._client.chat.completions.create(
                model=self._config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            content = response.choices[0].message.content
            tokens = response.usage.total_tokens if hasattr(response, 'usage') else None

            logger.info(f"OpenAI API 调用成功，耗时: {duration_ms}ms")

            return LLMResponse(
                success=True,
                content=content,
                provider="openai",
                model=self._config.model,
                tokens_used=tokens,
                duration_ms=duration_ms
            )
        except Exception as e:
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            logger.error(f"OpenAI API 调用失败: {e}")
            return LLMResponse(
                success=False,
                error=str(e),
                provider="openai",
                model=self._config.model,
                duration_ms=duration_ms
            )

    def _call_zhipu(self, prompt: str, system_prompt: str) -> LLMResponse:
        """调用智谱 AI API"""
        if self._client is None:
            return LLMResponse(success=False, error="智谱 AI 客户端未初始化")

        start_time = datetime.now()
        try:
            response = self._client.chat.completions.create(
                model=self._config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            content = response.choices[0].message.content
            tokens = response.usage.total_tokens if hasattr(response, 'usage') else None

            logger.info(f"智谱 AI API 调用成功，耗时: {duration_ms}ms")

            return LLMResponse(
                success=True,
                content=content,
                provider="zhipu",
                model=self._config.model,
                tokens_used=tokens,
                duration_ms=duration_ms
            )
        except Exception as e:
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            logger.error(f"智谱 AI API 调用失败: {e}")
            return LLMResponse(
                success=False,
                error=str(e),
                provider="zhipu",
                model=self._config.model,
                duration_ms=duration_ms
            )

    def _call_dashscope(self, prompt: str, system_prompt: str) -> LLMResponse:
        """调用阿里云 DashScope API"""
        if self._client is None:
            return LLMResponse(success=False, error="DashScope 客户端未初始化")

        start_time = datetime.now()
        try:
            from dashscope import Generation
            response = Generation.call(
                model=self._config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)

            if response.status == 200:
                content = response.output.text
                logger.info(f"DashScope API 调用成功，耗时: {duration_ms}ms")
                return LLMResponse(
                    success=True,
                    content=content,
                    provider="dashscope",
                    model=self._config.model,
                    duration_ms=duration_ms
                )
            else:
                logger.error(f"DashScope API 调用失败: {response.message}")
                return LLMResponse(
                    success=False,
                    error=response.message,
                    provider="dashscope",
                    model=self._config.model,
                    duration_ms=duration_ms
                )
        except Exception as e:
            duration_ms = int((datetime.now() - start_time).total_seconds() * 1000)
            logger.error(f"DashScope API 调用失败: {e}")
            return LLMResponse(
                success=False,
                error=str(e),
                provider="dashscope",
                model=self._config.model,
                duration_ms=duration_ms
            )

    def _call_llm(self, prompt: str, system_prompt: str = "你是一位医院管理专家，擅长分析医疗数据异常。") -> LLMResponse:
        """
        调用 LLM API

        Args:
            prompt: 用户提示
            system_prompt: 系统提示

        Returns:
            LLMResponse: LLM 响应
        """
        if not self._initialize():
            return LLMResponse(success=False, error="LLM 未初始化")

        if self._config.provider == "openai":
            return self._call_openai(prompt, system_prompt)
        elif self._config.provider == "zhipu":
            return self._call_zhipu(prompt, system_prompt)
        elif self._config.provider == "dashscope":
            return self._call_dashscope(prompt, system_prompt)
        else:
            return LLMResponse(success=False, error=f"不支持的提供商: {self._config.provider}")

    def explain_doctor_anomaly(self, doctor_record: Dict[str, Any]) -> str:
        """
        生成医生异常的自然语言解释

        Args:
            doctor_record: 医生异常记录，包含以下字段：
                - doctor_id: 医生工号
                - department_name: 科室名称
                - risk_score: 风险评分
                - risk_level: 风险等级
                - cross_dept_index: 跨科开药指数
                - timing_score: 时间异常评分
                - association_score: 关联规则评分
                - total_orders: 总开药量
                - cross_dept_orders: 跨科开药量
                - timing_anomaly_count: 时间异常数

        Returns:
            str: 自然语言解释
        """
        # 构建提示
        prompt = self._build_doctor_prompt(doctor_record)

        # 调用 LLM
        response = self._call_llm(prompt)

        if response.success:
            self._log_llm_call("explain_doctor_anomaly", doctor_record.get("doctor_id"), response)
            return response.content
        else:
            logger.warning(f"LLM 调用失败，使用默认解释: {response.error}")
            return self.DEFAULT_DOCTOR_EXPLANATION

    def _build_doctor_prompt(self, doctor_record: Dict[str, Any]) -> str:
        """构建医生解释提示"""
        return f"""请分析以下医生的异常风险情况，并给出简洁的中文解释：

医生工号：{doctor_record.get('doctor_id', '未知')}
所属科室：{doctor_record.get('department_name', '未知')}
风险评分：{doctor_record.get('risk_score', 0)}分（{doctor_record.get('risk_level', '未知')}）
总开药量：{doctor_record.get('total_orders', 0)}条
跨科开药指数：{doctor_record.get('cross_dept_index', 0):.2%}
跨科开药量：{doctor_record.get('cross_dept_orders', 0)}条
发药时间异常数：{doctor_record.get('timing_anomaly_count', 0)}
时间异常评分：{doctor_record.get('timing_score', 0)}分
关联规则评分：{doctor_record.get('association_score', 0)}分

请用简洁专业的中文解释：
1. 该医生存在哪些主要异常
2. 可能的原因和风险点
3. 建议的核查方向

请用医院管理视角进行分析，不要使用法律/审判隐喻。"""

    def explain_department_risk(self, dept_record: Dict[str, Any]) -> str:
        """
        生成科室风险的自然语言解释

        Args:
            dept_record: 科室风险记录，包含以下字段：
                - department_name: 科室名称
                - doctor_count: 医生数量
                - avg_risk_score: 平均风险评分
                - max_risk_score: 最高风险评分
                - high_risk_doctor_count: 高风险医生数量
                - medium_risk_doctor_count: 中等风险医生数量
                - total_orders: 总开药量

        Returns:
            str: 自然语言解释
        """
        prompt = self._build_department_prompt(dept_record)

        response = self._call_llm(prompt)

        if response.success:
            self._log_llm_call("explain_department_risk", dept_record.get("department_name"), response)
            return response.content
        else:
            logger.warning(f"LLM 调用失败，使用默认解释: {response.error}")
            return self.DEFAULT_DEPARTMENT_EXPLANATION

    def _build_department_prompt(self, dept_record: Dict[str, Any]) -> str:
        """构建科室解释提示"""
        return f"""请分析以下科室的风险情况，并给出简洁的中文解释：

科室名称：{dept_record.get('department_name', '未知')}
科室医生数：{dept_record.get('doctor_count', 0)}人
平均风险评分：{dept_record.get('avg_risk_score', 0):.2f}分
最高风险评分：{dept_record.get('max_risk_score', 0):.2f}分
高风险医生数：{dept_record.get('high_risk_doctor_count', 0)}人
中等风险医生数：{dept_record.get('medium_risk_doctor_count', 0)}人
总开药量：{dept_record.get('total_orders', 0)}条

请用简洁专业的中文解释：
1. 该科室的主要风险点
2. 与其他科室相比的异常程度
3. 建议的管理改进方向

请用医院管理视角进行分析。"""

    def explain_association_rule(self, rule: Dict[str, Any]) -> str:
        """
        生成关联规则的自然语言解释

        Args:
            rule: 关联规则，包含以下字段：
                - antecedent: 前件（药品/医生组合）
                - consequent: 后件（结果，如跨科开药）
                - support: 支持度
                - confidence: 置信度
                - lift: 提升度

        Returns:
            str: 自然语言解释
        """
        prompt = self._build_association_rule_prompt(rule)

        response = self._call_llm(prompt)

        if response.success:
            self._log_llm_call("explain_association_rule", str(rule.get('antecedent', '')), response)
            return response.content
        else:
            logger.warning(f"LLM 调用失败，使用默认解释: {response.error}")
            return self.DEFAULT_ASSOCIATION_RULE_EXPLANATION

    def _build_association_rule_prompt(self, rule: Dict[str, Any]) -> str:
        """构建关联规则解释提示"""
        return f"""请分析以下关联规则，并给出简洁的中文解释：

规则前件（条件）：{rule.get('antecedent', '未知')}
规则后件（结果）：{rule.get('consequent', '未知')}
支持度：{rule.get('support', 0):.2%}
置信度：{rule.get('confidence', 0):.2%}
提升度：{rule.get('lift', 0):.2f}

请用简洁专业的中文解释：
1. 该规则表示什么含义
2. 该规则的风险程度
3. 建议的核查方向

请用医院管理视角进行分析，不要使用法律隐喻。"""

    def _log_llm_call(self, method: str, identifier: str, response: LLMResponse):
        """记录 LLM 调用日志"""
        log_entry = {
            "method": method,
            "identifier": identifier,
            "success": response.success,
            "provider": response.provider,
            "model": response.model,
            "tokens_used": response.tokens_used,
            "duration_ms": response.duration_ms,
            "error": response.error
        }
        logger.info(f"LLM 调用日志: {log_entry}")

    def batch_explain_doctors(self, doctor_records: List[Dict[str, Any]]) -> Dict[str, str]:
        """
        批量生成医生异常解释

        Args:
            doctor_records: 医生异常记录列表

        Returns:
            Dict[str, str]: {doctor_id: explanation}
        """
        results = {}
        for record in doctor_records:
            doctor_id = record.get('doctor_id', 'unknown')
            try:
                explanation = self.explain_doctor_anomaly(record)
                results[doctor_id] = explanation
            except Exception as e:
                logger.error(f"生成医生 {doctor_id} 解释失败: {e}")
                results[doctor_id] = self.DEFAULT_DOCTOR_EXPLANATION
        return results

    def batch_explain_departments(self, dept_records: List[Dict[str, Any]]) -> Dict[str, str]:
        """
        批量生成科室风险解释

        Args:
            dept_records: 科室风险记录列表

        Returns:
            Dict[str, str]: {department_name: explanation}
        """
        results = {}
        for record in dept_records:
            dept_name = record.get('department_name', 'unknown')
            try:
                explanation = self.explain_department_risk(record)
                results[dept_name] = explanation
            except Exception as e:
                logger.error(f"生成科室 {dept_name} 解释失败: {e}")
                results[dept_name] = self.DEFAULT_DEPARTMENT_EXPLANATION
        return results

    def is_available(self) -> bool:
        """
        检查 LLM 是否可用

        Returns:
            bool: LLM 是否可用
        """
        return self._initialize() and self._client is not None


def explain_doctor(doctor_record: Dict[str, Any], config: Optional[LLMConfig] = None) -> str:
    """
    便捷函数：生成医生异常解释

    Args:
        doctor_record: 医生异常记录
        config: LLM 配置

    Returns:
        str: 自然语言解释
    """
    explainer = LLMExplainer(config)
    return explainer.explain_doctor_anomaly(doctor_record)


def explain_department(dept_record: Dict[str, Any], config: Optional[LLMConfig] = None) -> str:
    """
    便捷函数：生成科室风险解释

    Args:
        dept_record: 科室风险记录
        config: LLM 配置

    Returns:
        str: 自然语言解释
    """
    explainer = LLMExplainer(config)
    return explainer.explain_department_risk(dept_record)


def explain_rule(rule: Dict[str, Any], config: Optional[LLMConfig] = None) -> str:
    """
    便捷函数：生成关联规则解释

    Args:
        rule: 关联规则
        config: LLM 配置

    Returns:
        str: 自然语言解释
    """
    explainer = LLMExplainer(config)
    return explainer.explain_association_rule(rule)
