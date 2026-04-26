"""
时间对齐引擎
把手麻出室时间戳、PACU入室时间戳、HIS计费节点时间戳在统一时间轴上对齐，
识别各节点的延迟、缺失和倒置，输出时间对齐报告
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class NodeDeviation:
    """节点偏差信息"""

    node_name: str
    expected_time: datetime | None
    actual_time: datetime | None
    deviation_minutes: float | None
    is_delay: bool = False
    is_missing: bool = False
    is_reversed: bool = False


@dataclass
class TimeAlignmentReport:
    """时间对齐报告"""

    patient_id: str
    surgery_id: str
    deviations: list[NodeDeviation] = field(default_factory=list)
    has_anomaly: bool = False


class TimeAlignmentEngine:
    """时间对齐引擎"""

    # 标准节点顺序及期望间隔（分钟）
    STANDARD_NODES = [
        ("anesthesia_start", 0),
        ("surgery_start", 15),
        ("surgery_end", 120),
        ("anesthesia_end", 5),  # 相对于surgery_end
        ("out_or", 3),  # 相对于anesthesia_end
        ("in_pacu", 5),  # 相对于out_or
        ("or_settlement", 20),  # 相对于in_pacu
    ]

    # 延迟阈值（分钟）
    DELAY_THRESHOLD = 30

    def __init__(self, delay_threshold: float = 30.0):
        self.delay_threshold = delay_threshold

    def build_unified_timeline(
        self, anesthesia_out_time: datetime, pacu_in_time: datetime, billing_nodes: dict[str, str]
    ) -> dict[str, datetime]:
        """
        构建统一时间轴

        Returns:
            节点名 -> 时间戳 的字典
        """
        timeline = {}

        # 放入麻醉出室时间
        timeline["anesthesia_out"] = anesthesia_out_time

        # 放入PACU入室时间
        timeline["pacu_in"] = pacu_in_time

        # 放入HIS计费节点
        for node, time_str in billing_nodes.items():
            try:
                timeline[f"his_{node}"] = datetime.fromisoformat(time_str)
            except (ValueError, TypeError):
                pass

        return timeline

    def detect_node_delay(self, timeline: dict[str, datetime], node_name: str) -> NodeDeviation:
        """检测节点延迟

        检测逻辑：
        - "pacu_in" / "his_in_pacu": 基于出手术室时间(anesthesia_out)计算，期望5分钟内
        - "his_out_or": 基于麻醉结束时间(anesthesia_end)计算，期望3分钟内
        - 其他: 基于前一节点计算
        """
        # 节点→(前置节点, 期望间隔分钟)
        node_expectations = {
            "pacu_in": ("anesthesia_out", 5),
            "his_in_pacu": ("anesthesia_out", 5),
            "his_out_or": ("his_anesthesia_end", 3),
            "his_anesthesia_end": ("his_surgery_end", 5),
            "his_or_settlement": ("his_in_pacu", 20),
        }

        if node_name not in node_expectations:
            return NodeDeviation(
                node_name=node_name,
                expected_time=None,
                actual_time=timeline.get(node_name),
                deviation_minutes=None,
                is_delay=False,
            )

        prev_node, expected_minutes = node_expectations[node_name]

        if prev_node in timeline and node_name in timeline:
            actual_minutes = (timeline[node_name] - timeline[prev_node]).total_seconds() / 60
            deviation = actual_minutes - expected_minutes

            if deviation > self.delay_threshold:
                return NodeDeviation(
                    node_name=node_name,
                    expected_time=None,
                    actual_time=timeline[node_name],
                    deviation_minutes=deviation,
                    is_delay=True,
                )

        return NodeDeviation(
            node_name=node_name,
            expected_time=None,
            actual_time=timeline.get(node_name),
            deviation_minutes=None,
            is_delay=False,
        )

    def detect_node_missing(self, timeline: dict[str, datetime], required_nodes: list[str]) -> list[NodeDeviation]:
        """检测缺失节点"""
        deviations = []
        for node in required_nodes:
            if node not in timeline:
                deviations.append(
                    NodeDeviation(
                        node_name=node,
                        expected_time=None,
                        actual_time=None,
                        deviation_minutes=None,
                        is_missing=True,
                    )
                )
        return deviations

    def detect_time_reversal(self, timeline: dict[str, datetime]) -> list[NodeDeviation]:
        """检测时间倒置

        检查两类倒置：
        1. 相邻节点时间倒转（时间线回溯）
        2. 临床序列约束违反（如手术结束晚于麻醉结束、出PACU早于麻醉结束等）
        """
        deviations = []

        # 1. 相邻节点时间倒转检测
        sorted_nodes = sorted(timeline.items(), key=lambda x: x[1])
        for i in range(len(sorted_nodes) - 1):
            node1, time1 = sorted_nodes[i]
            node2, time2 = sorted_nodes[i + 1]
            if time2 < time1:
                deviations.append(
                    NodeDeviation(
                        node_name=f"{node1}->{node2}",
                        expected_time=None,
                        actual_time=time2,
                        deviation_minutes=None,
                        is_reversed=True,
                    )
                )

        # 2. 临床序列约束违反检测
        # 标准序列：surgery_end <= anesthesia_end <= out_or <= in_pacu
        clinical_sequence = [
            ("his_surgery_end", "his_anesthesia_end"),  # 麻醉结束不能早于手术结束
            ("his_anesthesia_end", "his_out_or"),  # 出手术室不能早于麻醉结束
            ("his_out_or", "his_in_pacu"),  # 入PACU不能早于出手术室
            ("his_anesthesia_end", "pacu_in"),  # 入PACU记录不能早于麻醉结束
            ("anesthesia_out", "pacu_in"),  # 入PACU记录不能早于出室时间
        ]

        for earlier_node, later_node in clinical_sequence:
            if earlier_node in timeline and later_node in timeline:
                if timeline[later_node] < timeline[earlier_node]:
                    deviations.append(
                        NodeDeviation(
                            node_name=f"{earlier_node}_seq_violation_{later_node}",
                            expected_time=None,
                            actual_time=timeline[later_node],
                            deviation_minutes=None,
                            is_reversed=True,
                        )
                    )

        return deviations

    def generate_report(
        self,
        patient_id: str,
        surgery_id: str,
        anesthesia_out_time: datetime | None,
        pacu_in_time: datetime | None,
        billing_nodes: dict[str, str],
    ) -> TimeAlignmentReport:
        """生成时间对齐报告"""
        timeline = {}
        deviations = []

        if anesthesia_out_time:
            timeline["anesthesia_out"] = anesthesia_out_time
        if pacu_in_time:
            timeline["pacu_in"] = pacu_in_time
        for node, time_str in billing_nodes.items():
            try:
                timeline[f"his_{node}"] = datetime.fromisoformat(time_str)
            except (ValueError, TypeError):
                pass

        # 检测延迟（检查所有需要延迟检测的节点）
        delay_check_nodes = ["pacu_in", "his_in_pacu", "his_out_or", "his_anesthesia_end", "his_or_settlement"]
        for node_name in delay_check_nodes:
            if node_name in timeline:
                delay_dev = self.detect_node_delay(timeline, node_name)
                if delay_dev.is_delay:
                    deviations.append(delay_dev)

        # 检测缺失
        required = ["his_surgery_end", "his_anesthesia_end", "his_out_or", "his_in_pacu"]
        missing_devs = self.detect_node_missing(timeline, required)
        deviations.extend(missing_devs)

        # 检测倒置
        reversed_devs = self.detect_time_reversal(timeline)
        deviations.extend(reversed_devs)

        return TimeAlignmentReport(
            patient_id=patient_id,
            surgery_id=surgery_id,
            deviations=deviations,
            has_anomaly=len(deviations) > 0,
        )
