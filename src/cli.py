"""
命令行工具模块
支持快速分析 HIS 医嘱数据并输出报告

性能优化：
- 支持 --fast 快速模式（使用采样数据进行快速预览）
- 支持 polars 加速数据加载
"""

import click
import json
import sys
import time
from pathlib import Path
from datetime import datetime

from .data_loader import DataLoader
from .patient_affiliation import PatientAffiliation
from .anomaly_detector import AnomalyDetector
from .association_miner import AssociationMiner
from .drug_timing_analyzer import DrugTimingAnalyzer
from .risk_scorer import RiskScorer
from .report_generator import ReportGenerator


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """科室代开药品异常检测器 - CLI 工具

    用于分析 HIS 医嘱数据，识别医生跨患者开药的可疑模式，
    生成科室/医生维度的可疑行为报告。
    """
    pass


def load_analyze_data(csv_path: str, verbose: bool = False, fast_mode: bool = False, sample_size: int = 1000):
    """
    加载并分析数据的通用函数

    Args:
        csv_path: CSV 文件路径
        verbose: 是否显示详细输出
        fast_mode: 是否启用快速模式（使用采样数据）
        sample_size: 快速模式下的采样大小

    Returns:
        tuple: (orders, affiliation_map, cross_dept_index, timing_report, association_anomalies)
    """
    data_loader = DataLoader()

    if fast_mode:
        if verbose:
            click.echo(f"快速模式: 加载并采样 {sample_size} 条数据")
        start_time = time.time()
        orders = data_loader.load_orders_sampled(
            csv_path,
            sample_size=sample_size,
            strategy='random',
            use_polars=data_loader.is_polars_available()
        )
        load_time = time.time() - start_time
        if verbose:
            click.echo(f"数据加载完成（耗时 {load_time:.2f}s）: {len(orders)} 条")
    else:
        if verbose:
            click.echo(f"加载数据: {csv_path}")
        start_time = time.time()
        orders = data_loader.load_orders_fast(
            csv_path,
            use_polars=data_loader.is_polars_available()
        )
        load_time = time.time() - start_time
        if verbose:
            click.echo(f"数据加载完成（耗时 {load_time:.2f}s）: {len(orders)} 条")

    # 构建患者归属表
    if verbose:
        click.echo("构建患者归属表...")
    patient_affiliation = PatientAffiliation()
    patient_affiliation.fit(orders)
    affiliation_map = patient_affiliation.build_affiliation_map()

    # 跨科室开药检测
    if verbose:
        click.echo("检测跨科室开药...")
    anomaly_detector = AnomalyDetector(orders, affiliation_map)
    anomaly_detector.detect_cross_dept_prescriptions()
    cross_dept_index = anomaly_detector.calculate_cross_dept_index()

    # 发药时间异常检测
    if verbose:
        click.echo("检测发药时间异常...")
    timing_analyzer = DrugTimingAnalyzer(orders)
    timing_analyzer.set_orders(orders)
    timing_report = timing_analyzer.get_timing_report()
    timing_anomalies = timing_report.get('timing_anomalies_by_doctor', {})

    # 关联规则挖掘
    if verbose:
        click.echo("关联规则挖掘...")
    association_miner = AssociationMiner()
    association_miner.set_orders(orders)
    association_miner.set_affiliation_map(affiliation_map)
    transactions = association_miner.prepare_transaction_data(orders, affiliation_map)
    if transactions:
        # 快速模式下提高最小支持度阈值以加速
        min_support = 0.05 if fast_mode else 0.01
        frequent_itemsets = association_miner.run_apriori(transactions, min_support=min_support)
        if frequent_itemsets is not None and len(frequent_itemsets) > 0:
            rules = association_miner.find_association_rules(frequent_itemsets, min_confidence=0.1)
            if rules is not None and len(rules) > 0:
                anomalous_rules = association_miner.find_anomalous_rules(rules, None)
                # 转换为医生维度的关联异常评分
                association_anomalies = {}
                if anomalous_rules is not None and len(anomalous_rules) > 0:
                    doctor_rule_counts = {}
                    for _, rule in anomalous_rules.iterrows():
                        # 提取规则中的医生ID
                        antecedent_str = str(rule.get('antecedents', ''))
                        consequent_str = str(rule.get('consequents', ''))
                        for doctor_id in orders['doctor_id'].unique():
                            if doctor_id in antecedent_str or doctor_id in consequent_str:
                                doctor_rule_counts[doctor_id] = doctor_rule_counts.get(doctor_id, 0) + 1
                    # 归一化
                    max_count = max(doctor_rule_counts.values()) if doctor_rule_counts else 1
                    association_anomalies = {
                        k: v / max_count for k, v in doctor_rule_counts.items()
                    }
            else:
                association_anomalies = {}
        else:
            association_anomalies = {}
    else:
        association_anomalies = {}

    return orders, affiliation_map, cross_dept_index, timing_anomalies, association_anomalies


@cli.command()
@click.argument('csv_file', type=click.Path(exists=True))
@click.option('--output', '-o', default='output', help='输出目录路径')
@click.option('--format', '-f', 'output_format', type=click.Choice(['html', 'json', 'csv']), default='html', help='输出格式')
@click.option('--verbose', '-v', is_flag=True, help='显示详细输出')
@click.option('--fast', is_flag=True, help='启用快速模式（使用采样数据进行快速预览）')
@click.option('--sample-size', '-s', default=1000, help='快速模式下的采样大小（默认1000）')
def analyze(csv_file: str, output: str, output_format: str, verbose: bool, fast: bool, sample_size: int):
    """运行完整分析流程

    CSV_FILE: HIS 医嘱数据文件路径
    """
    try:
        if fast:
            if verbose:
                click.echo("启用快速模式")
        orders, affiliation_map, cross_dept_index, timing_anomalies, association_anomalies = load_analyze_data(
            csv_file, verbose, fast_mode=fast, sample_size=sample_size
        )

        # 计算风险评分
        if verbose:
            click.echo("计算风险评分...")
        risk_scorer = RiskScorer(
            orders=orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )
        risk_scores = risk_scorer.calculate_all_risk_scores()

        # 生成输出
        output_path = Path(output)
        output_path.mkdir(parents=True, exist_ok=True)

        if output_format == 'html':
            report_gen = ReportGenerator()
            report_path = output_path / f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            report_gen.generate_html_report({
                'orders': orders,
                'affiliation_map': affiliation_map,
                'cross_dept_index': cross_dept_index,
                'cross_dept_records': risk_scorer._orders,  # 暂用
                'timing_report': timing_anomalies,
                'risk_scores': risk_scores,
                'dept_risk_summary': risk_scorer.get_department_risk_summary()
            }, str(report_path))
            click.echo(f"HTML 报告已生成: {report_path}")

        elif output_format == 'json':
            result = {
                'summary': {
                    'total_orders': len(orders),
                    'total_doctors': orders['doctor_id'].nunique(),
                    'total_patients': orders['patient_id'].nunique()
                },
                'risk_scores': risk_scores.to_dict('records'),
                'department_risk': risk_scorer.get_department_risk_summary().to_dict('records')
            }
            result_path = output_path / f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(result_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2, default=str)
            click.echo(f"JSON 报告已生成: {result_path}")

        elif output_format == 'csv':
            risk_path = output_path / "risk_scores.csv"
            risk_scores.to_csv(risk_path, index=False, encoding='utf-8-sig')
            click.echo(f"风险评分 CSV 已生成: {risk_path}")

            dept_risk_path = output_path / "department_risk.csv"
            risk_scorer.get_department_risk_summary().to_csv(dept_risk_path, index=False, encoding='utf-8-sig')
            click.echo(f"科室风险 CSV 已生成: {dept_risk_path}")

        click.echo(click.style("分析完成!", fg='green'))

    except Exception as e:
        click.echo(click.style(f"错误: {str(e)}", fg='red'), err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command('risk-list')
@click.argument('csv_file', type=click.Path(exists=True))
@click.option('--top', '-n', default=10, help='显示前 N 名高风险医生')
@click.option('--format', '-f', 'output_format', type=click.Choice(['table', 'json', 'csv']), default='table', help='输出格式')
@click.option('--verbose', '-v', is_flag=True, help='显示详细输出')
def risk_list(csv_file: str, top: int, output_format: str, verbose: bool):
    """获取风险评分排名

    CSV_FILE: HIS 医嘱数据文件路径
    """
    try:
        orders, _, cross_dept_index, timing_anomalies, association_anomalies = load_analyze_data(
            csv_file, verbose
        )

        # 计算风险评分
        risk_scorer = RiskScorer(
            orders=orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )
        risk_scores = risk_scorer.get_top_risk_doctors(n=top)

        if output_format == 'table':
            click.echo(f"\n{'='*100}")
            click.echo(f"{'风险评分排名 - 前 {top} 名高风险医生':^80}")
            click.echo(f"{'='*100}")
            click.echo(f"{'医生ID':<12} {'科室':<15} {'风险评分':>10} {'风险等级':<10} {'跨科指数':>10} {'时间异常':>10}")
            click.echo(f"{'-'*100}")
            for _, row in risk_scores.iterrows():
                risk_level_color = 'red' if row['risk_level'] in ['极高风险', '高风险'] else 'yellow' if row['risk_level'] == '中等风险' else 'green'
                click.echo(
                    f"{row['doctor_id']:<12} "
                    f"{row['department_name']:<15} "
                    f"{row['risk_score']:>10.2f} "
                    f"{click.style(row['risk_level'], fg=risk_level_color):<12} "
                    f"{row['cross_dept_index']:>10.4f} "
                    f"{row['timing_score']:>10.2f}"
                )
            click.echo(f"{'='*100}")

        elif output_format == 'json':
            result = risk_scores.to_dict('records')
            click.echo(json.dumps(result, ensure_ascii=False, indent=2, default=str))

        elif output_format == 'csv':
            click.echo(risk_scores.to_csv(index=False, encoding='utf-8-sig'))

    except Exception as e:
        click.echo(click.style(f"错误: {str(e)}", fg='red'), err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command('doctor-report')
@click.argument('csv_file', type=click.Path(exists=True))
@click.argument('doctor_id')
@click.option('--format', '-f', 'output_format', type=click.Choice(['table', 'json']), default='table', help='输出格式')
@click.option('--verbose', '-v', is_flag=True, help='显示详细输出')
def doctor_report(csv_file: str, doctor_id: str, output_format: str, verbose: bool):
    """生成指定医生的详细风险报告

    CSV_FILE: HIS 医嘱数据文件路径
    DOCTOR_ID: 医生工号
    """
    try:
        orders, affiliation_map, cross_dept_index, timing_anomalies, association_anomalies = load_analyze_data(
            csv_file, verbose
        )

        # 检查医生是否存在
        doctor_orders = orders[orders['doctor_id'] == doctor_id]
        if len(doctor_orders) == 0:
            click.echo(click.style(f"错误: 医生 {doctor_id} 不存在", fg='red'), err=True)
            sys.exit(1)

        # 计算风险评分
        risk_scorer = RiskScorer(
            orders=orders,
            cross_dept_index=cross_dept_index,
            timing_anomalies=timing_anomalies,
            association_anomalies=association_anomalies
        )
        risk_detail = risk_scorer.get_doctor_risk_detail(doctor_id)

        # 跨科室开药明细
        anomaly_detector = AnomalyDetector(orders, affiliation_map)
        cross_dept_detail = anomaly_detector.get_cross_dept_details(doctor_id)

        # 发药时间异常明细
        timing_analyzer = DrugTimingAnalyzer(orders)
        timing_detail = timing_analyzer.get_doctor_timing_details(doctor_id)

        if output_format == 'table':
            click.echo(f"\n{'='*80}")
            click.echo(f"{'医生风险报告 - ' + doctor_id:^60}")
            click.echo(f"{'='*80}")

            click.echo("\n【基本信息】")
            click.echo(f"  医生ID: {risk_detail['doctor_id']}")
            click.echo(f"  科室: {risk_detail['department_name']}")
            click.echo(f"  总开药量: {risk_detail['total_orders']} 条")

            click.echo("\n【风险评分】")
            breakdown = risk_detail['score_breakdown']
            click.echo(f"  综合风险评分: {click.style(str(risk_detail['risk_score']), fg='red' if risk_detail['risk_score'] >= 60 else 'yellow')} ({risk_detail['risk_level']})")
            click.echo(f"  - 跨科开药贡献: {breakdown['cross_dept']['value']:.4f} x {breakdown['cross_dept']['weight']} = {breakdown['cross_dept']['score']:.2f}")
            click.echo(f"  - 时间异常贡献: {breakdown['timing']['value']:.2f} x {breakdown['timing']['weight']} = {breakdown['timing']['score']:.2f}")
            click.echo(f"  - 关联规则贡献: {breakdown['association']['value']:.4f} x {breakdown['association']['weight']} = {breakdown['association']['score']:.2f}")

            click.echo("\n【跨科室开药】")
            cross_dept_count = len(cross_dept_detail)
            click.echo(f"  跨科开药记录数: {cross_dept_count} 条")
            if cross_dept_count > 0:
                click.echo(f"  跨科开药患者数: {cross_dept_detail['patient_id'].nunique()}")
                click.echo(f"  跨科开药涉及科室: {cross_dept_detail['order_dept'].nunique()} 个")

            click.echo("\n【发药时间异常】")
            click.echo(f"  提前发药次数: {timing_detail.get('early_count', 0)}")
            click.echo(f"  延迟发药次数: {timing_detail.get('long_delay_count', 0)}")
            click.echo(f"  平均延迟: {timing_detail.get('mean_delay', 0):.2f} 小时")

            click.echo(f"\n{'='*80}")

        elif output_format == 'json':
            result = {
                'basic_info': {
                    'doctor_id': risk_detail['doctor_id'],
                    'department_name': risk_detail['department_name'],
                    'total_orders': risk_detail['total_orders']
                },
                'risk_score': risk_detail['risk_score'],
                'risk_level': risk_detail['risk_level'],
                'score_breakdown': risk_detail['score_breakdown'],
                'cross_dept': {
                    'count': len(cross_dept_detail),
                    'patient_count': int(cross_dept_detail['patient_id'].nunique()) if len(cross_dept_detail) > 0 else 0,
                    'department_count': int(cross_dept_detail['order_dept'].nunique()) if len(cross_dept_detail) > 0 else 0
                },
                'timing': {
                    'early_count': timing_detail.get('early_count', 0),
                    'long_delay_count': timing_detail.get('long_delay_count', 0),
                    'mean_delay': timing_detail.get('mean_delay', 0)
                }
            }
            click.echo(json.dumps(result, ensure_ascii=False, indent=2))

    except Exception as e:
        click.echo(click.style(f"错误: {str(e)}", fg='red'), err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command('timing-check')
@click.argument('csv_file', type=click.Path(exists=True))
@click.option('--format', '-f', 'output_format', type=click.Choice(['table', 'json', 'csv']), default='table', help='输出格式')
@click.option('--verbose', '-v', is_flag=True, help='显示详细输出')
def timing_check(csv_file: str, output_format: str, verbose: bool):
    """检查发药时间异常

    CSV_FILE: HIS 医嘱数据文件路径
    """
    try:
        if verbose:
            click.echo(f"加载数据: {csv_file}")

        data_loader = DataLoader()
        orders = data_loader.load_orders(csv_file)

        if verbose:
            click.echo(f"加载医嘱记录: {len(orders)} 条")

        timing_analyzer = DrugTimingAnalyzer(orders)
        timing_analyzer.set_orders(orders)
        timing_report = timing_analyzer.get_timing_report()

        if output_format == 'table':
            click.echo(f"\n{'='*80}")
            click.echo(f"{'发药时间异常检测报告':^60}")
            click.echo(f"{'='*80}")

            # 延迟分布统计
            delay_dist = timing_report['delay_distribution']
            click.echo("\n【延迟分布统计】")
            click.echo(f"  总记录数: {delay_dist['total_count']}")
            click.echo(f"  平均延迟: {delay_dist['mean_delay']:.2f} 小时")
            click.echo(f"  中位数延迟: {delay_dist['median_delay']:.2f} 小时")
            click.echo(f"  标准差: {delay_dist['std_delay']:.2f}")
            click.echo(f"  最小延迟: {delay_dist['min_delay']:.2f} 小时")
            click.echo(f"  最大延迟: {delay_dist['max_delay']:.2f} 小时")

            click.echo("\n【异常比例】")
            click.echo(f"  正常比例 (0-48h): {delay_dist['normal_ratio']*100:.2f}% ({delay_dist['normal_count']} 条)")
            click.echo(f"  提前发药比例: {delay_dist['early_ratio']*100:.2f}% ({delay_dist['early_count']} 条)")
            click.echo(f"  长期延迟比例 (>48h): {delay_dist['long_delay_ratio']*100:.2f}% ({delay_dist['long_delay_count']} 条)")

            # 提前发药医生
            early_dispense = timing_report['early_dispense']
            if early_dispense['total_early_orders'] > 0:
                click.echo("\n【提前发药医生 TOP 10】")
                click.echo(f"{'医生ID':<12} {'提前次数':>10} {'平均提前小时数':>15}")
                for item in early_dispense['by_doctor'][:10]:
                    click.echo(f"{item['doctor_id']:<12} {item['early_order_count']:>10} {item['avg_early_hours']:>15.2f}")

            # 长期延迟医生
            long_delay = timing_report['long_delay']
            if long_delay['total_long_delay_orders'] > 0:
                click.echo("\n【长期延迟发药医生 TOP 10】")
                click.echo(f"{'医生ID':<12} {'延迟次数':>10} {'平均延迟小时数':>15} {'最大延迟小时数':>15}")
                for item in long_delay['by_doctor'][:10]:
                    click.echo(f"{item['doctor_id']:<12} {item['long_delay_order_count']:>10} {item['avg_delay_hours']:>15.2f} {item['max_delay_hours']:>15.2f}")

            click.echo(f"\n{'='*80}")

        elif output_format == 'json':
            click.echo(json.dumps(timing_report, ensure_ascii=False, indent=2, default=str))

        elif output_format == 'csv':
            import pandas as pd
            early_df = timing_analyzer.detect_early_dispense()
            long_delay_df = timing_analyzer.detect_long_delay_orders(threshold_hours=48)

            early_df['anomaly_type'] = 'early_dispense'
            long_delay_df['anomaly_type'] = 'long_delay'

            all_anomalies = pd.concat([early_df, long_delay_df], ignore_index=True)
            click.echo(all_anomalies.to_csv(index=False, encoding='utf-8-sig'))

    except Exception as e:
        click.echo(click.style(f"错误: {str(e)}", fg='red'), err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


@cli.command('simulate')
@click.option('--generate', '-n', default=1000, help='生成记录数量')
@click.option('--output', '-o', default='data/his_orders.csv', help='输出文件路径')
@click.option('--verbose', '-v', is_flag=True, help='显示详细输出')
def simulate(generate: int, output: str, verbose: bool):
    """生成模拟 HIS 医嘱数据

    使用内置生成器生成模拟数据，包含正常模式和预设的异常模式。
    """
    try:
        # 动态导入避免循环依赖
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from data_generator import (
            generate_doctors, generate_patients,
            generate_base_orders, inject_anomaly_type1,
            inject_anomaly_type2, inject_anomaly_type3,
            save_to_csv
        )

        if verbose:
            click.echo(f"生成模拟数据: {generate} 条...")

        # 生成基础数据
        doctors = generate_doctors()
        patients = generate_patients(500)

        if verbose:
            click.echo(f"生成医生: {len(doctors)} 名")
            click.echo(f"生成患者: {len(patients)} 名")

        # 计算正常记录数量
        normal_count = max(100, generate - 60)  # 保留60条用于异常模式
        base_count = int(normal_count * 0.97)  # 97%正常数据
        anomaly_count = normal_count - base_count

        # 生成基础正常数据
        records = generate_base_orders(doctors, patients, base_count=base_count)

        # 注入异常模式
        if anomaly_count >= 20:
            records = inject_anomaly_type1(records, doctors, patients)
        if anomaly_count >= 50:
            records = inject_anomaly_type2(records, doctors)
        if anomaly_count >= 60:
            records = inject_anomaly_type3(records, doctors, patients)

        # 保存数据
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        save_to_csv(records, str(output_path))

        if verbose:
            click.echo(f"数据已保存到: {output_path}")
            click.echo(f"总记录数: {len(records)}")
            click.echo(f"  - 基础正常记录: {base_count}")
            click.echo(f"  - 异常模式1 (跨科开药): {20 if anomaly_count >= 20 else 0}")
            click.echo(f"  - 异常模式2 (单一医生异常): {30 if anomaly_count >= 50 else 0}")
            click.echo(f"  - 异常模式3 (时间异常): {15 if anomaly_count >= 60 else 0}")

        click.echo(click.style(f"模拟数据生成完成! 共 {len(records)} 条记录", fg='green'))
        click.echo(f"输出文件: {output_path}")

    except Exception as e:
        click.echo(click.style(f"错误: {str(e)}", fg='red'), err=True)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


# CLI 入口函数
def main():
    """CLI 主入口"""
    cli()


if __name__ == '__main__':
    main()
