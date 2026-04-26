"""
HIS计费节点模拟器
生成关键计费节点时间戳：麻醉开始、手术开始、手术结束、麻醉结束、出手术室、入PACU、手术室结算
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


class HISBillingSimulator:
    """HIS计费节点模拟器"""

    def __init__(self, seed: int = 44):
        self.seed = seed
        random.seed(seed)

    def generate_normal_sequence(self, base_time: datetime) -> dict[str, Any]:
        """生成正常节点序列"""
        # 相对base_time的时间偏移（分钟）
        offsets = {
            "anesthesia_start": 0,
            "surgery_start": random.randint(5, 15),
            "surgery_end": random.randint(60, 180),
            "anesthesia_end": 0,  # 手术结束后立即
            "out_or": 0,  # 出手术室
            "in_pacu": random.randint(3, 10),  # 入PACU
            "or_settlement": random.randint(10, 30),  # 手术室结算
        }

        surgery_end_offset = offsets["surgery_end"]
        offsets["anesthesia_end"] = surgery_end_offset + random.randint(5, 15)
        offsets["out_or"] = offsets["anesthesia_end"] + random.randint(1, 5)

        result = {}
        for node, offset in offsets.items():
            if offset == 0:
                offset = surgery_end_offset + random.randint(5, 15) if node == "anesthesia_end" else 0
                if node == "out_or":
                    offset = offsets["anesthesia_end"] + random.randint(1, 5)
            result[node] = (base_time + timedelta(minutes=offset)).isoformat()

        return result

    def inject_anomaly(self, sequence: dict[str, Any], anomaly_type: str) -> dict[str, Any]:
        """注入异常：节点缺失或时间倒置"""
        result = sequence.copy()

        if anomaly_type == "missing_node":
            # 删除一个节点
            node_to_remove = random.choice(["or_settlement", "in_pacu", "out_or"])
            if node_to_remove in result:
                del result[node_to_remove]

        elif anomaly_type == "time_reversal":
            # 交换两个节点的时间
            nodes = list(result.keys())
            if len(nodes) >= 2:
                n1, n2 = random.sample(nodes, 2)
                result[n1], result[n2] = result[n2], result[n1]

        elif anomaly_type == "delay":
            # 某个节点延迟超过30分钟
            node_to_delay = random.choice(["or_settlement", "in_pacu"])
            if node_to_delay in result:
                original = datetime.fromisoformat(result[node_to_delay])
                result[node_to_delay] = (original + timedelta(minutes=random.randint(35, 60))).isoformat()

        return result

    def generate_patient_record(self, patient_id: str, surgery_id: str, base_time: datetime) -> dict[str, Any]:
        """生成单个患者的HIS计费节点"""
        sequence = self.generate_normal_sequence(base_time)

        # 20%概率注入异常
        has_anomaly = random.random() < 0.2
        anomaly_type = None
        if has_anomaly:
            anomaly_type = random.choice(["missing_node", "time_reversal", "delay"])
            sequence = self.inject_anomaly(sequence, anomaly_type)

        return {
            "patient_id": patient_id,
            "surgery_id": surgery_id,
            "billing_nodes": sequence,
            "has_anomaly": has_anomaly,
            "anomaly_type": anomaly_type,
        }

    def generate(
        self, num_records: int = 100, output_path: str | Path | None = None, base_time: datetime | None = None
    ) -> list[dict]:
        """生成多条模拟记录"""
        if base_time is None:
            base_time = datetime.now()

        records = []
        for i in range(num_records):
            patient_id = f"P{10000 + i:05d}"
            surgery_id = f"S{20000 + i:05d}"
            # 手术结束时间在过去1小时内
            surgery_end = base_time - timedelta(minutes=random.randint(10, 60))
            records.append(self.generate_patient_record(patient_id, surgery_id, surgery_end))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)

        return records


if __name__ == "__main__":
    sim = HISBillingSimulator()
    records = sim.generate(100, "data/his_billing.json")
    print(f"生成 {len(records)} 条HIS计费节点数据")
