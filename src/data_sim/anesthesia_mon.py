"""
手麻末段监护数据模拟器
生成手麻系统末段监护数据：患者ID、手术ID、出室时间戳、末段5分钟趋势数据
"""

import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any


class AnesthesiaMonitorSimulator:
    """手麻末段监护数据模拟器"""

    def __init__(self, seed: int = 42):
        self.seed = seed
        random.seed(seed)

    def generate_trend(
        self,
        base_value: float,
        amplitude: float,
        period: int,
        noise_scale: float,
        points: int = 30,
    ) -> list[float]:
        """生成正弦波+噪声的趋势数据"""
        return [
            base_value
            + amplitude * (0.5 + 0.5 * math.sin((i % period) / period * 2 * 3.14159))
            + random.gauss(0, noise_scale)
            for i in range(points)
        ]

    def inject_sharp_drop(
        self, values: list[float], drop_start: int, drop_magnitude: float
    ) -> list[float]:
        """注入趋势断崖（EWMA偏离场景）"""
        result = values.copy()
        for i in range(drop_start, len(result)):
            result[i] -= drop_magnitude * (1 + random.gauss(0, 0.1))
        return result

    def generate_patient_record(self, patient_id: str, surgery_id: str) -> dict[str, Any]:
        """生成单个患者的监护数据"""
        # 基础生命体征
        hr_base = random.uniform(60, 90)
        bp_sys_base = random.uniform(110, 130)
        bp_dia_base = random.uniform(70, 85)
        spo2_base = random.uniform(96, 100)
        rr_base = random.uniform(12, 18)
        tv_base = random.uniform(400, 600)

        # 末段5分钟趋势（每6秒一个点 = 50个点，约5分钟）
        num_points = 50

        hr_trend = self.generate_trend(hr_base, 5, 10, 2, num_points)
        bp_sys_trend = self.generate_trend(bp_sys_base, 8, 12, 3, num_points)
        bp_dia_trend = self.generate_trend(bp_dia_base, 5, 12, 2, num_points)
        spo2_trend = self.generate_trend(spo2_base, 1, 15, 0.5, num_points)
        rr_trend = self.generate_trend(rr_base, 2, 8, 0.5, num_points)
        tv_trend = self.generate_trend(tv_base, 30, 10, 10, num_points)

        # 10%概率注入断崖
        has_anomaly = random.random() < 0.1
        if has_anomaly:
            drop_idx = random.randint(20, 40)
            drop_magnitude = random.uniform(15, 30)
            hr_trend = self.inject_sharp_drop(hr_trend, drop_idx, drop_magnitude)
            drop_magnitude = random.uniform(20, 40)
            bp_sys_trend = self.inject_sharp_drop(bp_sys_trend, drop_idx, drop_magnitude)

        # 出室时间
        out_time = datetime.now() - timedelta(minutes=random.randint(1, 30))

        return {
            "patient_id": patient_id,
            "surgery_id": surgery_id,
            "out_time": out_time.isoformat(),
            "trend_data": {
                "heart_rate": hr_trend,
                "blood_pressure_systolic": bp_sys_trend,
                "blood_pressure_diastolic": bp_dia_trend,
                "spo2": spo2_trend,
                "respiratory_rate": rr_trend,
                "tidal_volume": tv_trend,
            },
            "has_trend_break": has_anomaly,
        }

    def generate(self, num_records: int = 100, output_path: str | Path | None = None) -> list[dict]:
        """生成多条模拟记录"""
        records = []
        for i in range(num_records):
            patient_id = f"P{10000 + i:05d}"
            surgery_id = f"S{20000 + i:05d}"
            records.append(self.generate_patient_record(patient_id, surgery_id))

        if output_path:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)

        return records


if __name__ == "__main__":
    sim = AnesthesiaMonitorSimulator()
    records = sim.generate(100, "data/anesthesia_mon.json")
    print(f"生成 {len(records)} 条手麻末段监护数据")
