#!/usr/bin/env python3
"""
HIS 医嘱数据模拟生成器
生成模拟的 HIS 医嘱数据集，包含正常模式和异常模式，用于开发和测试
"""

import random
import csv
import os
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import List, Dict


@dataclass
class HisOrderRecord:
    """HIS 医嘱记录数据结构"""
    doctor_id: str          # 医生工号
    department_code: str    # 科室代码
    department_name: str    # 科室名称
    patient_id: str         # 患者ID
    visit_id: str          # 住院号/门诊号
    patient_type: str      # 门诊/住院
    drug_code: str         # 药品编码
    drug_name: str         # 药品名称
    dosage: float          # 剂量
    dosage_unit: str       # 剂量单位
    usage: str             # 用法（如：口服、静脉注射）
    order_time: str        # 开方时间
    dispense_time: str     # 发药时间


# 科室配置
DEPARTMENTS = [
    ("D01", "心内科"),
    ("D02", "神经内科"),
    ("D03", "呼吸内科"),
    ("D04", "消化内科"),
    ("D05", "内分泌科"),
    ("D06", "肾内科"),
    ("D07", "血液科"),
    ("D08", "肿瘤科"),
    ("D09", "骨科"),
    ("D10", "普外科"),
]

# 医生配置：每个科室5名医生
def generate_doctors() -> List[Dict]:
    doctors = []
    for dept_code, dept_name in DEPARTMENTS:
        for i in range(1, 6):
            doctors.append({
                "doctor_id": f"DR{dept_code[1:]}{i:02d}",
                "department_code": dept_code,
                "department_name": dept_name,
            })
    return doctors

# 药品配置：常用药品库
DRUGS = [
    ("DRUG001", "阿司匹林肠溶片", "100mg", "片", "口服"),
    ("DRUG002", "氨氯地平片", "5mg", "片", "口服"),
    ("DRUG003", "二甲双胍片", "500mg", "片", "口服"),
    ("DRUG004", "氯吡格雷片", "75mg", "片", "口服"),
    ("DRUG005", "阿托伐他汀钙片", "20mg", "片", "口服"),
    ("DRUG006", "奥美拉唑肠溶胶囊", "20mg", "粒", "口服"),
    ("DRUG007", "硝苯地平缓释片", "30mg", "片", "口服"),
    ("DRUG008", "美托洛尔片", "50mg", "片", "口服"),
    ("DRUG009", "左氧氟沙星片", "0.5g", "片", "口服"),
    ("DRUG010", "头孢克肟分散片", "0.1g", "片", "口服"),
    ("DRUG011", "阿莫西林胶囊", "0.5g", "粒", "口服"),
    ("DRUG012", "蒙脱石散", "3g", "袋", "口服"),
    ("DRUG013", "复方甘草片", "含甘草酸", "片", "口服"),
    ("DRUG014", "氨溴索口服液", "10ml", "瓶", "口服"),
    ("DRUG015", "布地奈德吸入剂", "1mg", "支", "吸入"),
    ("DRUG016", "重组人胰岛素注射液", "400IU", "支", "皮下注射"),
    ("DRUG017", "甘精胰岛素注射液", "300IU", "支", "皮下注射"),
    ("DRUG018", "甲钴胺片", "0.5mg", "片", "口服"),
    ("DRUG019", "维生素D3软胶囊", "400IU", "粒", "口服"),
    ("DRUG020", "钙尔奇D片", "600mg", "片", "口服"),
    ("DRUG021", "呋塞米片", "20mg", "片", "口服"),
    ("DRUG022", "螺内酯片", "20mg", "片", "口服"),
    ("DRUG023", "地高辛片", "0.25mg", "片", "口服"),
    ("DRUG024", "胺碘酮片", "0.2g", "片", "口服"),
    ("DRUG025", "曲美他嗪片", "20mg", "片", "口服"),
]

# 慢性病药品（与特定科室关联）
CHRONIC_DISEASE_DRUGS = {
    "D01": ["DRUG002", "DRUG004", "DRUG005", "DRUG007", "DRUG008"],  # 心内科
    "D02": ["DRUG001", "DRUG004", "DRUG018"],  # 神经内科
    "D03": ["DRUG014", "DRUG015"],  # 呼吸内科
    "D05": ["DRUG003", "DRUG016", "DRUG017"],  # 内分泌科
    "D06": ["DRUG021", "DRUG022"],  # 肾内科
}


def generate_patients(num_patients: int = 500) -> List[Dict]:
    """生成患者数据"""
    patients = []
    for i in range(1, num_patients + 1):
        # 70% 门诊，30% 住院
        patient_type = random.choices(["门诊", "住院"], weights=[70, 30])[0]
        if patient_type == "门诊":
            visit_id = f"M{i:06d}"
        else:
            visit_id = f"I{i:06d}"

        # 随机分配科室（按权重）
        dept = random.choice(DEPARTMENTS)

        patients.append({
            "patient_id": f"P{i:06d}",
            "visit_id": visit_id,
            "patient_type": patient_type,
            "primary_department": dept[0],
        })
    return patients


def generate_base_orders(
    doctors: List[Dict],
    patients: List[Dict],
    base_count: int = 2000
) -> List[HisOrderRecord]:
    """生成基础正常医嘱数据"""
    records = []
    base_date = datetime(2024, 1, 1, 8, 0, 0)

    for _ in range(base_count):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        # 开方时间
        order_time = base_date + timedelta(
            days=random.randint(0, 89),
            hours=random.randint(8, 17),
            minutes=random.randint(0, 59)
        )

        # 发药时间：正常情况下，开方后30分钟到2小时内发药
        dispense_delay_minutes = random.randint(30, 120)
        dispense_time = order_time + timedelta(minutes=dispense_delay_minutes)

        record = HisOrderRecord(
            doctor_id=doctor["doctor_id"],
            department_code=doctor["department_code"],
            department_name=doctor["department_name"],
            patient_id=patient["patient_id"],
            visit_id=patient["visit_id"],
            patient_type=patient["patient_type"],
            drug_code=drug[0],
            drug_name=drug[1],
            dosage=drug[2],
            dosage_unit=drug[3],
            usage=drug[4],
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    return records


def inject_anomaly_type1(
    records: List[HisOrderRecord],
    doctors: List[Dict],
    patients: List[Dict]
) -> List[HisOrderRecord]:
    """
    异常模式1：某医生连续为20个不同非本科室患者开同一种慢病药品
    例如：D01心内科的医生帮D05内分泌科的患者开二甲双胍
    """
    # 选择一个特定医生（D01心内科）
    target_doctor = next(d for d in doctors if d["department_code"] == "D01")
    # 目标科室：内分泌科
    target_dept = "D05"
    target_dept_name = "内分泌科"

    # 选择慢性病药品
    target_drug_code = "DRUG003"  # 二甲双胍
    target_drug_name = "二甲双胍片"

    base_date = datetime(2024, 3, 1, 9, 0, 0)

    for i in range(20):
        # 生成20个不同的内分泌科患者
        patient = patients[i]
        # 手动设置患者信息使其属于内分泌科
        patient["primary_department"] = target_dept
        patient["patient_type"] = "门诊"
        patient["visit_id"] = f"M{60000 + i:06d}"

        order_time = base_date + timedelta(days=i * 2, hours=random.randint(9, 15))
        dispense_time = order_time + timedelta(minutes=60)

        record = HisOrderRecord(
            doctor_id=target_doctor["doctor_id"],
            department_code=target_doctor["department_code"],
            department_name=target_doctor["department_name"],
            patient_id=patient["patient_id"],
            visit_id=patient["visit_id"],
            patient_type="门诊",
            drug_code=target_drug_code,
            drug_name=target_drug_name,
            dosage="500mg",
            dosage_unit="片",
            usage="口服",
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    return records


def inject_anomaly_type2(
    records: List[HisOrderRecord],
    doctors: List[Dict]
) -> List[HisOrderRecord]:
    """
    异常模式2：某药品异常集中在单一医生
    例如：DRUG001（阿司匹林）大量出现在同一医生的处方中
    """
    # 选择一个特定医生（D02神经内科）
    target_doctor = next(d for d in doctors if d["department_code"] == "D02")

    base_date = datetime(2024, 2, 15, 10, 0, 0)

    for i in range(30):
        order_time = base_date + timedelta(days=i, hours=random.randint(9, 16))
        dispense_time = order_time + timedelta(minutes=45)

        record = HisOrderRecord(
            doctor_id=target_doctor["doctor_id"],
            department_code=target_doctor["department_code"],
            department_name=target_doctor["department_name"],
            patient_id=f"P{10000 + i:06d}",
            visit_id=f"M{70000 + i:06d}",
            patient_type="门诊",
            drug_code="DRUG001",
            drug_name="阿司匹林肠溶片",
            dosage="100mg",
            dosage_unit="片",
            usage="口服",
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    return records


def inject_anomaly_type3(
    records: List[HisOrderRecord],
    doctors: List[Dict],
    patients: List[Dict]
) -> List[HisOrderRecord]:
    """
    异常模式3：发药时间与开方时间差距异常
    (1) 发药时间早于开方时间（数据错误）
    (2) 开药后超过48小时未发药
    """
    base_date = datetime(2024, 3, 15, 8, 0, 0)

    # 异常1：发药时间早于开方时间（5条）
    for i in range(5):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        order_time = base_date + timedelta(days=i, hours=10)
        # 发药时间故意设为早于开方时间
        dispense_time = order_time - timedelta(hours=2)

        record = HisOrderRecord(
            doctor_id=doctor["doctor_id"],
            department_code=doctor["department_code"],
            department_name=doctor["department_name"],
            patient_id=patient["patient_id"],
            visit_id=patient["visit_id"],
            patient_type=patient["patient_type"],
            drug_code=drug[0],
            drug_name=drug[1],
            dosage=drug[2],
            dosage_unit=drug[3],
            usage=drug[4],
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    # 异常2：开药后超过48小时未发药（10条）
    for i in range(10):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        order_time = base_date + timedelta(days=i + 5, hours=8)
        # 发药时间延迟超过48小时
        dispense_time = order_time + timedelta(hours=random.randint(50, 120))

        record = HisOrderRecord(
            doctor_id=doctor["doctor_id"],
            department_code=doctor["department_code"],
            department_name=doctor["department_name"],
            patient_id=patient["patient_id"],
            visit_id=patient["visit_id"],
            patient_type=patient["patient_type"],
            drug_code=drug[0],
            drug_name=drug[1],
            dosage=drug[2],
            dosage_unit=drug[3],
            usage=drug[4],
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    return records


def save_to_csv(records: List[HisOrderRecord], output_path: str):
    """保存记录到CSV文件"""
    fieldnames = [
        "doctor_id", "department_code", "department_name",
        "patient_id", "visit_id", "patient_type",
        "drug_code", "drug_name", "dosage", "dosage_unit", "usage",
        "order_time", "dispense_time"
    ]

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))


def validate_data(records: List[HisOrderRecord]):
    """验证数据生成正确性"""
    import pandas as pd

    df = pd.DataFrame([asdict(r) for r in records])

    print(f"\n{'='*60}")
    print("数据验证统计")
    print(f"{'='*60}")
    print(f"总记录数: {len(records)}")
    print(f"医生数: {df['doctor_id'].nunique()}")
    print(f"患者数: {df['patient_id'].nunique()}")
    print(f"科室数: {df['department_code'].nunique()}")

    print(f"\n各科室开药量分布:")
    dept_stats = df.groupby("department_name").size().sort_values(ascending=False)
    print(dept_stats)

    print(f"\n药品使用频次 TOP 10:")
    drug_stats = df.groupby("drug_name").size().sort_values(ascending=False).head(10)
    print(drug_stats)

    print(f"\n患者类型分布:")
    print(df["patient_type"].value_counts())

    # 检查异常数据
    print(f"\n{'='*60}")
    print("异常模式检查")
    print(f"{'='*60}")

    # 检查跨科室开药（特定医生帮内分泌科患者开二甲双胍）
    cross_dept = df[(df["doctor_id"] == "DR0101") & (df["drug_code"] == "DRUG003")]
    print(f"异常1 - DR0101帮内分泌科患者开二甲双胍: {len(cross_dept)} 条")

    # 检查单一医生大量开同一药品
    dr001_drugs = df[df["doctor_id"] == "DR0201"]
    print(f"异常2 - DR0201(神经内科)阿司匹林处方量: {len(dr001_drugs)} 条")

    # 检查发药时间异常
    df["order_dt"] = pd.to_datetime(df["order_time"])
    df["dispense_dt"] = pd.to_datetime(df["dispense_time"])
    df["delay_hours"] = (df["dispense_dt"] - df["order_dt"]).dt.total_seconds() / 3600

    early_dispense = df[df["delay_hours"] < 0]
    long_delay = df[df["delay_hours"] > 48]
    print(f"异常3a - 发药时间早于开方时间: {len(early_dispense)} 条")
    print(f"异常3b - 发药延迟超过48小时: {len(long_delay)} 条")

    print(f"\n{'='*60}")


def main():
    """主函数：生成完整模拟数据集"""
    print("开始生成 HIS 医嘱模拟数据...")

    # 生成基础数据
    doctors = generate_doctors()
    patients = generate_patients(500)

    print(f"生成医生: {len(doctors)} 名")
    print(f"生成患者: {len(patients)} 名")

    # 生成基础正常数据
    records = generate_base_orders(doctors, patients, base_count=2000)
    print(f"生成基础正常数据: {len(records)} 条")

    # 注入异常模式
    records = inject_anomaly_type1(records, doctors, patients)
    print(f"注入异常模式1后: {len(records)} 条")

    records = inject_anomaly_type2(records, doctors)
    print(f"注入异常模式2后: {len(records)} 条")

    records = inject_anomaly_type3(records, doctors, patients)
    print(f"注入异常模式3后: {len(records)} 条")

    # 保存数据
    output_path = "prescription-anomaly-radar/data/his_orders.csv"
    save_to_csv(records, output_path)
    print(f"\n数据已保存到: {output_path}")

    # 验证数据
    validate_data(records)

    print("\n模拟数据生成完成！")


if __name__ == "__main__":
    main()
