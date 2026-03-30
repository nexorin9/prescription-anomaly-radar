"""
报告生成模块测试
"""

import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from report_generator import ReportGenerator


class TestReportGenerator:
    """测试 ReportGenerator 类"""

    @pytest.fixture
    def sample_analysis_result(self):
        """创建示例分析结果数据"""
        return {
            'summary': {
                'total_orders': 2065,
                'total_doctors': 50,
                'total_patients': 524,
                'total_departments': 10,
                'high_risk_doctor_count': 5
            },
            'risk_ranking': {
                'risk_ranking': [
                    {
                        'doctor_id': 'DR0704',
                        'department_name': '血液科',
                        'risk_score': 86.5,
                        'risk_level': '极高风险',
                        'cross_dept_index': 0.87,
                        'cross_dept_score': 34.8,
                        'timing_score': 25.0,
                        'timing_score_contrib': 7.5,
                        'association_score': 88.0,
                        'association_score_contrib': 26.4
                    },
                    {
                        'doctor_id': 'DR1003',
                        'department_name': '普外科',
                        'risk_score': 78.3,
                        'risk_level': '高风险',
                        'cross_dept_index': 0.83,
                        'cross_dept_score': 33.2,
                        'timing_score': 15.0,
                        'timing_score_contrib': 4.5,
                        'association_score': 72.0,
                        'association_score_contrib': 21.6
                    },
                    {
                        'doctor_id': 'DR0801',
                        'department_name': '肿瘤科',
                        'risk_score': 65.2,
                        'risk_level': '高风险',
                        'cross_dept_index': 0.81,
                        'cross_dept_score': 32.4,
                        'timing_score': 0.0,
                        'timing_score_contrib': 0.0,
                        'association_score': 58.0,
                        'association_score_contrib': 17.4
                    }
                ],
                'risk_distribution': {
                    '极高风险_count': 2,
                    '高风险_count': 15,
                    '中等风险_count': 20,
                    '低风险_count': 10,
                    '正常_count': 3
                }
            },
            'cross_dept_report': {
                'cross_dept_summary': {
                    'total_cross_dept_orders': 1244,
                    'cross_dept_ratio': 0.602
                },
                'cross_dept_by_department': [
                    {
                        'order_dept': 'DEPT07',
                        'order_dept_name': '血液科',
                        'cross_dept_orders': 180,
                        'cross_dept_doctors': 3,
                        'cross_dept_patients': 85,
                        'total_orders': 200,
                        'cross_dept_ratio': 0.90
                    },
                    {
                        'order_dept': 'DEPT10',
                        'order_dept_name': '普外科',
                        'cross_dept_orders': 150,
                        'cross_dept_doctors': 4,
                        'cross_dept_patients': 70,
                        'total_orders': 200,
                        'cross_dept_ratio': 0.75
                    }
                ]
            },
            'timing_report': {
                'delay_distribution': {
                    'mean_delay': 12.5,
                    'median_delay': 8.0,
                    'std_delay': 25.3,
                    'min_delay': -5.0,
                    'max_delay': 168.0,
                    'total_count': 2065,
                    'delay_percentiles': {
                        'p25': 3.0,
                        'p50': 8.0,
                        'p75': 15.0,
                        'p90': 30.0,
                        'p95': 45.0,
                        'p99': 80.0
                    },
                    'normal_count': 1900,
                    'early_count': 65,
                    'long_delay_count': 100,
                    'normal_ratio': 0.920,
                    'early_ratio': 0.031,
                    'long_delay_ratio': 0.048
                }
            },
            'association_rules': [
                {
                    'antecedents_str': 'DR0704',
                    'consequents_str': 'DRUG001, 跨科',
                    'support': 0.15,
                    'confidence': 0.87,
                    'lift': 2.5
                },
                {
                    'antecedents_str': 'DR1003',
                    'consequents_str': 'DRUG002, 跨科',
                    'support': 0.12,
                    'confidence': 0.82,
                    'lift': 2.3
                }
            ]
        }

    def test_init(self):
        """测试初始化"""
        generator = ReportGenerator()
        assert generator is not None

    def test_set_analysis_result(self, sample_analysis_result):
        """测试设置分析结果"""
        generator = ReportGenerator()
        result = generator.set_analysis_result(sample_analysis_result)
        assert result is generator  # 返回自身支持链式调用

    def test_generate_html_report(self, sample_analysis_result):
        """测试生成 HTML 报告"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        html = generator.generate_html_report()

        # 验证 HTML 内容
        assert html is not None
        assert len(html) > 0
        assert '科室代开药品异常检测报告' in html
        assert '2065' in html  # 总医嘱数
        assert 'DR0704' in html  # 高风险医生

    def test_render_risk_ranking_chart(self, sample_analysis_result):
        """测试风险评分图表渲染"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        chart_html = generator.render_risk_ranking_chart(
            sample_analysis_result['risk_ranking']
        )

        assert chart_html is not None
        assert len(chart_html) > 0

    def test_render_cross_dept_heatmap(self, sample_analysis_result):
        """测试跨科开药热力图渲染"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        chart_html = generator.render_cross_dept_heatmap(
            sample_analysis_result['cross_dept_report']
        )

        assert chart_html is not None
        assert len(chart_html) > 0

    def test_render_timing_distribution(self, sample_analysis_result):
        """测试发药延迟分布图渲染"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        chart_html = generator.render_timing_distribution(
            sample_analysis_result['timing_report']
        )

        assert chart_html is not None
        assert len(chart_html) > 0

    def test_render_association_rules_graph(self, sample_analysis_result):
        """测试关联规则图渲染"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        chart_html = generator.render_association_rules_graph(
            sample_analysis_result['association_rules']
        )

        assert chart_html is not None
        assert len(chart_html) > 0

    def test_save_report(self, sample_analysis_result, tmp_path):
        """测试报告保存"""
        generator = ReportGenerator()
        generator.set_analysis_result(sample_analysis_result)

        html = generator.generate_html_report()
        output_path = tmp_path / "test_report.html"

        saved_path = generator.save_report(html, str(output_path))

        assert Path(saved_path).exists()
        with open(saved_path, 'r', encoding='utf-8') as f:
            saved_content = f.read()
        assert '科室代开药品异常检测报告' in saved_content

    def test_empty_data_handling(self):
        """测试空数据处理"""
        generator = ReportGenerator()

        # 测试空风险数据
        chart_html = generator.render_risk_ranking_chart({})
        assert '暂无风险排名数据' in chart_html

        # 测试空跨科数据
        chart_html = generator.render_cross_dept_heatmap({})
        assert '暂无跨科开药数据' in chart_html

        # 测试空时间数据
        chart_html = generator.render_timing_distribution({})
        assert '暂无时间分析数据' in chart_html

        # 测试空关联规则
        chart_html = generator.render_association_rules_graph([])
        assert '暂无关联规则数据' in chart_html

    def test_missing_required_data(self):
        """测试缺少必需数据时的错误处理"""
        generator = ReportGenerator()

        with pytest.raises(ValueError, match="请先设置分析结果"):
            generator.generate_html_report()
