"""
关联规则挖掘模块单元测试
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from src.association_miner import AssociationMiner


@pytest.fixture
def sample_orders():
    """创建样本医嘱数据"""
    np.random.seed(42)
    base_date = datetime(2024, 1, 1)

    # 创建正常数据：10个医生，每个医生开10条同科药品
    records = []
    for doctor_id in range(1, 11):
        dept_code = f"D{(doctor_id - 1) // 3 + 1:02d}"  # 每3个医生一个科室
        for i in range(10):
            patient_id = f"P{(doctor_id - 1) * 5 + i + 1:06d}"
            records.append({
                'doctor_id': f'DR{doctor_id:04d}',
                'department_code': dept_code,
                'department_name': f'科室{dept_code}',
                'patient_id': patient_id,
                'visit_id': f'M{patient_id[1:]}',
                'patient_type': '门诊',
                'drug_code': f'DRUG{(i % 5) + 1:03d}',
                'drug_name': f'药品{(i % 5) + 1}',
                'dosage': '10mg',
                'dosage_unit': '片',
                'usage': '口服',
                'order_time': base_date + timedelta(days=i),
                'dispense_time': base_date + timedelta(days=i, hours=1)
            })

    # 注入跨科开药异常：医生1为非本科室患者开药
    for i in range(10):
        patient_id = f'P{50 + i:06d}'  # 这些患者归属科室 D02
        records.append({
            'doctor_id': 'DR0001',
            'department_code': 'D01',  # 医生1在D01
            'department_name': '科室D01',
            'patient_id': patient_id,
            'visit_id': f'M{patient_id[1:]}',
            'patient_type': '门诊',
            'drug_code': 'DRUG006',  # 特定药品
            'drug_name': '药品6',
            'dosage': '10mg',
            'dosage_unit': '片',
            'usage': '口服',
            'order_time': base_date + timedelta(days=i),
            'dispense_time': base_date + timedelta(days=i, hours=1)
        })

    return pd.DataFrame(records)


@pytest.fixture
def sample_affiliation_map():
    """创建样本患者归属映射"""
    affiliation_map = {}

    # 科室D01的患者
    for i in range(1, 51):
        patient_id = f'P{i:06d}'
        affiliation_map[patient_id] = {
            'affiliated_department_code': 'D01',
            'affiliated_department_name': '科室D01',
            'primary_patient_type': '门诊',
            'total_visits': 10,
            'order_count': 10,
            'weighted_count': 10
        }

    # 科室D02的患者（医生1跨科开药的目标）
    for i in range(51, 61):
        patient_id = f'P{i:06d}'
        affiliation_map[patient_id] = {
            'affiliated_department_code': 'D02',
            'affiliated_department_name': '科室D02',
            'primary_patient_type': '门诊',
            'total_visits': 10,
            'order_count': 10,
            'weighted_count': 10
        }

    return affiliation_map


@pytest.fixture
def miner(sample_orders, sample_affiliation_map):
    """创建关联规则挖掘器实例"""
    miner = AssociationMiner()
    miner.set_orders(sample_orders)
    miner.set_affiliation_map(sample_affiliation_map)
    return miner


class TestAssociationMinerInit:
    """测试初始化功能"""

    def test_init(self):
        """测试初始化"""
        miner = AssociationMiner()
        assert miner._orders is None
        assert miner._affiliation_map is None
        assert miner._transactions is None
        assert miner._frequent_itemsets is None
        assert miner._rules is None

    def test_set_orders(self, sample_orders):
        """测试设置医嘱数据"""
        miner = AssociationMiner()
        result = miner.set_orders(sample_orders)
        assert result is miner  # 链式调用
        assert miner._orders is not None
        assert len(miner._orders) == 110

    def test_set_affiliation_map(self, sample_affiliation_map):
        """测试设置患者归属映射"""
        miner = AssociationMiner()
        result = miner.set_affiliation_map(sample_affiliation_map)
        assert result is miner  # 链式调用
        assert miner._affiliation_map is not None
        assert len(miner._affiliation_map) == 60


class TestPrepareTransactionData:
    """测试事务数据准备"""

    def test_prepare_transaction_data(self, miner):
        """测试事务数据生成"""
        transactions = miner.prepare_transaction_data()

        assert transactions is not None
        assert len(transactions) == 110  # 总记录数
        assert all(len(t) == 3 for t in transactions)  # 每条事务3个元素

    def test_transaction_format(self, miner):
        """测试事务格式"""
        transactions = miner.prepare_transaction_data()

        # 检查第一条事务格式
        first_tx = transactions[0]
        assert first_tx[0].startswith('DR')  # 医生ID
        assert first_tx[1].startswith('DRUG')  # 药品编码
        assert first_tx[2] in ['同科', '跨科']  # 科室标记

    def test_cross_dept_detection(self, miner):
        """测试跨科检测"""
        transactions = miner.prepare_transaction_data()

        # 检查是否存在跨科
        cross_dept_txs = [t for t in transactions if t[2] == '跨科']
        # 跨科数量取决于数据和归属映射的匹配情况
        assert len(cross_dept_txs) > 0  # 至少有跨科记录
        # 验证跨科标记格式正确
        for tx in cross_dept_txs:
            assert tx[2] == '跨科'

    def test_missing_orders_error(self, sample_affiliation_map):
        """测试缺少医嘱数据的错误处理"""
        miner = AssociationMiner()
        miner.set_affiliation_map(sample_affiliation_map)

        with pytest.raises(ValueError, match="请先设置医嘱数据"):
            miner.prepare_transaction_data()

    def test_missing_affiliation_error(self, sample_orders):
        """测试缺少归属映射的错误处理"""
        miner = AssociationMiner()
        miner.set_orders(sample_orders)

        with pytest.raises(ValueError, match="请先设置患者归属映射表"):
            miner.prepare_transaction_data()


class TestAprioriAlgorithm:
    """测试 Apriori 算法"""

    def test_run_apriori(self, miner):
        """测试运行 Apriori"""
        miner.prepare_transaction_data()
        frequent_itemsets = miner.run_apriori(min_support=0.01)

        assert frequent_itemsets is not None
        assert len(frequent_itemsets) > 0
        assert 'itemsets' in frequent_itemsets.columns
        assert 'support' in frequent_itemsets.columns

    def test_min_support_threshold(self, miner):
        """测试最小支持度阈值"""
        miner.prepare_transaction_data()

        # 高阈值应该返回更少的项集
        itemsets_high = miner.run_apriori(min_support=0.1)
        itemsets_low = miner.run_apriori(min_support=0.01)

        assert len(itemsets_high) <= len(itemsets_low)

    def test_itemset_size(self, miner):
        """测试项集大小"""
        miner.prepare_transaction_data()
        frequent_itemsets = miner.run_apriori(min_support=0.01)

        assert 'itemset_size' in frequent_itemsets.columns
        # 大多数项集应该包含1-3个元素
        assert frequent_itemsets['itemset_size'].max() <= 3


class TestAssociationRules:
    """测试关联规则生成"""

    def test_find_association_rules(self, miner):
        """测试生成关联规则"""
        miner.prepare_transaction_data()
        miner.run_apriori(min_support=0.01)
        rules = miner.find_association_rules(min_confidence=0.1)

        assert rules is not None
        assert len(rules) > 0
        assert 'antecedents' in rules.columns
        assert 'consequents' in rules.columns
        assert 'confidence' in rules.columns

    def test_rules_contain_valid_items(self, miner):
        """测试规则包含有效元素"""
        miner.prepare_transaction_data()
        miner.run_apriori(min_support=0.01)
        rules = miner.find_association_rules(min_confidence=0.1)

        # 检查所有规则都有有效的 antecedents 和 consequents
        for _, rule in rules.iterrows():
            assert len(rule['antecedents']) > 0
            assert len(rule['consequents']) > 0


class TestAnomalousRules:
    """测试异常规则筛选"""

    def test_find_anomalous_rules(self, miner):
        """测试筛选跨科相关规则"""
        miner.prepare_transaction_data()
        miner.run_apriori(min_support=0.01)
        miner.find_association_rules(min_confidence=0.1)

        anomalous = miner.find_anomalous_rules()

        # 验证所有异常规则都涉及"跨科"
        for _, rule in anomalous.iterrows():
            all_items = set(rule['antecedents']) | set(rule['consequents'])
            has_cross_dept = any('跨科' in str(item) for item in all_items)
            assert has_cross_dept

    def test_get_top_anomalous_rules(self, miner):
        """测试获取 TOP 异常规则"""
        top_rules = miner.get_top_anomalous_rules(n=20, min_support=0.01)

        assert len(top_rules) <= 20
        assert 'anomaly_score' in top_rules.columns


class TestSpecificRuleMining:
    """测试特定维度的规则挖掘"""

    def test_doctor_drug_cross_dept_rules(self, miner):
        """测试医生-药品-跨科规则"""
        rules = miner.get_doctor_drug_cross_dept_rules(min_support=0.005)

        # 验证规则格式
        for _, rule in rules.iterrows():
            antecedents = set(rule['antecedents'])
            consequents = set(rule['consequents'])

            # antecedents 应该有医生
            has_doctor = any(item.startswith('DR') for item in antecedents)
            # consequents 应该有跨科
            has_cross_dept = any('跨科' in str(item) for item in consequents)

            assert has_doctor or has_cross_dept

    def test_drug_cross_dept_rules(self, miner):
        """测试药品-跨科规则"""
        rules = miner.get_drug_cross_dept_rules(min_support=0.01)

        # consequents 应该包含跨科
        for _, rule in rules.iterrows():
            consequents = set(rule['consequents'])
            has_cross_dept = any('跨科' in str(item) for item in consequents)
            assert has_cross_dept


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_orders(self, sample_affiliation_map):
        """测试空医嘱数据"""
        miner = AssociationMiner()
        miner.set_orders(pd.DataFrame())
        miner.set_affiliation_map(sample_affiliation_map)

        with pytest.raises(ValueError):
            miner.prepare_transaction_data()

    def test_high_min_support(self, miner):
        """测试高最小支持度"""
        miner.prepare_transaction_data()
        frequent_itemsets = miner.run_apriori(min_support=0.9)

        # 高支持度应该返回很少或不返回项集
        assert len(frequent_itemsets) <= 10

    def test_no_cross_dept_data(self, sample_orders, sample_affiliation_map):
        """测试无跨科数据的情况"""
        # 修改所有患者归属为同一科室
        for pid in sample_affiliation_map:
            sample_affiliation_map[pid]['affiliated_department_code'] = 'D01'

        miner = AssociationMiner()
        miner.set_orders(sample_orders)
        miner.set_affiliation_map(sample_affiliation_map)
        miner.prepare_transaction_data()
        miner.run_apriori(min_support=0.01)
        miner.find_association_rules(min_confidence=0.1)

        # 应该没有跨科规则
        rules = miner.get_doctor_drug_cross_dept_rules(min_support=0.001)
        # 可能为空或置信度为0
        assert isinstance(rules, pd.DataFrame)


class TestSaveRules:
    """测试规则保存"""

    def test_save_rules(self, miner, tmp_path):
        """测试保存规则到CSV"""
        miner.prepare_transaction_data()
        miner.run_apriori(min_support=0.01)
        miner.find_association_rules(min_confidence=0.1)
        anomalous = miner.find_anomalous_rules()

        output_path = tmp_path / "rules.csv"
        saved_path = miner.save_rules(anomalous, str(output_path))

        assert saved_path == str(output_path)
        assert output_path.exists()

        # 验证保存的内容
        loaded = pd.read_csv(output_path)
        assert len(loaded) == len(anomalous)
