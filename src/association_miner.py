"""
关联规则挖掘模块
使用 Apriori 算法从 HIS 医嘱数据中挖掘「医生+药品+目标科室」的关联规则
"""

import pandas as pd
from typing import Optional, List, Dict
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder


class AssociationMiner:
    """关联规则挖掘器，用于发现异常开药模式"""

    def __init__(self):
        self._orders: Optional[pd.DataFrame] = None
        self._affiliation_map: Optional[Dict[str, Dict]] = None
        self._transactions: Optional[List[List[str]]] = None
        self._frequent_itemsets: Optional[pd.DataFrame] = None
        self._rules: Optional[pd.DataFrame] = None
        self._cross_dept_mask: Optional[pd.Series] = None

    def set_orders(self, orders: pd.DataFrame) -> 'AssociationMiner':
        """
        设置医嘱数据

        Args:
            orders: 医嘱 DataFrame

        Returns:
            self: 返回自身以支持链式调用
        """
        self._orders = orders.copy()
        self._transactions = None
        self._frequent_itemsets = None
        self._rules = None
        return self

    def set_affiliation_map(self, affiliation_map: Dict[str, Dict]) -> 'AssociationMiner':
        """
        设置患者归属科室映射表

        Args:
            affiliation_map: 患者ID -> 归属科室信息

        Returns:
            self: 返回自身以支持链式调用
        """
        self._affiliation_map = affiliation_map
        return self

    def prepare_transaction_data(
        self,
        orders: Optional[pd.DataFrame] = None,
        affiliation_map: Optional[Dict[str, Dict]] = None
    ) -> List[List[str]]:
        """
        将医嘱数据转换为事务格式（优化版：使用向量化操作）

        事务格式：[医生ID, 药品编码, 目标科室是否归属本科室]
        - 医生ID: DR + 工号
        - 药品编码: DRUG + 药品编号
        - 目标科室是否归属本科室: "同科" 或 "跨科"

        Args:
            orders: 医嘱 DataFrame（可选）
            affiliation_map: 患者归属映射表（可选）

        Returns:
            List[List[str]]: 事务列表
        """
        if orders is not None:
            self._orders = orders.copy()
        if affiliation_map is not None:
            self._affiliation_map = affiliation_map

        if self._orders is None:
            raise ValueError("请先设置医嘱数据 (set_orders)")

        if self._affiliation_map is None:
            raise ValueError("请先设置患者归属映射表 (set_affiliation_map)")

        if len(self._orders) == 0:
            raise ValueError("医嘱数据为空")

        orders = self._orders.copy()

        # 创建患者归属科室 lookup（使用 Series 提升性能）
        patient_affiliated_dept = pd.Series({
            pid: info['affiliated_department_code']
            for pid, info in self._affiliation_map.items()
        })

        # 向量化操作：添加患者归属科室列
        orders['patient_affiliated_dept'] = orders['patient_id'].map(patient_affiliated_dept)

        # 向量化操作：判断是否跨科室开药
        orders['is_cross_dept'] = (
            orders['department_code'] != orders['patient_affiliated_dept']
        )

        # 保存跨科标记
        self._cross_dept_mask = orders['is_cross_dept']

        # 向量化创建事务列表（避免 iterrows，使用 zip）
        doctor_ids = orders['doctor_id'].astype(str).tolist()
        drug_codes = orders['drug_code'].astype(str).tolist()
        dept_labels = orders['is_cross_dept'].map({True: "跨科", False: "同科"}).tolist()

        # 使用 zip 直接组合，比 iterrows 快 10-100 倍
        transactions = [
            [doctor_id, drug_code, dept_label]
            for doctor_id, drug_code, dept_label in zip(doctor_ids, drug_codes, dept_labels)
        ]

        self._transactions = transactions
        return transactions

    def run_apriori(
        self,
        transactions: Optional[List[List[str]]] = None,
        min_support: float = 0.01
    ) -> pd.DataFrame:
        """
        运行 Apriori 算法

        Args:
            transactions: 事务列表（可选，使用已准备的事务）
            min_support: 最小支持度阈值，默认 0.01

        Returns:
            DataFrame: 频繁项集
        """
        if transactions is not None:
            self._transactions = transactions

        if self._transactions is None:
            raise ValueError("请先准备事务数据 (prepare_transaction_data)")

        # 使用 TransactionEncoder 转换为 one-hot 编码格式
        te = TransactionEncoder()
        te_ary = te.fit(self._transactions).transform(self._transactions)
        df = pd.DataFrame(te_ary, columns=te.columns_)

        # 运行 Apriori 算法
        frequent_itemsets = apriori(df, min_support=min_support, use_colnames=True)

        # 添加 itemset_size 列
        frequent_itemsets['itemset_size'] = frequent_itemsets['itemsets'].apply(len)

        self._frequent_itemsets = frequent_itemsets
        return frequent_itemsets

    def find_association_rules(
        self,
        frequent_itemsets: Optional[pd.DataFrame] = None,
        min_confidence: float = 0.1
    ) -> pd.DataFrame:
        """
        生成关联规则

        Args:
            frequent_itemsets: 频繁项集（可选，使用已计算的）
            min_confidence: 最小置信度阈值，默认 0.1

        Returns:
            DataFrame: 关联规则
        """
        if frequent_itemsets is not None:
            self._frequent_itemsets = frequent_itemsets

        if self._frequent_itemsets is None:
            raise ValueError("请先运行 Apriori 算法 (run_apriori)")

        # 生成关联规则
        rules = association_rules(
            self._frequent_itemsets,
            metric="confidence",
            min_threshold=min_confidence
        )

        # 过滤掉只有一个元素的规则（无法形成有效的蕴含关系）
        rules = rules[rules['antecedents'].apply(len) > 0]
        rules = rules[rules['consequents'].apply(len) > 0]

        self._rules = rules
        return rules

    def find_anomalous_rules(
        self,
        rules: Optional[pd.DataFrame] = None,
        cross_dept_records: Optional[pd.DataFrame] = None
    ) -> pd.DataFrame:
        """
        筛选与跨科开药相关的关联规则

        识别那些 antecedants 或 consequents 包含"跨科"标记的规则，
        这些规则揭示了跨科开药与特定医生或药品之间的关联

        Args:
            rules: 关联规则（可选）
            cross_dept_records: 跨科开药记录（可选）

        Returns:
            DataFrame: 与跨科开药相关的异常规则
        """
        if rules is not None:
            self._rules = rules

        if self._rules is None:
            raise ValueError("请先生成关联规则 (find_association_rules)")

        rules = self._rules.copy()

        # 定义一个函数检查规则是否涉及跨科
        def involves_cross_dept(itemset):
            if isinstance(itemset, frozenset):
                return any("跨科" in str(item) for item in itemset)
            return False

        # 筛选涉及跨科的规则
        anomalous_mask = (
            rules['antecedents'].apply(involves_cross_dept) |
            rules['consequents'].apply(involves_cross_dept)
        )

        anomalous_rules = rules[anomalous_mask].copy()

        # 按置信度降序排列
        anomalous_rules = anomalous_rules.sort_values('confidence', ascending=False)

        return anomalous_rules

    def get_top_anomalous_rules(
        self,
        n: int = 20,
        min_support: float = 0.01,
        min_confidence: float = 0.1
    ) -> pd.DataFrame:
        """
        返回最异常的关联规则

        综合考虑跨科规则、置信度和提升度

        Args:
            n: 返回的规则数量，默认 20
            min_support: 最小支持度
            min_confidence: 最小置信度

        Returns:
            DataFrame: TOP N 异常规则
        """
        # 准备事务数据
        if self._transactions is None:
            self.prepare_transaction_data()

        # 运行 Apriori
        if self._frequent_itemsets is None:
            self.run_apriori(min_support=min_support)

        # 生成关联规则
        if self._rules is None:
            self.find_association_rules(min_confidence=min_confidence)

        # 筛选跨科异常规则
        anomalous = self.find_anomalous_rules()

        if len(anomalous) == 0:
            return pd.DataFrame()

        # 计算异常评分 = 置信度 * 提升度
        anomalous = anomalous.copy()
        anomalous['anomaly_score'] = anomalous['confidence'] * anomalous['lift']

        # 按异常评分降序排列
        anomalous = anomalous.sort_values('anomaly_score', ascending=False)

        # 简化antecedents和consequents的显示格式
        anomalous['antecedents_str'] = anomalous['antecedents'].apply(
            lambda x: ', '.join(sorted(x))
        )
        anomalous['consequents_str'] = anomalous['consequents'].apply(
            lambda x: ', '.join(sorted(x))
        )

        # 返回TOP N
        return anomalous.head(n)

    def get_doctor_drug_cross_dept_rules(
        self,
        min_support: float = 0.005,
        min_confidence: float = 0.1
    ) -> pd.DataFrame:
        """
        获取医生-药品-跨科维度的关联规则

        专门针对形如 {医生ID} -> {药品编码, 跨科} 的规则

        Args:
            min_support: 最小支持度
            min_confidence: 最小置信度

        Returns:
            DataFrame: 医生-药品-跨科关联规则
        """
        # 准备事务数据
        if self._transactions is None:
            self.prepare_transaction_data()

        # 运行 Apriori
        if self._frequent_itemsets is None:
            self.run_apriori(min_support=min_support)

        # 生成关联规则
        if self._rules is None:
            self.find_association_rules(min_confidence=min_confidence)

        rules = self._rules.copy()

        # 筛选 antecedents 包含医生ID，consequents 包含"跨科"的规则
        def has_doctor_antecedent(itemset):
            if isinstance(itemset, frozenset):
                return any(item.startswith("DR") for item in itemset)
            return False

        def has_cross_dept_consequent(itemset):
            if isinstance(itemset, frozenset):
                return any("跨科" in str(item) for item in itemset)
            return False

        doctor_cross_dept_rules = rules[
            rules['antecedents'].apply(has_doctor_antecedent) &
            rules['consequents'].apply(has_cross_dept_consequent)
        ].copy()

        # 按置信度降序排列
        doctor_cross_dept_rules = doctor_cross_dept_rules.sort_values(
            'confidence', ascending=False
        )

        # 简化显示格式
        doctor_cross_dept_rules['antecedents_str'] = doctor_cross_dept_rules['antecedents'].apply(
            lambda x: ', '.join(sorted(x))
        )
        doctor_cross_dept_rules['consequents_str'] = doctor_cross_dept_rules['consequents'].apply(
            lambda x: ', '.join(sorted(x))
        )

        return doctor_cross_dept_rules

    def get_drug_cross_dept_rules(
        self,
        min_support: float = 0.01,
        min_confidence: float = 0.1
    ) -> pd.DataFrame:
        """
        获取药品-跨科维度的关联规则

        识别哪些药品在跨科开药中更常见

        Args:
            min_support: 最小支持度
            min_confidence: 最小置信度

        Returns:
            DataFrame: 药品-跨科关联规则
        """
        # 准备事务数据
        if self._transactions is None:
            self.prepare_transaction_data()

        # 运行 Apriori
        if self._frequent_itemsets is None:
            self.run_apriori(min_support=min_support)

        # 生成关联规则
        if self._rules is None:
            self.find_association_rules(min_confidence=min_confidence)

        rules = self._rules.copy()

        # 筛选 consequents 包含"跨科"的规则
        def has_cross_dept(itemset):
            if isinstance(itemset, frozenset):
                return any("跨科" in str(item) for item in itemset)
            return False

        def has_drug(itemset):
            if isinstance(itemset, frozenset):
                return any(item.startswith("DRUG") for item in itemset)
            return False

        drug_cross_dept_rules = rules[
            rules['consequents'].apply(has_cross_dept) &
            rules['antecedents'].apply(has_drug)
        ].copy()

        # 按置信度降序排列
        drug_cross_dept_rules = drug_cross_dept_rules.sort_values(
            'confidence', ascending=False
        )

        # 简化显示格式
        drug_cross_dept_rules['antecedents_str'] = drug_cross_dept_rules['antecedents'].apply(
            lambda x: ', '.join(sorted(x))
        )
        drug_cross_dept_rules['consequents_str'] = drug_cross_dept_rules['consequents'].apply(
            lambda x: ', '.join(sorted(x))
        )

        return drug_cross_dept_rules

    def save_rules(self, rules: pd.DataFrame, output_path: str) -> str:
        """
        保存关联规则到 CSV 文件

        Args:
            rules: 关联规则 DataFrame
            output_path: 输出文件路径

        Returns:
            str: 保存的文件路径
        """
        from pathlib import Path

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        rules.to_csv(output_path, index=False, encoding='utf-8-sig')
        return str(output_path)
