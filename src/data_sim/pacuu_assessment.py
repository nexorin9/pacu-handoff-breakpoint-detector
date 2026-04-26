"""
PACU入室护理评估单模拟器
生成患者入室评估内容：意识状态GCS评分、心率、血压、血氧、呼吸频率、镇痛泵设置、特殊情况备注
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


class PACUAssessmentSimulator:
    """PACU入室护理评估单模拟器"""

    # GCS评分选项
    GCS_EYE = [4, 3, 2, 1]  # 睁眼
    GCS_VERBAL = [5, 4, 3, 2, 1]  # 语言
    GCS_MOTOR = [6, 5, 4, 3, 2, 1]  # 运动

    def __init__(self, seed: int = 43):
        self.seed = seed
        random.seed(seed)

    def generate_gcs(self) -> int:
        """生成格拉斯哥评分"""
        return (
            random.choice(self.GCS_EYE)
            + random.choice(self.GCS_VERBAL)
            + random.choice(self.GCS_MOTOR)
        )

    def generate_normal_assessment(self) -> dict[str, Any]:
        """生成正常评估数据"""
        return {
            "gcs": self.generate_gcs(),
            "heart_rate": random.randint(60, 100),
            "blood_pressure_systolic": random.randint(100, 140),
            "blood_pressure_diastolic": random.randint(60, 90),
            "spo2": random.uniform(95, 100),
            "respiratory_rate": random.randint(12, 20),
            "analgesia_pump": {
                "mode": random.choice(["PCIA", "PCEA", "PNB"]),
                "bolus_dose": random.randint(2, 6),
                "background_dose": random.uniform(0.5, 2.0),
            },
            "special_notes": random.choice([
                "无特殊",
                "术后恶心呕吐史",
                "高血压病史",
                "糖尿病史",
                "无特殊",
            ]),
        }

    def inject_missing_fields(self, assessment: dict, missing_fields: list[str]) -> dict:
        """注入缺失字段（信息断点场景）"""
        result = assessment.copy()
        for field in missing_fields:
            if field in result:
                del result[field]
            elif field in result.get("analgesia_pump", {}):
                del result["analgesia_pump"][field]
        return result

    def generate_patient_record(
        self, patient_id: str, surgery_id: str, in_time: datetime
    ) -> dict[str, Any]:
        """生成单个患者的PACU入室评估单"""
        # 15%概率存在缺失字段
        has_missing = random.random() < 0.15

        assessment = self.generate_normal_assessment()

        if has_missing:
            possible_missing = [
                ["gcs"],
                ["special_notes"],
                ["heart_rate"],
                ["spo2"],
                ["analgesia_pump", "bolus_dose"],
                ["blood_pressure_systolic", "blood_pressure_diastolic"],
            ]
            missing_fields = random.choice(possible_missing)
            assessment = self.inject_missing_fields(assessment, missing_fields)

        return {
            "patient_id": patient_id,
            "surgery_id": surgery_id,
            "in_time": in_time.isoformat(),
            "assessment": assessment,
            "has_missing_fields": has_missing,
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
            # PACU入室时间在手麻出室后0-10分钟
            in_time = base_time - timedelta(minutes=random.randint(1, 10))
            records.append(self.generate_patient_record(patient_id, surgery_id, in_time))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)

        return records


if __name__ == "__main__":
    sim = PACUAssessmentSimulator()
    records = sim.generate(100, "data/pacu_assessment.json")
    print(f"生成 {len(records)} 条PACU入室评估单")
