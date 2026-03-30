#!/usr/bin/env python3
"""
生成示例数据集脚本
创建 sample_orders.csv (1000条正常数据) 和 anomalous_sample.csv (100条异常数据)
"""

import sys
import os
import random
import csv
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import List, Dict

# 添加父目录到路径以便导入 data_generator 的配置
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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


@dataclass
class HisOrderRecord:
    """HIS 医嘱记录数据结构"""
    doctor_id: str
    department_code: str
    department_name: str
    patient_id: str
    visit_id: str
    patient_type: str
    drug_code: str
    drug_name: str
    dosage: float
    dosage_unit: str
    usage: str
    order_time: str
    dispense_time: str


def generate_doctors():
    """生成医生列表"""
    doctors = []
    for dept_code, dept_name in DEPARTMENTS:
        for i in range(1, 6):
            doctors.append({
                "doctor_id": f"DR{dept_code[1:]}{i:02d}",
                "department_code": dept_code,
                "department_name": dept_name,
            })
    return doctors


def generate_patients(num_patients=300):
    """生成患者列表"""
    patients = []
    for i in range(1, num_patients + 1):
        patient_type = random.choices(["门诊", "住院"], weights=[70, 30])[0]
        if patient_type == "门诊":
            visit_id = f"M{i:06d}"
        else:
            visit_id = f"I{i:06d}"
        dept = random.choice(DEPARTMENTS)
        patients.append({
            "patient_id": f"P{i:06d}",
            "visit_id": visit_id,
            "patient_type": patient_type,
            "primary_department": dept[0],
        })
    return patients


def generate_sample_orders(doctors, patients, count=1000):
    """生成正常示例数据"""
    records = []
    base_date = datetime(2024, 1, 1, 8, 0, 0)

    for _ in range(count):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        order_time = base_date + timedelta(
            days=random.randint(0, 89),
            hours=random.randint(8, 17),
            minutes=random.randint(0, 59)
        )

        # 正常情况下，发药延迟 30-120 分钟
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


def generate_anomalous_orders(doctors, patients, count=100):
    """生成异常示例数据"""
    records = []
    base_date = datetime(2024, 3, 1, 9, 0, 0)

    # 异常类型1: 医生跨科开药 (40条)
    # D01心内科医生帮D05内分泌科患者开二甲双胍
    target_doctor = next(d for d in doctors if d["department_code"] == "D01")
    target_drug = next(d for d in DRUGS if d[0] == "DRUG003")

    for i in range(40):
        patient = random.choice(patients)
        order_time = base_date + timedelta(days=i, hours=random.randint(9, 15))
        dispense_time = order_time + timedelta(minutes=60)

        record = HisOrderRecord(
            doctor_id=target_doctor["doctor_id"],
            department_code=target_doctor["department_code"],
            department_name=target_doctor["department_name"],
            patient_id=patient["patient_id"],
            visit_id=patient["visit_id"],
            patient_type="门诊",
            drug_code=target_drug[0],
            drug_name=target_drug[1],
            dosage="500mg",
            dosage_unit="片",
            usage="口服",
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    # 异常类型2: 单一医生大量开同一药品 (30条)
    target_doctor2 = next(d for d in doctors if d["department_code"] == "D02")
    target_drug2 = next(d for d in DRUGS if d[0] == "DRUG001")

    for i in range(30):
        order_time = base_date + timedelta(days=i + 10, hours=random.randint(9, 16))
        dispense_time = order_time + timedelta(minutes=45)

        record = HisOrderRecord(
            doctor_id=target_doctor2["doctor_id"],
            department_code=target_doctor2["department_code"],
            department_name=target_doctor2["department_name"],
            patient_id=f"P{90000 + i:06d}",
            visit_id=f"M{90000 + i:06d}",
            patient_type="门诊",
            drug_code=target_drug2[0],
            drug_name=target_drug2[1],
            dosage="100mg",
            dosage_unit="片",
            usage="口服",
            order_time=order_time.strftime("%Y-%m-%d %H:%M:%S"),
            dispense_time=dispense_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        records.append(record)

    # 异常类型3a: 发药时间早于开方时间 (10条)
    for i in range(10):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        order_time = base_date + timedelta(days=i + 40, hours=10)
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

    # 异常类型3b: 发药延迟超过48小时 (20条)
    for i in range(20):
        doctor = random.choice(doctors)
        patient = random.choice(patients)
        drug = random.choice(DRUGS)

        order_time = base_date + timedelta(days=i + 50, hours=8)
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


def save_to_csv(records, output_path):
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

    print(f"已生成: {output_path} ({len(records)} 条记录)")


def main():
    print("=" * 60)
    print("开始生成示例数据集...")
    print("=" * 60)

    # 生成基础数据
    doctors = generate_doctors()
    patients = generate_patients(300)

    print(f"医生数: {len(doctors)}")
    print(f"患者数: {len(patients)}")

    # 生成正常示例数据
    print("\n--- 生成 sample_orders.csv (正常数据) ---")
    sample_orders = generate_sample_orders(doctors, patients, count=1000)
    sample_output = "data/sample_orders.csv"
    save_to_csv(sample_orders, sample_output)

    # 生成异常示例数据
    print("\n--- 生成 anomalous_sample.csv (异常数据) ---")
    anomalous_orders = generate_anomalous_orders(doctors, patients, count=100)
    anomalous_output = "data/anomalous_sample.csv"
    save_to_csv(anomalous_orders, anomalous_output)

    # 验证数据
    print("\n" + "=" * 60)
    print("数据验证")
    print("=" * 60)

    import pandas as pd

    df_sample = pd.DataFrame([asdict(r) for r in sample_orders])
    df_anomalous = pd.DataFrame([asdict(r) for r in anomalous_orders])

    print("\n【sample_orders.csv 统计】")
    print(f"  总记录数: {len(df_sample)}")
    print(f"  医生数: {df_sample['doctor_id'].nunique()}")
    print(f"  患者数: {df_sample['patient_id'].nunique()}")
    print(f"  科室数: {df_sample['department_code'].nunique()}")

    print("\n【anomalous_sample.csv 统计】")
    print(f"  总记录数: {len(df_anomalous)}")
    print(f"  医生数: {df_anomalous['doctor_id'].nunique()}")

    # 检查异常类型
    print("\n【异常类型分布】")
    cross_dept = df_anomalous[
        (df_anomalous["doctor_id"] == "DR0101") &
        (df_anomalous["drug_code"] == "DRUG003")
    ]
    print(f"  跨科开药 (D01医生帮内分泌科开二甲双胍): {len(cross_dept)} 条")

    single_doctor_drug = df_anomalous[
        (df_anomalous["doctor_id"] == "DR0201") &
        (df_anomalous["drug_code"] == "DRUG001")
    ]
    print(f"  单一医生大量开药 (D02医生开阿司匹林): {len(single_doctor_drug)} 条")

    df_anomalous["order_dt"] = pd.to_datetime(df_anomalous["order_time"])
    df_anomalous["dispense_dt"] = pd.to_datetime(df_anomalous["dispense_time"])
    df_anomalous["delay_hours"] = (df_anomalous["dispense_dt"] - df_anomalous["order_dt"]).dt.total_seconds() / 3600

    early_dispense = df_anomalous[df_anomalous["delay_hours"] < 0]
    print(f"  发药时间早于开方时间: {len(early_dispense)} 条")

    long_delay = df_anomalous[df_anomalous["delay_hours"] > 48]
    print(f"  发药延迟超过48小时: {len(long_delay)} 条")

    print("\n" + "=" * 60)
    print("示例数据集生成完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()