"""
数据适配层 — 三源数据读取与解析
读取手麻末段数据、PACU入室评估单、HIS计费节点三个JSON文件，
输出统一的Python数据结构（含患者ID对齐、时间戳标准化、缺失值处理）
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class AnesthesiaMonData:
    """手麻末段监护数据统一结构"""
    patient_id: str
    surgery_id: str
    out_time: datetime
    trend_data: dict[str, list[float]]
    has_trend_break: bool


@dataclass
class PACUAssessmentData:
    """PACU入室评估单统一结构"""
    patient_id: str
    surgery_id: str
    in_time: datetime
    assessment: dict[str, Any]
    has_missing_fields: bool


@dataclass
class HISBillingData:
    """HIS计费节点统一结构"""
    patient_id: str
    surgery_id: str
    billing_nodes: dict[str, datetime]
    has_anomaly: bool
    anomaly_type: Optional[str]


@dataclass
class PatientTransfer:
    """患者转运信息统一数据结构"""
    patient_id: str
    surgery_id: str
    anesthesia_mon: Optional[AnesthesiaMonData] = None
    pacu_assessment: Optional[PACUAssessmentData] = None
    his_billing: Optional[HISBillingData] = None
    merged: bool = False
    merge_errors: list[str] = field(default_factory=list)


class AnesthesiaMonParser:
    """手麻末段数据读取解析器"""

    def parse_file(self, file_path: str | Path) -> dict[str, AnesthesiaMonData]:
        """解析手麻数据文件，返回 {patient_id: AnesthesiaMonData}"""
        records = {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"手麻数据文件读取失败: {file_path}, 错误: {e}")
            return records

        for item in data:
            try:
                patient_id = item["patient_id"]
                surgery_id = item["surgery_id"]
                out_time = datetime.fromisoformat(item["out_time"])
                trend_data = item.get("trend_data", {})
                has_trend_break = item.get("has_trend_break", False)

                records[patient_id] = AnesthesiaMonData(
                    patient_id=patient_id,
                    surgery_id=surgery_id,
                    out_time=out_time,
                    trend_data=trend_data,
                    has_trend_break=has_trend_break,
                )
            except (KeyError, ValueError) as e:
                logger.warning(f"手麻数据解析异常: {item}, 错误: {e}")
                continue

        logger.info(f"手麻数据解析完成: {len(records)} 条记录")
        return records

    def parse_dict(self, item: dict[str, Any]) -> Optional[AnesthesiaMonData]:
        """解析单条手麻数据字典"""
        try:
            return AnesthesiaMonData(
                patient_id=item["patient_id"],
                surgery_id=item["surgery_id"],
                out_time=datetime.fromisoformat(item["out_time"]),
                trend_data=item.get("trend_data", {}),
                has_trend_break=item.get("has_trend_break", False),
            )
        except (KeyError, ValueError) as e:
            logger.warning(f"手麻数据字典解析异常: {e}")
            return None


class PACUAssessmentParser:
    """PACU入室评估单读取解析器"""

    def parse_file(self, file_path: str | Path) -> dict[str, PACUAssessmentData]:
        """解析PACU评估单文件，返回 {patient_id: PACUAssessmentData}"""
        records = {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"PACU评估单文件读取失败: {file_path}, 错误: {e}")
            return records

        for item in data:
            try:
                patient_id = item["patient_id"]
                surgery_id = item["surgery_id"]
                in_time = datetime.fromisoformat(item["in_time"])
                assessment = item.get("assessment", {})
                has_missing_fields = item.get("has_missing_fields", False)

                records[patient_id] = PACUAssessmentData(
                    patient_id=patient_id,
                    surgery_id=surgery_id,
                    in_time=in_time,
                    assessment=assessment,
                    has_missing_fields=has_missing_fields,
                )
            except (KeyError, ValueError) as e:
                logger.warning(f"PACU评估单解析异常: {item}, 错误: {e}")
                continue

        logger.info(f"PACU评估单解析完成: {len(records)} 条记录")
        return records

    def parse_dict(self, item: dict[str, Any]) -> Optional[PACUAssessmentData]:
        """解析单条PACU评估单字典"""
        try:
            return PACUAssessmentData(
                patient_id=item["patient_id"],
                surgery_id=item["surgery_id"],
                in_time=datetime.fromisoformat(item["in_time"]),
                assessment=item.get("assessment", {}),
                has_missing_fields=item.get("has_missing_fields", False),
            )
        except (KeyError, ValueError) as e:
            logger.warning(f"PACU评估单字典解析异常: {e}")
            return None


class HISBillingParser:
    """HIS计费节点读取解析器"""

    def parse_file(self, file_path: str | Path) -> dict[str, HISBillingData]:
        """解析HIS计费节点文件，返回 {patient_id: HISBillingData}"""
        records = {}
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"HIS计费节点文件读取失败: {file_path}, 错误: {e}")
            return records

        for item in data:
            try:
                patient_id = item["patient_id"]
                surgery_id = item["surgery_id"]
                billing_nodes_raw = item.get("billing_nodes", {})

                # 转换时间字符串为datetime对象
                billing_nodes = {}
                for node_name, time_str in billing_nodes_raw.items():
                    try:
                        billing_nodes[node_name] = datetime.fromisoformat(time_str)
                    except (ValueError, TypeError):
                        billing_nodes[node_name] = None

                has_anomaly = item.get("has_anomaly", False)
                anomaly_type = item.get("anomaly_type")

                records[patient_id] = HISBillingData(
                    patient_id=patient_id,
                    surgery_id=surgery_id,
                    billing_nodes=billing_nodes,
                    has_anomaly=has_anomaly,
                    anomaly_type=anomaly_type,
                )
            except (KeyError, ValueError) as e:
                logger.warning(f"HIS计费节点解析异常: {item}, 错误: {e}")
                continue

        logger.info(f"HIS计费节点解析完成: {len(records)} 条记录")
        return records

    def parse_dict(self, item: dict[str, Any]) -> Optional[HISBillingData]:
        """解析单条HIS计费节点字典"""
        try:
            billing_nodes_raw = item.get("billing_nodes", {})
            billing_nodes = {}
            for node_name, time_str in billing_nodes_raw.items():
                try:
                    billing_nodes[node_name] = datetime.fromisoformat(time_str)
                except (ValueError, TypeError):
                    billing_nodes[node_name] = None

            return HISBillingData(
                patient_id=item["patient_id"],
                surgery_id=item["surgery_id"],
                billing_nodes=billing_nodes,
                has_anomaly=item.get("has_anomaly", False),
                anomaly_type=item.get("anomaly_type"),
            )
        except (KeyError, ValueError) as e:
            logger.warning(f"HIS计费节点字典解析异常: {e}")
            return None


class DataMerger:
    """三源数据合并器"""

    def __init__(self):
        self.anesthesia_parser = AnesthesiaMonParser()
        self.pacu_parser = PACUAssessmentParser()
        self.his_parser = HISBillingParser()

    def load_data(
        self,
        anesthesia_mon_path: str | Path,
        pacu_assessment_path: str | Path,
        his_billing_path: str | Path,
    ) -> tuple[dict[str, AnesthesiaMonData], dict[str, PACUAssessmentData], dict[str, HISBillingData]]:
        """加载三个数据源"""
        anesthesia_data = self.anesthesia_parser.parse_file(anesthesia_mon_path)
        pacu_data = self.pacu_parser.parse_file(pacu_assessment_path)
        his_data = self.his_parser.parse_file(his_billing_path)
        return anesthesia_data, pacu_data, his_data

    def merge_by_patient_id(
        self,
        anesthesia_data: dict[str, AnesthesiaMonData],
        pacu_data: dict[str, PACUAssessmentData],
        his_data: dict[str, HISBillingData],
    ) -> list[PatientTransfer]:
        """按患者ID合并三源数据"""
        # 收集所有患者ID
        all_patient_ids = set()
        all_patient_ids.update(anesthesia_data.keys())
        all_patient_ids.update(pacu_data.keys())
        all_patient_ids.update(his_data.keys())

        merged_records = []
        for patient_id in sorted(all_patient_ids):
            merge_errors = []

            # 获取各源数据
            anesthesia = anesthesia_data.get(patient_id)
            pacu = pacu_data.get(patient_id)
            his = his_data.get(patient_id)

            # 检查surgery_id一致性
            surgery_ids = []
            if anesthesia:
                surgery_ids.append(anesthesia.surgery_id)
            if pacu:
                surgery_ids.append(pacu.surgery_id)
            if his:
                surgery_ids.append(his.surgery_id)

            if len(set(surgery_ids)) > 1:
                merge_errors.append(f"surgery_id不一致: {surgery_ids}")

            # 确定主surgery_id
            surgery_id = surgery_ids[0] if surgery_ids else patient_id.replace("P", "S").replace("S", "S20000")

            record = PatientTransfer(
                patient_id=patient_id,
                surgery_id=surgery_id,
                anesthesia_mon=anesthesia,
                pacu_assessment=pacu,
                his_billing=his,
                merged=bool(anesthesia or pacu or his),
                merge_errors=merge_errors,
            )
            merged_records.append(record)

        logger.info(f"数据合并完成: {len(merged_records)} 条记录")
        return merged_records

    def merge_from_files(
        self,
        anesthesia_mon_path: str | Path,
        pacu_assessment_path: str | Path,
        his_billing_path: str | Path,
    ) -> list[PatientTransfer]:
        """从文件加载并合并三源数据"""
        anesthesia_data, pacu_data, his_data = self.load_data(
            anesthesia_mon_path, pacu_assessment_path, his_billing_path
        )
        return self.merge_by_patient_id(anesthesia_data, pacu_data, his_data)


def load_all_data(
    data_dir: str | Path = "data",
) -> list[PatientTransfer]:
    """便捷函数：从默认data目录加载并合并所有数据"""
    data_dir = Path(data_dir)
    merger = DataMerger()
    return merger.merge_from_files(
        data_dir / "anesthesia_mon.json",
        data_dir / "pacu_assessment.json",
        data_dir / "his_billing.json",
    )


if __name__ == "__main__":
    # 测试数据加载和合并
    import logging
    logging.basicConfig(level=logging.INFO)

    records = load_all_data("data")
    print(f"加载并合并完成: {len(records)} 条患者转运记录")
    for record in records[:3]:
        print(f"  患者ID: {record.patient_id}, 手术ID: {record.surgery_id}")
        print(f"    手麻数据: {'有' if record.anesthesia_mon else '无'}")
        print(f"    PACU评估: {'有' if record.pacu_assessment else '无'}")
        print(f"    HIS计费: {'有' if record.his_billing else '无'}")
        print(f"    合并错误: {record.merge_errors if record.merge_errors else '无'}")
