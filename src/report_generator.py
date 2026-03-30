"""
报告生成模块
生成 HTML 可视化报告，包含风险评分排名、跨科开药分布、关联规则图等
"""

import pandas as pd
from typing import Optional, Dict, List
from pathlib import Path
from datetime import datetime


class ReportGenerator:
    """HTML 报告生成器"""

    def __init__(self):
        """初始化报告生成器"""
        self._analysis_result: Optional[Dict] = None
        self._template_dir: Path = Path(__file__).parent.parent / "templates"

    def set_analysis_result(self, result: Dict) -> 'ReportGenerator':
        """
        设置分析结果数据

        Args:
            result: 完整分析结果字典

        Returns:
            self
        """
        self._analysis_result = result
        return self

    def generate_html_report(self, analysis_result: Optional[Dict] = None) -> str:
        """
        生成完整 HTML 报告

        Args:
            analysis_result: 分析结果字典（可选）

        Returns:
            str: HTML 报告内容
        """
        if analysis_result is not None:
            self._analysis_result = analysis_result

        if self._analysis_result is None:
            raise ValueError("请先设置分析结果 (set_analysis_result)")

        result = self._analysis_result

        # 提取各部分数据
        risk_data = result.get('risk_ranking', {})
        cross_dept_data = result.get('cross_dept_report', {})
        timing_data = result.get('timing_report', {})
        association_rules = result.get('association_rules', [])
        summary = result.get('summary', {})
        dept_risk_data = result.get('dept_risk_summary', {})

        # 生成各部分图表
        risk_chart = self.render_risk_ranking_chart(risk_data)
        cross_dept_chart = self.render_cross_dept_heatmap(cross_dept_data)
        association_chart = self.render_association_rules_graph(association_rules)
        timing_chart = self.render_timing_distribution(timing_data)

        # 生成 HTML
        html = self._generate_html(
            summary=summary,
            risk_chart=risk_chart,
            cross_dept_chart=cross_dept_chart,
            association_chart=association_chart,
            timing_chart=timing_chart,
            risk_data=risk_data,
            cross_dept_data=cross_dept_data,
            timing_data=timing_data,
            association_rules=association_rules,
            dept_risk_data=dept_risk_data
        )

        return html

    def render_risk_ranking_chart(self, risk_data: Dict) -> str:
        """
        生成风险评分排名图表

        Args:
            risk_data: 风险评分数据

        Returns:
            str: pyecharts 图表的 HTML 引用
        """
        from pyecharts.charts import Bar
        from pyecharts import options as opts

        # 获取风险排名数据
        if not risk_data or 'risk_ranking' not in risk_data:
            return "<p>暂无风险排名数据</p>"

        ranking = risk_data.get('risk_ranking', [])
        if not ranking:
            return "<p>暂无风险排名数据</p>"

        # 取前15名
        top_n = ranking[:15] if len(ranking) > 15 else ranking

        doctor_ids = [d['doctor_id'] for d in top_n]
        risk_scores = [d['risk_score'] for d in top_n]
        dept_names = [d.get('department_name', '') for d in top_n]

        # 创建标签（医生ID + 科室）
        labels = [f"{did}<br>{dept}" for did, dept in zip(doctor_ids, dept_names)]

        bar = (
            Bar()
            .add_xaxis(labels)
            .add_yaxis("风险评分", risk_scores,
                       itemstyle_opts=opts.ItemStyleOpts(
                           color=self._get_risk_color(risk_scores)
                       ))
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title="医生风险评分排名 TOP 15",
                    subtitle="分数越高风险越大"
                ),
                xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
                yaxis_opts=opts.AxisOpts(name="风险评分", min_=0, max_=100),
                tooltip_opts=opts.TooltipOpts(
                    formatter="{b}<br>风险评分: {c}"
                )
            )
            .set_series_opts(
                label_opts=opts.LabelOpts(is_show=True, position="top")
            )
        )

        return bar.render_embed()

    def render_cross_dept_heatmap(self, dept_data: Dict) -> str:
        """
        生成科室跨科开药热力图

        Args:
            dept_data: 科室跨科开药数据

        Returns:
            str: pyecharts 热力图 HTML
        """
        from pyecharts import options as opts

        if not dept_data or 'cross_dept_by_department' not in dept_data:
            return "<p>暂无跨科开药数据</p>"

        dept_list = dept_data.get('cross_dept_by_department', [])
        if not dept_list:
            return "<p>暂无跨科开药数据</p>"

        # 按开药科室和患者归属科室统计跨科开药量
        # 创建热力图数据
        cross_dept_matrix = {}

        for record in dept_list:
            order_dept = record.get('order_dept_name', '未知')
            cross_orders = record.get('cross_dept_orders', 0)
            total_orders = record.get('total_orders', 1)
            cross_orders / total_orders if total_orders > 0 else 0

            if order_dept not in cross_dept_matrix:
                cross_dept_matrix[order_dept] = {
                    'total_cross': 0,
                    'total_orders': 0
                }
            cross_dept_matrix[order_dept]['total_cross'] += cross_orders
            cross_dept_matrix[order_dept]['total_orders'] += total_orders

        # 生成科室排名
        dept_ratios = []
        for dept, stats in cross_dept_matrix.items():
            ratio = stats['total_cross'] / stats['total_orders'] if stats['total_orders'] > 0 else 0
            dept_ratios.append((dept, stats['total_cross'], ratio))

        dept_ratios.sort(key=lambda x: x[2], reverse=True)

        # 生成条形图显示跨科开药比例
        from pyecharts.charts import Bar
        depts = [d[0] for d in dept_ratios[:10]]
        ratios = [round(d[2] * 100, 1) for d in dept_ratios[:10]]
        cross_counts = [d[1] for d in dept_ratios[:10]]

        bar = (
            Bar()
            .add_xaxis(depts)
            .add_yaxis("跨科开药比例(%)", ratios,
                       itemstyle_opts=opts.ItemStyleOpts(
                           color="rgba(255, 107, 107, 0.7)"
                       ))
            .add_yaxis("跨科开药量", cross_counts,
                       itemstyle_opts=opts.ItemStyleOpts(
                           color="rgba(255, 151, 0, 0.5)"
                       ))
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title="各科室跨科开药情况",
                    subtitle="跨科开药比例 = 跨科开药量 / 总开药量"
                ),
                xaxis_opts=opts.AxisOpts(axislabel_opts=opts.LabelOpts(rotate=30)),
                yaxis_opts=opts.AxisOpts(name="比例(%) / 数量"),
                tooltip_opts=opts.TooltipOpts(
                    formatter="{b}<br>比例: {c1}%<br>跨科开药量: {c0}条"
                )
            )
        )

        return bar.render_embed()

    def render_association_rules_graph(self, rules: List[Dict]) -> str:
        """
        生成关联规则网络图

        Args:
            rules: 关联规则列表

        Returns:
            str: pyecharts 关系图 HTML
        """
        from pyecharts.charts import Graph
        from pyecharts import options as opts

        if not rules or len(rules) == 0:
            return "<p>暂无关联规则数据</p>"

        # 取前15条规则
        top_rules = rules[:15] if len(rules) > 15 else rules

        # 构建节点和边
        nodes = []
        edges = []
        seen_nodes = set()

        def add_node(node_id, name, category=0):
            if node_id not in seen_nodes:
                seen_nodes.add(node_id)
                nodes.append({
                    "name": name,
                    "symbolSize": 40,
                    "category": category,
                    "draggable": "True"
                })

        def get_category(name):
            if name.startswith("DR") and len(name) <= 10:
                return 0  # 医生
            elif "跨科" in name or "同科" in name:
                return 2 if "跨科" in name else 3
            else:
                return 1  # 药品

        for rule in top_rules:
            antecedents_str = rule.get('antecedents_str', '')
            consequents_str = rule.get('consequents_str', '')
            confidence = rule.get('confidence', 0)

            # 分割antecedents和consequents
            for ant in antecedents_str.split(', '):
                ant = ant.strip()
                if ant:
                    add_node(ant, ant, get_category(ant))

            for cons in consequents_str.split(', '):
                cons = cons.strip()
                if cons:
                    add_node(cons, cons, get_category(cons))

            # 添加边
            if antecedents_str and consequents_str:
                edges.append({
                    "source": antecedents_str.split(',')[0].strip(),
                    "target": consequents_str.split(',')[0].strip(),
                    "value": round(confidence * 100, 1)
                })

        categories = [
            {"name": "医生"},
            {"name": "药品"},
            {"name": "跨科标记"},
            {"name": "同科标记"}
        ]

        graph = (
            Graph()
            .add(
                "",
                nodes,
                edges,
                categories=categories,
                layout="force",
                linestyle_opts=opts.LineStyleOpts(curve=0.2, width=0.5, opacity=0.7),
                label_opts=opts.LabelOpts(is_show=True, position="right", font_size=10)
            )
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title="关联规则网络图",
                    subtitle="展示医生、药品与跨科开药的关联关系"
                ),
                tooltip_opts=opts.TooltipOpts(
                    formatter="{b}: {c}"
                ),
                legend_opts=opts.LegendOpts(selected_mode="single", pos_left="left")
            )
        )

        return graph.render_embed()

    def render_timing_distribution(self, timing_data: Dict) -> str:
        """
        生成发药延迟分布图

        Args:
            timing_data: 发药时间分析数据

        Returns:
            str: pyecharts 分布图 HTML
        """
        from pyecharts.charts import Pie, Bar
        from pyecharts import options as opts

        if not timing_data:
            return "<p>暂无时间分析数据</p>"

        delay_dist = timing_data.get('delay_distribution', {})
        if not delay_dist:
            return "<p>暂无时间分析数据</p>"

        # 发药延迟统计
        normal_count = delay_dist.get('normal_count', 0)
        early_count = delay_dist.get('early_count', 0)
        long_delay_count = delay_dist.get('long_delay_count', 0)
        total = normal_count + early_count + long_delay_count

        if total == 0:
            return "<p>暂无有效时间数据</p>"

        # 饼图：显示各类延迟比例
        pie_data = [
            {"value": normal_count, "name": f"正常(0-48h)\n{normal_count}条"},
            {"value": early_count, "name": f"提前发药\n{early_count}条"},
            {"value": long_delay_count, "name": f"延迟(>48h)\n{long_delay_count}条"}
        ]

        pie = (
            Pie()
            .add(
                "发药时间分类",
                pie_data,
                radius=["30%", "60%"],
                label_opts=opts.LabelOpts(
                    formatter="{b}: {c}条 ({d}%)"
                )
            )
            .set_colors(["#91cc75", "#ee6666", "#fac858"])
            .set_global_opts(
                title_opts=opts.TitleOpts(
                    title="发药时间异常分布",
                    subtitle=f"总计 {total} 条医嘱"
                ),
                legend_opts=opts.LegendOpts(pos_left="left", orient="vertical")
            )
        )

        # 百分位数统计
        percentiles = delay_dist.get('delay_percentiles', {})
        if percentiles:
            p_data = [
                ("25%", percentiles.get('p25', 0)),
                ("50%", percentiles.get('p50', 0)),
                ("75%", percentiles.get('p75', 0)),
                ("90%", percentiles.get('p90', 0)),
                ("95%", percentiles.get('p95', 0)),
                ("99%", percentiles.get('p99', 0))
            ]

            bar = (
                Bar()
                .add_xaxis([p[0] for p in p_data])
                .add_yaxis("延迟小时数", [p[1] for p in p_data],
                          itemstyle_opts=opts.ItemStyleOpts(color="#5470c6"))
                .set_global_opts(
                    title_opts=opts.TitleOpts(
                        title="发药延迟百分位数",
                        subtitle=f"均值: {delay_dist.get('mean_delay', 0)}h, 中位数: {delay_dist.get('median_delay', 0)}h"
                    ),
                    xaxis_opts=opts.AxisOpts(name="百分位"),
                    yaxis_opts=opts.AxisOpts(name="延迟小时数")
                )
            )
            return pie.render_embed() + "<br>" + bar.render_embed()

        return pie.render_embed()

    def _get_risk_color(self, scores: List[float]) -> List[str]:
        """
        根据风险评分获取颜色

        Args:
            scores: 风险评分列表

        Returns:
            List[str]: 颜色列表
        """
        colors = []
        for score in scores:
            if score >= 80:
                colors.append("#d73027")  # 红色 - 极高风险
            elif score >= 60:
                colors.append("#fc8d59")  # 橙色 - 高风险
            elif score >= 40:
                colors.append("#fee090")  # 黄色 - 中等风险
            elif score >= 20:
                colors.append("#91cf60")  # 浅绿色 - 低风险
            else:
                colors.append("#1a9850")  # 绿色 - 正常
        return colors

    def _generate_html(
        self,
        summary: Dict,
        risk_chart: str,
        cross_dept_chart: str,
        association_chart: str,
        timing_chart: str,
        risk_data: Dict,
        cross_dept_data: Dict,
        timing_data: Dict,
        association_rules: List,
        dept_risk_data: Dict = None
    ) -> str:
        """
        生成完整 HTML 页面

        Returns:
            str: HTML 内容
        """
        # 提取摘要信息
        total_orders = summary.get('total_orders', 0)
        total_doctors = summary.get('total_doctors', 0)
        total_patients = summary.get('total_patients', 0)
        total_departments = summary.get('total_departments', 0)
        high_risk_count = summary.get('high_risk_doctor_count', 0)

        # 风险分布统计
        risk_dist = risk_data.get('risk_distribution', {})
        risk_levels = ['极高风险', '高风险', '中等风险', '低风险', '正常']
        {level: risk_dist.get(f'{level}_count', 0) for level in risk_levels}

        # 跨科统计
        cross_dept_summary = cross_dept_data.get('cross_dept_summary', {})
        total_cross_dept = cross_dept_summary.get('total_cross_dept_orders', 0)
        cross_dept_ratio = cross_dept_summary.get('cross_dept_ratio', 0)

        # 时间异常统计
        timing_summary = timing_data.get('delay_distribution', {})
        early_count = timing_summary.get('early_count', 0)
        long_delay_count = timing_summary.get('long_delay_count', 0)

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>科室代开药品异常检测报告</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f5f7fa;
            color: #333;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            border-radius: 12px;
            margin-bottom: 30px;
            box-shadow: 0 10px 30px rgba(102, 126, 234, 0.3);
        }}
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        .header .subtitle {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        .header .generate-time {{
            margin-top: 15px;
            font-size: 0.9em;
            opacity: 0.8;
        }}
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .summary-card {{
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .summary-card:hover {{
            transform: translateY(-3px);
            box-shadow: 0 6px 20px rgba(0,0,0,0.12);
        }}
        .summary-card .label {{
            font-size: 0.9em;
            color: #888;
            margin-bottom: 8px;
        }}
        .summary-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: #333;
        }}
        .summary-card.warning .value {{
            color: #d73027;
        }}
        .summary-card.danger .value {{
            color: #fc8d59;
        }}
        .section {{
            background: white;
            border-radius: 12px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
        }}
        .section h2 {{
            font-size: 1.5em;
            color: #333;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }}
        .chart-container {{
            min-height: 400px;
            margin: 20px 0;
        }}
        .risk-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }}
        .risk-table th, .risk-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}
        .risk-table th {{
            background-color: #f8f9fa;
            font-weight: 600;
            color: #555;
        }}
        .risk-table tr:hover {{
            background-color: #f8f9fa;
        }}
        .risk-level {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: 500;
        }}
        .risk-level.critical {{
            background-color: #d73027;
            color: white;
        }}
        .risk-level.high {{
            background-color: #fc8d59;
            color: white;
        }}
        .risk-level.medium {{
            background-color: #fee090;
            color: #333;
        }}
        .risk-level.low {{
            background-color: #91cf60;
            color: white;
        }}
        .risk-level.normal {{
            background-color: #1a9850;
            color: white;
        }}
        .nav-tabs {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}
        .nav-tab {{
            padding: 10px 20px;
            background: #f0f0f0;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.95em;
            transition: all 0.2s;
        }}
        .nav-tab:hover {{
            background: #e0e0e0;
        }}
        .nav-tab.active {{
            background: #667eea;
            color: white;
        }}
        .tab-content {{
            display: none;
        }}
        .tab-content.active {{
            display: block;
        }}
        .alert-box {{
            background: #fff3cd;
            border: 1px solid #ffc107;
            border-radius: 8px;
            padding: 15px 20px;
            margin-bottom: 20px;
        }}
        .alert-box.danger {{
            background: #f8d7da;
            border-color: #f5c2c7;
        }}
        .legend {{
            display: flex;
            gap: 20px;
            flex-wrap: wrap;
            margin-top: 15px;
            font-size: 0.9em;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 6px;
        }}
        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
        }}
        .footer {{
            text-align: center;
            padding: 30px;
            color: #888;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>科室代开药品异常检测报告</h1>
            <div class="subtitle">基于 HIS 医嘱数据的跨科室开药异常分析</div>
            <div class="generate-time">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>

        <div class="summary-cards">
            <div class="summary-card">
                <div class="label">总医嘱数</div>
                <div class="value">{total_orders:,}</div>
            </div>
            <div class="summary-card">
                <div class="label">涉及医生</div>
                <div class="value">{total_doctors}</div>
            </div>
            <div class="summary-card">
                <div class="label">涉及患者</div>
                <div class="value">{total_patients:,}</div>
            </div>
            <div class="summary-card">
                <div class="label">涉及科室</div>
                <div class="value">{total_departments}</div>
            </div>
            <div class="summary-card warning">
                <div class="label">高风险医生</div>
                <div class="value">{high_risk_count}</div>
            </div>
        </div>

        <div class="section">
            <h2>风险等级分布</h2>
            <div class="legend">
                <div class="legend-item">
                    <div class="legend-color" style="background-color: #d73027;"></div>
                    <span>极高风险 (≥80分)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background-color: #fc8d59;"></div>
                    <span>高风险 (60-79分)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background-color: #fee090;"></div>
                    <span>中等风险 (40-59分)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background-color: #91cf60;"></div>
                    <span>低风险 (20-39分)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background-color: #1a9850;"></div>
                    <span>正常 (&lt;20分)</span>
                </div>
            </div>
        </div>

        <div class="section">
            <h2>风险评分排名</h2>
            <div class="chart-container">
                {risk_chart}
            </div>
        </div>

        <div class="section">
            <h2>跨科开药分析</h2>
            <div class="summary-cards">
                <div class="summary-card">
                    <div class="label">跨科开药总数</div>
                    <div class="value">{total_cross_dept:,}</div>
                </div>
                <div class="summary-card warning">
                    <div class="label">跨科开药比例</div>
                    <div class="value">{cross_dept_ratio:.1%}</div>
                </div>
            </div>
            <div class="chart-container">
                {cross_dept_chart}
            </div>
        </div>

        <div class="section">
            <h2>发药时间异常</h2>
            <div class="summary-cards">
                <div class="summary-card danger">
                    <div class="label">提前发药</div>
                    <div class="value">{early_count}</div>
                </div>
                <div class="summary-card danger">
                    <div class="label">延迟发药(&gt;48h)</div>
                    <div class="value">{long_delay_count}</div>
                </div>
            </div>
            <div class="chart-container">
                {timing_chart}
            </div>
        </div>

        <div class="section">
            <h2>关联规则分析</h2>
            <div class="chart-container">
                {association_chart}
            </div>
        </div>

        <div class="section">
            <h2>高风险医生详情</h2>
            {self._generate_risk_table(risk_data)}
        </div>

        <div class="section">
            <h2>科室风险排名</h2>
            <p style="color: #888; margin-bottom: 15px;">点击科室名称查看详细报告</p>
            {self._generate_department_table(dept_risk_data)}
        </div>

        <div class="footer">
            <p>本报告由科室代开药品异常检测器自动生成</p>
            <p>仅供内部核查使用，请勿对外传播</p>
        </div>
    </div>
</body>
</html>"""

        return html

    def _generate_risk_table(self, risk_data: Dict) -> str:
        """
        生成风险医生详情表格

        Returns:
            str: HTML 表格
        """
        ranking = risk_data.get('risk_ranking', [])

        if not ranking:
            return "<p>暂无风险医生数据</p>"

        # 只显示前20名
        top_risk = ranking[:20]

        rows = []
        for doctor in top_risk:
            doctor_id = doctor.get('doctor_id', '')
            dept = doctor.get('department_name', '')
            risk_score = doctor.get('risk_score', 0)
            risk_level = doctor.get('risk_level', '正常')
            cross_dept = doctor.get('cross_dept_index', 0)

            level_class = 'critical' if risk_score >= 80 else \
                         'high' if risk_score >= 60 else \
                         'medium' if risk_score >= 40 else \
                         'low' if risk_score >= 20 else 'normal'

            # 生成医生详情页链接
            doctor_link = f"doctor_detail_{doctor_id}.html"

            rows.append(f"""
                <tr>
                    <td><a href="{doctor_link}" target="_blank">{doctor_id}</a></td>
                    <td>{dept}</td>
                    <td>{risk_score:.1f}</td>
                    <td><span class="risk-level {level_class}">{risk_level}</span></td>
                    <td>{cross_dept:.1%}</td>
                </tr>
            """)

        return f"""
            <table class="risk-table">
                <thead>
                    <tr>
                        <th>医生工号</th>
                        <th>科室</th>
                        <th>风险评分</th>
                        <th>风险等级</th>
                        <th>跨科开药指数</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows)}
                </tbody>
            </table>
        """

    def _generate_department_table(self, dept_risk_data) -> str:
        """
        生成科室风险排名表格（带链接到详情页）

        Args:
            dept_risk_data: 科室风险汇总数据 (DataFrame 或 dict)

        Returns:
            str: HTML 表格
        """
        import pandas as pd

        if dept_risk_data is None:
            return "<p>暂无科室风险数据</p>"

        if isinstance(dept_risk_data, pd.DataFrame):
            if len(dept_risk_data) == 0:
                return "<p>暂无科室风险数据</p>"
            dept_list = dept_risk_data.to_dict('records')
        elif isinstance(dept_risk_data, dict):
            dept_list = dept_risk_data.get('dept_risk_summary', [])
            if not dept_list:
                return "<p>暂无科室风险数据</p>"
        else:
            return "<p>暂无科室风险数据</p>"

        rows = []
        for i, dept in enumerate(dept_list[:20], 1):
            dept_name = dept.get('department_name', '')
            dept_score = dept.get('dept_risk_score', 0)
            doctor_count = dept.get('doctor_count', 0)
            high_risk = dept.get('high_risk_doctor_count', 0)
            avg_risk = dept.get('avg_risk_score', 0)
            total_orders = dept.get('total_orders', 0)
            cross_dept_ratio = dept.get('cross_dept_ratio', 0)

            if dept_score >= 80:
                level_class = 'critical'
                level_text = '极高风险'
            elif dept_score >= 60:
                level_class = 'high'
                level_text = '高风险'
            elif dept_score >= 40:
                level_class = 'medium'
                level_text = '中等风险'
            elif dept_score >= 20:
                level_class = 'low'
                level_text = '低风险'
            else:
                level_class = 'normal'
                level_text = '正常'

            # 生成科室详情页链接
            dept_link = f"department_detail_{dept_name}.html"

            rows.append(f"""
                <tr>
                    <td>{i}</td>
                    <td><a href="{dept_link}" target="_blank">{dept_name}</a></td>
                    <td>{doctor_count}</td>
                    <td>{high_risk}</td>
                    <td>{avg_risk:.1f}</td>
                    <td>{total_orders:,}</td>
                    <td>{cross_dept_ratio:.1%}</td>
                    <td>{dept_score:.1f}</td>
                    <td><span class="risk-level {level_class}">{level_text}</span></td>
                </tr>
            """)

        if not rows:
            return "<p>暂无科室风险数据</p>"

        return f"""
            <table class="risk-table">
                <thead>
                    <tr>
                        <th>排名</th>
                        <th>科室名称</th>
                        <th>医生数</th>
                        <th>高风险医生</th>
                        <th>平均风险</th>
                        <th>总开药量</th>
                        <th>跨科比例</th>
                        <th>科室评分</th>
                        <th>风险等级</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(rows)}
                </tbody>
            </table>
        """

    def save_report(self, html_content: str, output_path: str) -> str:
        """
        保存 HTML 报告到文件

        Args:
            html_content: HTML 内容
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(output_path)

    def generate_department_detail_report(
        self,
        department_name: str,
        analysis_result: Dict
    ) -> str:
        """
        生成科室维度详细风险报告

        Args:
            department_name: 科室名称
            analysis_result: 完整分析结果字典

        Returns:
            str: HTML 报告内容
        """

        if analysis_result is not None:
            self._analysis_result = analysis_result

        if self._analysis_result is None:
            raise ValueError("请先设置分析结果 (set_analysis_result)")

        result = self._analysis_result

        # 提取各部分数据
        risk_data = result.get('risk_ranking', {})
        dept_risk_data = result.get('dept_risk_summary', pd.DataFrame())
        cross_dept_data = result.get('cross_dept_report', {})
        timing_data = result.get('timing_report', {})
        result.get('association_rules', [])
        orders = result.get('orders')

        # 获取本科室数据
        dept_doctors = []
        if risk_data and 'risk_ranking' in risk_data:
            dept_doctors = [
                d for d in risk_data['risk_ranking']
                if d.get('department_name') == department_name
            ]
        dept_doctors.sort(key=lambda x: x.get('risk_score', 0), reverse=True)

        # 科室基本信息
        doctor_count = len(dept_doctors)
        high_risk_count = len([d for d in dept_doctors if d.get('risk_score', 0) >= 60])
        medium_risk_count = len([d for d in dept_doctors if 40 <= d.get('risk_score', 0) < 60])

        # 计算本科室统计数据
        total_orders = sum(d.get('total_orders', 0) for d in dept_doctors) if dept_doctors else 0
        total_cross_dept = sum(
            int(d.get('total_orders', 0) * d.get('cross_dept_index', 0))
            for d in dept_doctors
        ) if dept_doctors else 0

        # 获取科室风险评分
        if isinstance(dept_risk_data, pd.DataFrame) and len(dept_risk_data) > 0:
            dept_row = dept_risk_data[dept_risk_data['department_name'] == department_name]
            if len(dept_row) > 0:
                dept_risk_score = dept_row.iloc[0].get('dept_risk_score', 0)
                dept_row.iloc[0].get('avg_risk_score', 0)
            else:
                dept_risk_score = 0
        else:
            dept_risk_score = 0

        # 风险等级样式
        if dept_risk_score >= 80:
            dept_risk_class = 'danger'
        elif dept_risk_score >= 60:
            dept_risk_class = 'warning'
        elif dept_risk_score >= 40:
            dept_risk_class = 'medium'
        else:
            dept_risk_class = 'success'

        # 生成医生排名表格行
        doctor_rows = []
        for i, doctor in enumerate(dept_doctors[:20], 1):
            risk_score = doctor.get('risk_score', 0)
            if risk_score >= 80:
                level_class = 'critical'
                level_text = '极高风险'
            elif risk_score >= 60:
                level_class = 'high'
                level_text = '高风险'
            elif risk_score >= 40:
                level_class = 'medium'
                level_text = '中等风险'
            elif risk_score >= 20:
                level_class = 'low'
                level_text = '低风险'
            else:
                level_class = 'normal'
                level_text = '正常'

            doctor_rows.append(f"""
                <tr>
                    <td>{i}</td>
                    <td>{doctor.get('doctor_id', '')}</td>
                    <td>{doctor.get('total_orders', 0)}</td>
                    <td>{doctor.get('cross_dept_index', 0):.2%}</td>
                    <td>{doctor.get('timing_score', 0):.1f}</td>
                    <td>{doctor.get('association_score', 0):.1f}</td>
                    <td>{risk_score:.1f}</td>
                    <td><span class="risk-level {level_class}">{level_text}</span></td>
                </tr>
            """)

        # 计算各风险因素贡献
        if dept_doctors:
            total_cross = sum(d.get('cross_dept_score', 0) for d in dept_doctors)
            total_timing = sum(d.get('timing_score', 0) for d in dept_doctors)
            total_assoc = sum(d.get('association_score', 0) for d in dept_doctors)
        else:
            total_cross = total_timing = total_assoc = 0

        # 跨科开药对比数据
        avg_cross_index = 0
        avg_cross_patient_ratio = 0
        avg_cross_drug_ratio = 0
        dept_cross_index = 0
        dept_cross_patient_ratio = 0
        dept_cross_drug_ratio = 0

        if isinstance(dept_risk_data, pd.DataFrame) and len(dept_risk_data) > 0:
            all_avg = dept_risk_data.mean()
            avg_risk = all_avg.get('avg_risk_score', 0)
            avg_cross = all_avg.get('avg_cross_index', 0) if 'avg_cross_index' in all_avg else 0
            avg_timing = all_avg.get('avg_timing_score', 0) if 'avg_timing_score' in all_avg else 0
            avg_assoc = all_avg.get('avg_association_score', 0) if 'avg_association_score' in all_avg else 0
            avg_order_ratio = 0

            if dept_risk_data['total_orders'].sum() > 0:
                avg_order_ratio = dept_risk_data['total_orders'].mean() / dept_risk_data['total_orders'].max()
        else:
            avg_risk = avg_timing = avg_cross = avg_assoc = avg_order_ratio = 0

        if total_orders > 0:
            dept_cross_index = total_cross_dept / total_orders
            dept_cross_patient_ratio = dept_cross_index * 0.8
            dept_cross_drug_ratio = dept_cross_index * 0.6
            avg_cross_index = avg_cross if avg_cross else 0.1
            avg_cross_patient_ratio = avg_cross_index * 0.8
            avg_cross_drug_ratio = avg_cross_index * 0.6

        # 雷达图数据
        dept_timing_val = min(total_timing / max(doctor_count, 1) / 100, 1) * 100 if doctor_count > 0 else 0
        dept_assoc_val = total_assoc / max(doctor_count, 1) / 100 if doctor_count > 0 else 0
        dept_order_ratio = (total_orders / 1000) if total_orders > 0 else 0

        avg_timing = 30
        avg_assoc = 0.3
        avg_cross = avg_cross_index if avg_cross_index > 0 else 0.1

        # 科室对比表
        comparison_rows = []
        if isinstance(dept_risk_data, pd.DataFrame) and len(dept_risk_data) > 0:
            top_depts = dept_risk_data.head(10)
            for _, row in top_depts.iterrows():
                is_highlight = row['department_name'] == department_name
                cls = 'class="highlight-row"' if is_highlight else ''
                comparison_rows.append(f"""
                    <tr {cls}>
                        <td>{row['department_name']}</td>
                        <td>{row.get('dept_risk_score', 0):.1f}</td>
                        <td>{row.get('avg_cross_index', 0):.2%}</td>
                        <td>{row.get('avg_timing_score', 0):.1f}</td>
                        <td>{row.get('avg_association_score', 0):.1f}</td>
                    </tr>
                """)
        else:
            comparison_rows = '<tr><td colspan="5">暂无数据</td></tr>'

        # TOP 异常药品
        drug_rows = []
        if orders is not None and len(orders) > 0:
            dept_orders = orders[orders['department_name'] == department_name] if 'department_name' in orders.columns else pd.DataFrame()
            if len(dept_orders) > 0:
                drug_stats = dept_orders.groupby('drug_name').agg(
                    freq=('drug_name', 'count'),
                    cross_count=('is_cross_dept', 'sum') if 'is_cross_dept' in dept_orders.columns else 0,
                    doctor_count=('doctor_id', 'nunique')
                ).reset_index()
                drug_stats = drug_stats.sort_values('freq', ascending=False).head(10)
                for i, (_, row) in enumerate(drug_stats.iterrows(), 1):
                    cross_ratio = row['cross_count'] / row['freq'] if row['freq'] > 0 else 0
                    if cross_ratio > 0.5:
                        drug_level = 'critical'
                    elif cross_ratio > 0.3:
                        drug_level = 'high'
                    elif cross_ratio > 0.1:
                        drug_level = 'medium'
                    else:
                        drug_level = 'low'
                    drug_rows.append(f"""
                        <tr>
                            <td>{i}</td>
                            <td>{row['drug_name']}</td>
                            <td>{row['freq']}</td>
                            <td>{int(row['cross_count'])}</td>
                            <td>{row['doctor_count']}</td>
                            <td><span class="risk-level {drug_level}">{cross_ratio:.1%}</span></td>
                        </tr>
                    """)
        if not drug_rows:
            drug_rows = '<tr><td colspan="6">暂无数据</td></tr>'

        # 异常时间线
        timeline_items = []
        if timing_data and 'early_dispense' in timing_data:
            early_list = timing_data['early_dispense'].get('by_doctor', [])[:5]
            for item in early_list:
                if item.get('department_name') == department_name:
                    timeline_items.append(f"""
                        <div class="timeline-item anomaly">
                            <div class="time">{item.get('doctor_id', '')}</div>
                            <div class="event">提前发药异常</div>
                            <div class="event-detail">提前次数: {item.get('early_order_count', 0)}, 平均提前: {item.get('avg_early_hours', 0):.1f}小时</div>
                        </div>
                    """)
        if not timeline_items:
            timeline_items.append("""
                <div class="timeline-item">
                    <div class="event">暂无明显异常时间线</div>
                </div>
            """)

        # 跨科开药明细
        cross_dept_items = []
        if cross_dept_data and 'cross_dept_by_department' in cross_dept_data:
            dept_cross_list = [
                d for d in cross_dept_data['cross_dept_by_department']
                if d.get('order_dept_name') == department_name
            ][:10]
            for item in dept_cross_list:
                cross_dept_items.append(f"""
                    <div class="anomaly-item">
                        <div class="anomaly-header">
                            <span class="anomaly-type">患者: {item.get('patient_id', '')}</span>
                            <span class="anomaly-time">开药科室: {item.get('order_dept_name', '')}</span>
                        </div>
                        <div class="anomaly-detail">
                            药品: {item.get('drug_name', '')} | 医生: {item.get('doctor_id', '')}
                        </div>
                    </div>
                """)
        if not cross_dept_items:
            cross_dept_items.append("""
                <div class="anomaly-item">
                    <div class="anomaly-detail">暂无跨科开药明细</div>
                </div>
            """)

        # 渲染模板
        template_path = self._template_dir / "department_detail.html"
        if template_path.exists():
            with open(template_path, 'r', encoding='utf-8') as f:
                template = f.read()
        else:
            # 如果模板不存在，使用内置 HTML
            template = self._get_department_detail_html_fallback()

        # 替换占位符
        html = template.replace('{dept_name}', department_name)
        html = html.replace('{dept_risk_class}', dept_risk_class)
        html = html.replace('{dept_risk_score}', f'{dept_risk_score:.1f}')
        html = html.replace('{doctor_count}', str(doctor_count))
        html = html.replace('{high_risk_count}', str(high_risk_count))
        html = html.replace('{medium_risk_count}', str(medium_risk_count))
        html = html.replace('{total_orders}', str(total_orders))
        html = html.replace('{cross_dept_orders}', str(total_cross_dept))
        html = html.replace('{doctor_rows}', ''.join(doctor_rows) if doctor_rows else '<tr><td colspan="8">暂无数据</td></tr>')

        # 风险因素分布
        html = html.replace('{cross_dept_score}', str(int(total_cross)))
        html = html.replace('{timing_score}', str(int(total_timing)))
        html = html.replace('{assoc_score}', str(int(total_assoc)))

        # 对比图数据
        html = html.replace('{dept_cross_index}', f'{dept_cross_index:.4f}')
        html = html.replace('{dept_cross_patient_ratio}', f'{dept_cross_patient_ratio:.4f}')
        html = html.replace('{dept_cross_drug_ratio}', f'{dept_cross_drug_ratio:.4f}')
        html = html.replace('{avg_cross_index}', f'{avg_cross_index:.4f}')
        html = html.replace('{avg_cross_patient_ratio}', f'{avg_cross_patient_ratio:.4f}')
        html = html.replace('{avg_cross_drug_ratio}', f'{avg_cross_drug_ratio:.4f}')

        # 雷达图数据
        html = html.replace('{dept_timing_val}', f'{dept_timing_val:.1f}')
        html = html.replace('{dept_assoc_val}', f'{dept_assoc_val:.4f}')
        html = html.replace('{dept_order_ratio}', f'{dept_order_ratio:.4f}')
        html = html.replace('{avg_risk}', f'{avg_risk:.1f}')
        html = html.replace('{avg_cross}', f'{avg_cross:.4f}')
        html = html.replace('{avg_timing}', f'{avg_timing:.1f}')
        html = html.replace('{avg_assoc}', f'{avg_assoc:.4f}')
        html = html.replace('{avg_order_ratio}', f'{avg_order_ratio:.4f}')

        html = html.replace('{comparison_rows}', ''.join(comparison_rows) if comparison_rows else '<tr><td colspan="5">暂无数据</td></tr>')
        html = html.replace('{drug_rows}', ''.join(drug_rows) if drug_rows else '<tr><td colspan="6">暂无数据</td></tr>')
        html = html.replace('{timeline_items}', ''.join(timeline_items) if timeline_items else '<div>暂无数据</div>')
        html = html.replace('{cross_dept_items}', ''.join(cross_dept_items) if cross_dept_items else '<div>暂无数据</div>')

        return html

    def _get_department_detail_html_fallback(self) -> str:
        """
        获取科室详情页面的 fallback HTML（当模板文件不存在时使用）

        Returns:
            str: HTML 内容
        """
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>科室风险报告详情 - {dept_name}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
</head>
<body>
    <div class="container">
        <h1>{dept_name} - 科室风险报告详情</h1>
        <p>风险评分: {dept_risk_score}</p>
        <p>医生数量: {doctor_count}</p>
        <p>高风险医生: {high_risk_count}</p>
    </div>
</body>
</html>"""

    def generate_doctor_detail_report(
        self,
        doctor_id: str,
        analysis_result: Dict
    ) -> str:
        """
        生成医生维度详细风险报告

        Args:
            doctor_id: 医生工号
            analysis_result: 完整分析结果字典

        Returns:
            str: HTML 报告内容
        """
        import pandas as pd

        if analysis_result is not None:
            self._analysis_result = analysis_result

        if self._analysis_result is None:
            raise ValueError("请先设置分析结果 (set_analysis_result)")

        result = self._analysis_result

        # 提取各部分数据
        risk_data = result.get('risk_ranking', {})
        result.get('dept_risk_summary', pd.DataFrame())
        result.get('cross_dept_report', {})
        timing_data = result.get('timing_report', {})
        association_rules = result.get('association_rules', [])
        orders = result.get('orders')

        # 获取该医生的风险数据
        doctor_info = None
        if risk_data and 'risk_ranking' in risk_data:
            for d in risk_data['risk_ranking']:
                if d.get('doctor_id') == doctor_id:
                    doctor_info = d
                    break

        if doctor_info is None:
            return self._get_doctor_detail_html_fallback(doctor_id)

        # 基本信息
        department_name = doctor_info.get('department_name', '')
        total_orders = doctor_info.get('total_orders', 0)
        risk_score = doctor_info.get('risk_score', 0)
        risk_level = doctor_info.get('risk_level', '正常')
        cross_dept_index = doctor_info.get('cross_dept_index', 0)
        cross_dept_score = doctor_info.get('cross_dept_score', 0)
        timing_score = doctor_info.get('timing_score', 0)
        association_score = doctor_info.get('association_score', 0)

        # 计算跨科开药量
        cross_dept_orders = int(total_orders * cross_dept_index)

        # 风险等级样式
        if risk_score >= 80:
            risk_class = 'danger'
            risk_level_class = 'critical'
        elif risk_score >= 60:
            risk_class = 'warning'
            risk_level_class = 'high'
        elif risk_score >= 40:
            risk_class = 'medium'
            risk_level_class = 'medium'
        elif risk_score >= 20:
            risk_class = 'low'
            risk_level_class = 'low'
        else:
            risk_class = 'success'
            risk_level_class = 'normal'

        # 获取同科室其他医生数据
        dept_doctors = []
        dept_avg_risk = 0
        dept_avg_cross = 0
        dept_avg_timing = 0
        dept_avg_assoc = 0
        dept_avg_orders = 0
        rank_in_dept = 1
        dept_doctor_count = 1

        if risk_data and 'risk_ranking' in risk_data:
            dept_doctors = [
                d for d in risk_data['risk_ranking']
                if d.get('department_name') == department_name
            ]
            dept_doctors.sort(key=lambda x: x.get('risk_score', 0), reverse=True)
            dept_doctor_count = len(dept_doctors)

            # 计算科室平均
            if dept_doctors:
                dept_avg_risk = sum(d.get('risk_score', 0) for d in dept_doctors) / len(dept_doctors)
                dept_avg_cross = sum(d.get('cross_dept_index', 0) for d in dept_doctors) / len(dept_doctors)
                dept_avg_timing = sum(d.get('timing_score', 0) for d in dept_doctors) / len(dept_doctors)
                dept_avg_assoc = sum(d.get('association_score', 0) for d in dept_doctors) / len(dept_doctors)
                dept_avg_orders = sum(d.get('total_orders', 0) for d in dept_doctors) / len(dept_doctors)

            # 计算排名
            for i, d in enumerate(dept_doctors, 1):
                if d.get('doctor_id') == doctor_id:
                    rank_in_dept = i
                    break

        # 发药时间异常数量
        timing_anomaly_count = 0
        timing_items = []
        if timing_data and isinstance(timing_data, dict):
            timing_anomalies = timing_data.get('timing_anomalies_by_doctor', {})
            if doctor_id in timing_anomalies:
                doctor_timing = timing_anomalies[doctor_id]
                timing_anomaly_count = doctor_timing.get('early_count', 0) + doctor_timing.get('long_delay_count', 0)

                # 生成时间异常明细
                early_count = doctor_timing.get('early_count', 0)
                if early_count > 0:
                    timing_items.append(f"""
                        <div class="anomaly-item early">
                            <div class="anomaly-header">
                                <span class="anomaly-type">提前发药</span>
                                <span class="anomaly-time">共 {early_count} 条</span>
                            </div>
                            <div class="anomaly-detail">
                                平均提前: {doctor_timing.get('avg_early_hours', 0):.1f} 小时
                            </div>
                        </div>
                    """)
                long_delay = doctor_timing.get('long_delay_count', 0)
                if long_delay > 0:
                    timing_items.append(f"""
                        <div class="anomaly-item delay">
                            <div class="anomaly-header">
                                <span class="anomaly-type">延迟发药</span>
                                <span class="anomaly-time">共 {long_delay} 条</span>
                            </div>
                            <div class="anomaly-detail">
                                平均延迟: {doctor_timing.get('avg_delay_hours', 0):.1f} 小时
                            </div>
                        </div>
                    """)
        if not timing_items:
            timing_items.append("""
                <div class="anomaly-item">
                    <div class="anomaly-detail">暂无发药时间异常</div>
                </div>
            """)

        # 跨科开药明细
        cross_dept_items = []
        if orders is not None and len(orders) > 0:
            doctor_orders = orders[orders['doctor_id'] == doctor_id] if 'doctor_id' in orders.columns else pd.DataFrame()
            if 'is_cross_dept' in doctor_orders.columns:
                cross_orders = doctor_orders[doctor_orders['is_cross_dept'] is True]
                if len(cross_orders) > 0:
                    for _, row in cross_orders.head(10).iterrows():
                        patient_id = row.get('patient_id', '')
                        drug_name = row.get('drug_name', '')
                        order_dept = row.get('order_dept_name', '')
                        patient_aff = row.get('patient_affiliation', '')
                        cross_dept_items.append(f"""
                            <div class="anomaly-item">
                                <div class="anomaly-header">
                                    <span class="anomaly-type">患者: {patient_id}</span>
                                    <span class="anomaly-time">开药科室: {order_dept}</span>
                                </div>
                                <div class="anomaly-detail">
                                    药品: {drug_name} | 患者归属: {patient_aff}
                                </div>
                            </div>
                        """)
        if not cross_dept_items:
            cross_dept_items.append("""
                <div class="anomaly-item">
                    <div class="anomaly-detail">暂无跨科开药明细</div>
                </div>
            """)

        # 关联规则异常
        association_items = []
        if association_rules and len(association_rules) > 0:
            doctor_rules = []
            for rule in association_rules:
                antecedents_str = str(rule.get('antecedents_str', ''))
                consequents_str = str(rule.get('consequents_str', ''))
                if doctor_id in antecedents_str or doctor_id in consequents_str:
                    doctor_rules.append(rule)
            for rule in doctor_rules[:10]:
                confidence = rule.get('confidence', 0)
                support = rule.get('support', 0)
                antecedents = rule.get('antecedents_str', '')
                consequents = rule.get('consequents_str', '')
                association_items.append(f"""
                    <tr>
                        <td>{antecedents} → {consequents}</td>
                        <td>{confidence:.2%}</td>
                        <td>{support:.4f}</td>
                    </tr>
                """)
        if not association_items:
            association_items.append('<tr><td colspan="3">暂无关联规则异常</td></tr>')

        # 同科室高风险医生对比
        dept_doctor_rows = []
        for d in dept_doctors[:10]:
            if d.get('doctor_id') == doctor_id:
                continue
            d_risk = d.get('risk_score', 0)
            if d_risk >= 40:
                d_level = d_risk >= 80 and 'critical' or d_risk >= 60 and 'high' or d_risk >= 40 and 'medium'
                dept_doctor_rows.append(f"""
                    <tr>
                        <td>{d.get('doctor_id', '')}</td>
                        <td>{d_risk:.1f}</td>
                        <td><span class="risk-level {d_level}">{d.get('risk_level', '')}</span></td>
                        <td>{d.get('cross_dept_index', 0):.2%}</td>
                        <td>{d.get('timing_score', 0):.1f}</td>
                        <td>{d.get('association_score', 0):.1f}</td>
                    </tr>
                """)
        if not dept_doctor_rows:
            dept_doctor_rows.append('<tr><td colspan="6">暂无同科室高风险医生</td></tr>')

        # 渲染模板
        template_path = self._template_dir / "doctor_detail.html"
        if template_path.exists():
            with open(template_path, 'r', encoding='utf-8') as f:
                template = f.read()
        else:
            template = self._get_doctor_detail_html_fallback(doctor_id)

        # 替换占位符
        html = template.replace('{doctor_id}', doctor_id)
        html = html.replace('{department_name}', department_name)
        html = html.replace('{risk_class}', risk_class)
        html = html.replace('{risk_score}', f'{risk_score:.1f}')
        html = html.replace('{risk_level}', risk_level)
        html = html.replace('{risk_level_class}', risk_level_class)
        html = html.replace('{total_orders}', str(total_orders))
        html = html.replace('{cross_dept_index}', f'{cross_dept_index:.2%}')
        html = html.replace('{cross_dept_index_float}', f'{cross_dept_index:.4f}')
        html = html.replace('{cross_dept_orders}', str(cross_dept_orders))
        html = html.replace('{timing_anomaly_count}', str(timing_anomaly_count))
        html = html.replace('{cross_dept_score}', f'{cross_dept_score:.1f}')
        html = html.replace('{timing_score}', f'{timing_score:.1f}')
        html = html.replace('{association_score}', f'{association_score:.1f}')

        # 科室对比数据
        html = html.replace('{dept_avg_risk}', f'{dept_avg_risk:.1f}')
        html = html.replace('{dept_avg_cross}', f'{dept_avg_cross:.2%}')
        html = html.replace('{dept_avg_cross_float}', f'{dept_avg_cross:.4f}')
        html = html.replace('{dept_avg_timing}', f'{dept_avg_timing:.1f}')
        html = html.replace('{dept_avg_assoc}', f'{dept_avg_assoc:.1f}')
        html = html.replace('{dept_avg_orders}', f'{dept_avg_orders:.0f}')
        html = html.replace('{rank_in_dept}', str(rank_in_dept))
        html = html.replace('{dept_doctor_count}', str(dept_doctor_count))

        # 替换列表内容
        html = html.replace('{cross_dept_items}', ''.join(cross_dept_items))
        html = html.replace('{timing_items}', ''.join(timing_items))
        html = html.replace('{association_items}', ''.join(association_items))
        html = html.replace('{dept_doctor_rows}', ''.join(dept_doctor_rows))

        return html

    def _get_doctor_detail_html_fallback(self, doctor_id: str) -> str:
        """
        获取医生详情页面的 fallback HTML（当模板文件不存在时使用）

        Args:
            doctor_id: 医生工号

        Returns:
            str: HTML 内容
        """
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医生风险报告详情 - {doctor_id}</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
</head>
<body>
    <div class="container">
        <h1>{doctor_id} - 医生风险报告详情</h1>
        <p>风险评分: {doctor_id}</p>
        <p><a href="report.html">返回总报告</a></p>
    </div>
</body>
</html>"""
