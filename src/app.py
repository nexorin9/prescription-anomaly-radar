"""
Streamlit 可视化界面
科室代开药品异常检测器 - Web 可视化分析界面
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.data_loader import DataLoader
from src.patient_affiliation import PatientAffiliation
from src.anomaly_detector import AnomalyDetector
from src.association_miner import AssociationMiner
from src.drug_timing_analyzer import DrugTimingAnalyzer
from src.risk_scorer import RiskScorer


# 页面配置
st.set_page_config(
    page_title="科室代开药品异常检测器",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 自定义样式
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1e3a5f;
        text-align: center;
        padding: 1rem;
        background: linear-gradient(90deg, #1e3a5f 0%, #2d5a87 100%);
        color: white;
        border-radius: 10px;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f8f9fa;
        padding: 1rem;
        border-radius: 8px;
        border-left: 4px solid #2d5a87;
        margin-bottom: 1rem;
    }
    .risk-high { color: #dc3545; font-weight: bold; }
    .risk-medium { color: #ffc107; font-weight: bold; }
    .risk-low { color: #28a745; font-weight: bold; }
    .stMetric { background-color: #f8f9fa; padding: 1rem; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)


def load_analysis_data(csv_path: str) -> dict:
    """
    加载并分析 HIS 医嘱数据

    Returns:
        dict: 包含所有分析结果的字典
    """
    # 数据加载
    data_loader = DataLoader()
    orders = data_loader.load_orders(csv_path)

    # 患者归属分析
    patient_affiliation = PatientAffiliation()
    patient_affiliation.fit(orders)
    affiliation_map = patient_affiliation.build_affiliation_map()

    # 跨科室开药检测
    anomaly_detector = AnomalyDetector()
    anomaly_detector.set_orders(orders)
    anomaly_detector.set_affiliation_map(affiliation_map)
    cross_dept_records = anomaly_detector.detect_cross_dept_prescriptions()
    cross_dept_index = anomaly_detector.calculate_cross_dept_index()

    # 关联规则挖掘
    association_miner = AssociationMiner()
    association_miner.set_orders(orders)
    association_miner.set_affiliation_map(affiliation_map)
    try:
        top_rules = association_miner.get_top_anomalous_rules(n=20)
    except Exception:
        top_rules = pd.DataFrame()

    # 发药时间异常检测
    timing_analyzer = DrugTimingAnalyzer()
    timing_analyzer.set_orders(orders)
    timing_report = timing_analyzer.get_timing_report()
    timing_anomalies = timing_report.get('timing_anomalies_by_doctor', {})

    # 转换关联规则异常为医生维度
    association_anomalies = {}
    if len(top_rules) > 0:
        for _, rule in top_rules.iterrows():
            antecedents_str = rule.get('antecedents_str', '')
            if 'DR' in antecedents_str:
                doctor_id = antecedents_str.split(',')[0].strip()
                confidence = rule.get('confidence', 0)
                if doctor_id in association_anomalies:
                    association_anomalies[doctor_id] = max(association_anomalies[doctor_id], confidence)
                else:
                    association_anomalies[doctor_id] = confidence

    # 风险评分
    risk_scorer = RiskScorer()
    risk_scorer.set_orders(orders)
    risk_scorer.set_cross_dept_index(cross_dept_index)
    risk_scorer.set_timing_anomalies(timing_anomalies)
    risk_scorer.set_association_anomalies(association_anomalies)
    risk_scores = risk_scorer.calculate_all_risk_scores()

    return {
        'orders': orders,
        'data_loader': data_loader,
        'patient_affiliation': patient_affiliation,
        'affiliation_map': affiliation_map,
        'anomaly_detector': anomaly_detector,
        'cross_dept_records': cross_dept_records,
        'cross_dept_index': cross_dept_index,
        'association_miner': association_miner,
        'top_rules': top_rules,
        'timing_analyzer': timing_analyzer,
        'timing_report': timing_report,
        'timing_anomalies': timing_anomalies,
        'risk_scorer': risk_scorer,
        'risk_scores': risk_scores,
        'summary': data_loader.get_summary()
    }


def get_risk_level_color(level: str) -> str:
    """获取风险等级对应的颜色"""
    colors = {
        '极高风险': '#dc3545',
        '高风险': '#fd7e14',
        '中等风险': '#ffc107',
        '低风险': '#20c997',
        '正常': '#28a745'
    }
    return colors.get(level, '#6c757d')


def render_sidebar():
    """渲染侧边栏配置"""
    st.sidebar.header("⚙️ 分析配置")

    # 风险阈值配置
    st.sidebar.subheader("🎯 风险阈值")
    risk_threshold = st.sidebar.slider(
        "高风险阈值",
        min_value=0,
        max_value=100,
        value=60,
        help="风险评分高于此值的医生将被标记为高风险"
    )

    cross_dept_threshold = st.sidebar.slider(
        "跨科开药阈值",
        min_value=0.0,
        max_value=1.0,
        value=0.3,
        step=0.05,
        help="跨科开药指数高于此值的医生将被标记为异常"
    )

    # 权重配置
    st.sidebar.subheader("⚖️ 评分权重")
    weight_cross_dept = st.sidebar.slider(
        "跨科开药权重",
        min_value=0.0,
        max_value=1.0,
        value=0.4,
        step=0.05
    )
    weight_timing = st.sidebar.slider(
        "时间异常权重",
        min_value=0.0,
        max_value=1.0,
        value=0.3,
        step=0.05
    )
    weight_association = st.sidebar.slider(
        "关联规则权重",
        min_value=0.0,
        max_value=1.0,
        value=0.3,
        step=0.05
    )

    # 验证权重之和
    total_weight = weight_cross_dept + weight_timing + weight_association
    if abs(total_weight - 1.0) > 0.01:
        st.sidebar.error(f"权重之和必须为1，当前为{total_weight:.2f}")

    # 显示设置
    st.sidebar.subheader("📊 显示设置")
    top_n = st.sidebar.slider(
        "显示 TOP N",
        min_value=5,
        max_value=50,
        value=10,
        help="在排名图表中显示前 N 名"
    )

    return {
        'risk_threshold': risk_threshold,
        'cross_dept_threshold': cross_dept_threshold,
        'weight_cross_dept': weight_cross_dept,
        'weight_timing': weight_timing,
        'weight_association': weight_association,
        'top_n': top_n
    }


def render_summary_cards(summary: dict, risk_scores: pd.DataFrame):
    """渲染数据摘要卡片"""
    st.subheader("📋 数据概览")

    col1, col2, col3, col4, col5 = st.columns(5)

    with col1:
        st.metric("总医嘱数", f"{summary['total_orders']:,}")
    with col2:
        st.metric("医生数", f"{summary['total_doctors']}")
    with col3:
        st.metric("患者数", f"{summary['total_patients']}")
    with col4:
        st.metric("科室数", f"{summary['total_departments']}")
    with col5:
        st.metric("药品数", f"{summary['total_drugs']}")

    # 风险分布统计
    st.subheader("🚨 风险分布")
    risk_dist = risk_scores['risk_level'].value_counts()

    col1, col2, col3, col4, col5 = st.columns(5)
    levels = ['极高风险', '高风险', '中等风险', '低风险', '正常']
    for i, level in enumerate(levels):
        count = risk_dist.get(level, 0)
        with [col1, col2, col3, col4, col5][i]:
            color = get_risk_level_color(level)
            st.markdown(f"""
                <div class="metric-card" style="border-left-color: {color};">
                    <h4 style="color: {color};">{level}</h4>
                    <h2>{count}</h2>
                    <p>占比 {count/len(risk_scores)*100:.1f}%</p>
                </div>
            """, unsafe_allow_html=True)


def render_risk_ranking(risk_scores: pd.DataFrame, top_n: int):
    """渲染风险评分排名图表"""
    st.subheader(f"🔝 风险评分 TOP {top_n}")

    top_risk = risk_scores.head(top_n).copy()

    # 创建颜色映射
    [get_risk_level_color(level) for level in top_risk['risk_level']]

    fig = px.bar(
        top_risk,
        x='risk_score',
        y='doctor_id',
        orientation='h',
        color='risk_level',
        color_discrete_map={
            '极高风险': '#dc3545',
            '高风险': '#fd7e14',
            '中等风险': '#ffc107',
            '低风险': '#20c997',
            '正常': '#28a745'
        },
        title=f"风险评分排名 (TOP {top_n})"
    )

    fig.update_layout(
        yaxis_title="医生工号",
        xaxis_title="风险评分",
        height=400 + top_n * 20,
        showlegend=True,
        legend_title="风险等级"
    )

    fig.update_traces(texttemplate='%{x:.1f}', textposition='outside')

    st.plotly_chart(fig, use_container_width=True)

    # 详细表格
    st.subheader("📝 高风险医生详情")

    display_cols = ['doctor_id', 'department_name', 'total_orders', 'risk_score', 'risk_level',
                    'cross_dept_index', 'timing_score', 'association_score']
    display_df = top_risk[display_cols].copy()
    display_df['risk_score'] = display_df['risk_score'].round(2)
    display_df['cross_dept_index'] = display_df['cross_dept_index'].round(4)
    display_df['timing_score'] = display_df['timing_score'].round(2)
    display_df['association_score'] = display_df['association_score'].round(2)

    st.dataframe(display_df, use_container_width=True, hide_index=True)


def render_risk_distribution(risk_scores: pd.DataFrame):
    """渲染风险评分分布图"""
    st.subheader("📊 风险评分分布")

    col1, col2 = st.columns(2)

    with col1:
        # 分布直方图
        fig_hist = px.histogram(
            risk_scores,
            x='risk_score',
            nbins=20,
            title="风险评分分布",
            color_discrete_sequence=['#2d5a87']
        )
        fig_hist.update_layout(
            xaxis_title="风险评分",
            yaxis_title="医生数量",
            showlegend=False
        )
        st.plotly_chart(fig_hist, use_container_width=True)

    with col2:
        # 风险等级饼图
        risk_dist = risk_scores['risk_level'].value_counts()
        fig_pie = px.pie(
            values=risk_dist.values,
            names=risk_dist.index,
            title="风险等级占比",
            color=risk_dist.index,
            color_discrete_map={
                '极高风险': '#dc3545',
                '高风险': '#fd7e14',
                '中等风险': '#ffc107',
                '低风险': '#20c997',
                '正常': '#28a745'
            }
        )
        fig_pie.update_layout(showlegend=True)
        st.plotly_chart(fig_pie, use_container_width=True)


def render_cross_dept_analysis(analysis_data: dict, top_n: int):
    """渲染跨科开药分析"""
    st.subheader("🏥 跨科室开药分析")

    cross_dept_report = analysis_data['anomaly_detector'].get_doctor_cross_dept_report()
    cross_dept_by_dept = analysis_data['anomaly_detector'].get_cross_dept_by_department()

    col1, col2 = st.columns(2)

    with col1:
        # 跨科开药指数排名
        top_cross = cross_dept_report.head(top_n)
        fig = px.bar(
            top_cross,
            x='cross_dept_index',
            y='doctor_id',
            orientation='h',
            title=f"跨科开药指数 TOP {top_n}",
            color='cross_dept_index',
            color_continuous_scale='Reds'
        )
        fig.update_layout(
            yaxis_title="医生工号",
            xaxis_title="跨科开药指数",
            height=400 + top_n * 20,
            showlegend=False
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # 科室跨科开药比例
        fig2 = px.bar(
            cross_dept_by_dept.head(10),
            x='cross_dept_ratio',
            y='order_dept_name',
            orientation='h',
            title="科室跨科开药比例 TOP 10",
            color='cross_dept_ratio',
            color_continuous_scale='Oranges'
        )
        fig2.update_layout(
            yaxis_title="科室",
            xaxis_title="跨科开药比例",
            height=400,
            showlegend=False
        )
        st.plotly_chart(fig2, use_container_width=True)

    # 跨科开药热力图
    st.subheader("🔥 跨科开药热力图")

    # 创建医生-科室开药矩阵
    cross_records = analysis_data['cross_dept_records']
    if len(cross_records) > 0:
        # 按医生和开药科室统计
        heatmap_data = cross_records.groupby(['doctor_id', 'order_dept_name']).size().reset_index(name='count')

        # 如果数据太多，选取TOP医生
        top_doctors = cross_dept_report.head(20)['doctor_id'].tolist()
        heatmap_data = heatmap_data[heatmap_data['doctor_id'].isin(top_doctors)]

        if len(heatmap_data) > 0:
            fig_heat = px.density_heatmap(
                heatmap_data,
                x='order_dept_name',
                y='doctor_id',
                z='count',
                title="TOP 20 医生跨科开药热力图",
                color_continuous_scale='Reds'
            )
            fig_heat.update_layout(
                xaxis_title="开药科室",
                yaxis_title="医生",
                height=600
            )
            st.plotly_chart(fig_heat, use_container_width=True)
        else:
            st.info("暂无跨科开药数据")
    else:
        st.info("暂无跨科开药数据")


def render_timing_analysis(analysis_data: dict):
    """渲染发药时间异常分析"""
    st.subheader("⏰ 发药时间异常分析")

    timing_report = analysis_data['timing_report']
    timing_dist = timing_report.get('delay_distribution', {})

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("平均延迟", f"{timing_dist.get('mean_delay', 0):.2f}h")
    with col2:
        st.metric("中位数延迟", f"{timing_dist.get('median_delay', 0):.2f}h")
    with col3:
        st.metric("提前发药数", f"{timing_dist.get('early_count', 0)}")
    with col4:
        st.metric("长期延迟数", f"{timing_dist.get('long_delay_count', 0)}")

    # 延迟分布
    col1, col2 = st.columns(2)

    with col1:
        # 延迟类型分布饼图
        labels = ['正常 (0-48h)', '提前发药', '长期延迟 (>48h)']
        values = [
            timing_dist.get('normal_count', 0),
            timing_dist.get('early_count', 0),
            timing_dist.get('long_delay_count', 0)
        ]

        fig = px.pie(
            values=values,
            names=labels,
            title="发药延迟类型分布",
            color=labels,
            color_discrete_map={
                '正常 (0-48h)': '#28a745',
                '提前发药': '#dc3545',
                '长期延迟 (>48h)': '#ffc107'
            }
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # 延迟分布百分位
        percentiles = timing_dist.get('delay_percentiles', {})
        if percentiles:
            p_df = pd.DataFrame([
                {'百分位': k, '延迟(h)': v} for k, v in percentiles.items()
            ])
            fig2 = px.bar(
                p_df,
                x='百分位',
                y='延迟(h)',
                title="发药延迟百分位分布",
                color='延迟(h)',
                color_continuous_scale='Blues'
            )
            fig2.update_layout(showlegend=False)
            st.plotly_chart(fig2, use_container_width=True)

    # 延迟级别详情
    st.subheader("⚠️ 异常记录详情")

    timing_analyzer = analysis_data['timing_analyzer']
    early_df = timing_analyzer.detect_early_dispense()
    long_delay_df = timing_analyzer.detect_long_delay_orders(threshold_hours=48)

    tab1, tab2 = st.tabs(["提前发药", "长期延迟"])

    with tab1:
        if len(early_df) > 0:
            st.dataframe(early_df.head(20), use_container_width=True, hide_index=True)
        else:
            st.info("暂无提前发药记录")

    with tab2:
        if len(long_delay_df) > 0:
            # 按延迟级别着色
            fig = px.scatter(
                long_delay_df.head(50),
                x='order_time',
                y='delay_hours',
                color='delay_level',
                color_discrete_map={
                    'warning': '#ffc107',
                    'serious': '#fd7e14',
                    'critical': '#dc3545'
                },
                hover_data=['doctor_id', 'patient_id', 'drug_name'],
                title="延迟开药记录 (TOP 50)"
            )
            fig.update_layout(
                xaxis_title="开方时间",
                yaxis_title="延迟小时数"
            )
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(long_delay_df.head(20), use_container_width=True, hide_index=True)
        else:
            st.info("暂无长期延迟记录")


def render_association_rules(analysis_data: dict, top_n: int = 20):
    """渲染关联规则分析"""
    st.subheader("🔗 关联规则分析")

    top_rules = analysis_data['top_rules']

    if len(top_rules) > 0:
        # 规则概览
        col1, col2 = st.columns(2)
        with col1:
            st.metric("异常规则数", len(top_rules))
        with col2:
            max_confidence = top_rules['confidence'].max() if len(top_rules) > 0 else 0
            st.metric("最高置信度", f"{max_confidence:.2%}")

        # TOP 规则表格
        st.subheader(f"📋 TOP {min(20, len(top_rules))} 异常关联规则")

        display_rules = top_rules.head(20).copy()
        display_rules['confidence'] = display_rules['confidence'].round(4)
        display_rules['support'] = display_rules['support'].round(4)
        display_rules['lift'] = display_rules['lift'].round(4)

        cols_to_show = ['antecedents_str', 'consequents_str', 'confidence', 'support', 'lift']
        display_rules = display_rules[cols_to_show].rename(columns={
            'antecedents_str': '前提',
            'consequents_str': '结论',
            'confidence': '置信度',
            'support': '支持度',
            'lift': '提升度'
        })

        st.dataframe(display_rules, use_container_width=True, hide_index=True)

        # 规则网络图
        st.subheader("🕸️ 关联规则网络")

        # 创建简化的网络图
        import networkx as nx

        G = nx.DiGraph()

        # 只选取TOP 10规则来避免图表过于复杂
        top_10_rules = top_rules.head(10)

        for _, rule in top_10_rules.iterrows():
            antecedents = ', '.join(rule['antecedents'])
            consequents = ', '.join(rule['consequents'])
            confidence = rule['confidence']

            G.add_edge(antecedents, consequents, weight=confidence)

        if len(G.nodes()) > 0:
            # 使用plotly创建网络图
            pos = nx.spring_layout(G, k=2, iterations=50, seed=42)

            edge_x = []
            edge_y = []
            for edge in G.edges():
                x0, y0 = pos[edge[0]]
                x1, y1 = pos[edge[1]]
                edge_x.extend([x0, x1, None])
                edge_y.extend([y0, y1, None])

            node_x = [pos[node][0] for node in G.nodes()]
            node_y = [pos[node][1] for node in G.nodes()]

            # 边
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=edge_x, y=edge_y,
                mode='lines',
                line=dict(width=0.5, color='#888'),
                hoverinfo='none'
            ))

            # 节点
            node_colors = ['#dc3545' if '跨科' in node else '#2d5a87' for node in G.nodes()]
            fig.add_trace(go.Scatter(
                x=node_x, y=node_y,
                mode='markers+text',
                marker=dict(size=20, color=node_colors),
                text=[node[:15] + '...' if len(node) > 15 else node for node in G.nodes()],
                textposition="top center",
                hoverinfo='text'
            ))

            fig.update_layout(
                title="关联规则网络图 (TOP 10)",
                showlegend=False,
                height=500,
                xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
            )

            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("暂无足够的关联规则数据")
    else:
        st.info("暂无关联规则数据，请确保数据量足够")


def render_department_analysis(analysis_data: dict, risk_threshold: int):
    """渲染科室维度分析"""
    st.subheader("🏢 科室风险分析")

    risk_scorer = analysis_data['risk_scorer']
    dept_summary = risk_scorer.get_department_risk_summary()

    # 科室风险评分条形图
    fig = px.bar(
        dept_summary,
        x='dept_risk_score',
        y='department_name',
        orientation='h',
        title="科室风险评分排名",
        color='dept_risk_score',
        color_continuous_scale='Reds'
    )
    fig.update_layout(
        yaxis_title="科室",
        xaxis_title="风险评分",
        height=400,
        showlegend=False
    )
    st.plotly_chart(fig, use_container_width=True)

    # 科室详细统计表格
    st.subheader("📋 科室详细统计")

    display_dept = dept_summary.copy()
    display_dept['avg_risk_score'] = display_dept['avg_risk_score'].round(2)
    display_dept['dept_risk_score'] = display_dept['dept_risk_score'].round(2)
    display_dept['max_risk_score'] = display_dept['max_risk_score'].round(2)
    display_dept['min_risk_score'] = display_dept['min_risk_score'].round(2)

    display_dept = display_dept.rename(columns={
        'department_name': '科室',
        'doctor_count': '医生数',
        'avg_risk_score': '平均风险',
        'max_risk_score': '最高风险',
        'min_risk_score': '最低风险',
        'high_risk_doctor_count': '高风险医生数',
        'medium_risk_doctor_count': '中等风险医生数',
        'total_orders': '总开药量'
    })

    st.dataframe(display_dept, use_container_width=True, hide_index=True)


def render_doctor_detail(analysis_data: dict, selected_doctor: str):
    """渲染单个医生的详细分析"""
    st.subheader(f"👨‍⚕️ 医生详情: {selected_doctor}")

    orders = analysis_data['orders']
    doctor_orders = orders[orders['doctor_id'] == selected_doctor]

    if len(doctor_orders) == 0:
        st.error(f"未找到医生 {selected_doctor}")
        return

    # 基本信息
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("所属科室", doctor_orders.iloc[0]['department_name'])
    with col2:
        st.metric("总开药数", len(doctor_orders))
    with col3:
        st.metric("患者数", doctor_orders['patient_id'].nunique())
    with col4:
        st.metric("药品数", doctor_orders['drug_code'].nunique())

    # 风险评分详情
    risk_detail = analysis_data['risk_scorer'].get_doctor_risk_detail(selected_doctor)

    if 'error' not in risk_detail:
        st.subheader("📊 风险评分详情")

        score_breakdown = risk_detail.get('score_breakdown', {})

        col1, col2, col3 = st.columns(3)
        with col1:
            cross_dept = score_breakdown.get('cross_dept', {})
            st.markdown(f"""
                <div class="metric-card">
                    <h4>跨科开药</h4>
                    <p>指数: {cross_dept.get('value', 0):.4f}</p>
                    <p>得分: {cross_dept.get('score', 0):.2f}</p>
                    <p>权重: {cross_dept.get('weight', 0):.0%}</p>
                </div>
            """, unsafe_allow_html=True)

        with col2:
            timing = score_breakdown.get('timing', {})
            st.markdown(f"""
                <div class="metric-card">
                    <h4>时间异常</h4>
                    <p>得分: {timing.get('score', 0):.2f}</p>
                    <p>权重: {timing.get('weight', 0):.0%}</p>
                </div>
            """, unsafe_allow_html=True)

        with col3:
            assoc = score_breakdown.get('association', {})
            st.markdown(f"""
                <div class="metric-card">
                    <h4>关联规则</h4>
                    <p>得分: {assoc.get('score', 0):.2f}</p>
                    <p>权重: {assoc.get('weight', 0):.0%}</p>
                </div>
            """, unsafe_allow_html=True)

        st.markdown(f"""
            <div class="metric-card" style="border-left-color: {get_risk_level_color(risk_detail['risk_level'])};">
                <h2>综合风险评分: {risk_detail['risk_score']:.2f}</h2>
                <p>风险等级: <span class="{'risk-high' if risk_detail['risk_level'] in ['极高风险', '高风险'] else 'risk-medium'}">{risk_detail['risk_level']}</span></p>
            </div>
        """, unsafe_allow_html=True)

    # 跨科开药明细
    st.subheader("🏥 跨科开药明细")
    cross_details = analysis_data['anomaly_detector'].get_cross_dept_details(selected_doctor)
    if len(cross_details) > 0:
        st.dataframe(cross_details.head(20), use_container_width=True, hide_index=True)
    else:
        st.info("该医生无跨科开药记录")

    # 时间异常明细
    st.subheader("⏰ 时间异常明细")
    timing_details = analysis_data['timing_analyzer'].get_doctor_timing_details(selected_doctor)
    if 'error' not in timing_details:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("平均延迟", f"{timing_details.get('mean_delay', 0):.2f}h")
        with col2:
            st.metric("提前发药", timing_details.get('early_count', 0))
        with col3:
            st.metric("长期延迟", timing_details.get('long_delay_count', 0))


def main():
    """主函数"""
    st.markdown('<h1 class="main-header">🏥 科室代开药品异常检测器</h1>', unsafe_allow_html=True)

    # 侧边栏配置
    config = render_sidebar()

    # 主页面
    tab_names = ["概览", "风险排名", "跨科分析", "时间异常", "关联规则", "科室分析", "医生详情"]
    tabs = st.tabs(tab_names)

    # 文件上传或使用默认数据
    csv_path = "data/his_orders.csv"

    uploaded_file = st.sidebar.file_uploader("📂 上传 HIS 医嘱 CSV 文件", type=['csv'])

    if uploaded_file is not None:
        # 保存上传的文件
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as tmp_file:
            tmp_file.write(uploaded_file.getvalue())
            csv_path = tmp_file.name

    # 检查文件是否存在
    if not Path(csv_path).exists():
        st.error(f"数据文件不存在: {csv_path}")
        st.info("请上传 CSV 文件或确保 data/his_orders.csv 存在")
        return

    # 加载并分析数据
    with st.spinner("正在加载和分析数据..."):
        try:
            analysis_data = load_analysis_data(csv_path)
        except Exception as e:
            st.error(f"数据分析失败: {str(e)}")
            return

    # 应用权重配置
    risk_scorer = analysis_data['risk_scorer']
    risk_scorer.set_weights({
        'cross_dept': config['weight_cross_dept'],
        'timing': config['weight_timing'],
        'association': config['weight_association']
    })
    # 重新计算风险评分
    risk_scores = risk_scorer.calculate_all_risk_scores()
    analysis_data['risk_scores'] = risk_scores

    # 渲染各标签页
    with tabs[0]:  # 概览
        render_summary_cards(analysis_data['summary'], risk_scores)
        render_risk_distribution(risk_scores)

    with tabs[1]:  # 风险排名
        render_risk_ranking(risk_scores, config['top_n'])

    with tabs[2]:  # 跨科分析
        render_cross_dept_analysis(analysis_data, config['top_n'])

    with tabs[3]:  # 时间异常
        render_timing_analysis(analysis_data)

    with tabs[4]:  # 关联规则
        render_association_rules(analysis_data, config['top_n'])

    with tabs[5]:  # 科室分析
        render_department_analysis(analysis_data, config['risk_threshold'])

    with tabs[6]:  # 医生详情
        # 选择医生
        doctors = risk_scores['doctor_id'].tolist()
        selected_doctor = st.selectbox("选择医生", doctors)
        if selected_doctor:
            render_doctor_detail(analysis_data, selected_doctor)


if __name__ == "__main__":
    main()
