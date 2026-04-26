"""
断点检测规则引擎
定义6种断点类型，对输入的PatientTransfer数据逐条检测，输出各断点的类型、严重程度、原始数据引用
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .ewma_engine import EWMAEngine


class BreakpointType(Enum):
    """断点类型"""

    TREND_BREAK = "trend_break"  # 趋势断崖
    NODE_MISSING = "node_missing"  # 节点缺失
    TIME_REVERSAL = "time_reversal"  # 时间倒置
    DATA_DELAY = "data_delay"  # 数据延迟
    DATA_CONTRADICTION = "data_contradiction"  # 数据矛盾
    ASSESSMENT_MISSING = "assessment_missing"  # 评估缺失


class Severity(Enum):
    """严重程度"""

    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Breakpoint:
    """断点"""

    breakpoint_type: BreakpointType
    severity: Severity
    description: str
    patient_id: str
    surgery_id: str
    data_reference: dict[str, Any] = field(default_factory=dict)


@dataclass
class BreakpointReport:
    """断点检测报告"""

    patient_id: str
    surgery_id: str
    breakpoints: list[Breakpoint] = field(default_factory=list)

    @property
    def total_breakpoints(self) -> int:
        return len(self.breakpoints)

    @property
    def has_critical(self) -> bool:
        return any(b.severity == Severity.CRITICAL for b in self.breakpoints)


class BreakpointDetector:
    """断点检测规则引擎"""

    # 严重程度映射
    SEVERITY_MAP = {
        BreakpointType.TREND_BREAK: Severity.HIGH,
        BreakpointType.NODE_MISSING: Severity.MEDIUM,
        BreakpointType.TIME_REVERSAL: Severity.CRITICAL,
        BreakpointType.DATA_DELAY: Severity.MEDIUM,
        BreakpointType.DATA_CONTRADICTION: Severity.HIGH,
        BreakpointType.ASSESSMENT_MISSING: Severity.MEDIUM,
    }

    def __init__(self):
        self.ewma_engine = EWMAEngine(lambda_param=0.3, k=3.0)

    def detect_trend_break(
        self, patient_id: str, surgery_id: str, trend_data: dict[str, list[float]]
    ) -> list[Breakpoint]:
        """检测趋势断崖（调用EWMA引擎）"""
        breakpoints = []
        metric_names = {
            "heart_rate": "心率",
            "blood_pressure_systolic": "收缩压",
            "spo2": "血氧饱和度",
        }

        for metric, values in trend_data.items():
            if not values or len(values) < 5:
                continue

            result = self.ewma_engine.detect_anomalies(values)
            if result.anomaly_indices:
                metric_label = metric_names.get(metric, metric)
                breakpoints.append(
                    Breakpoint(
                        breakpoint_type=BreakpointType.TREND_BREAK,
                        severity=self.SEVERITY_MAP[BreakpointType.TREND_BREAK],
                        description=f"患者{patient_id}的{metric_label}趋势在第{result.anomaly_indices[0]}个数据点出现EWMA偏离控制限",
                        patient_id=patient_id,
                        surgery_id=surgery_id,
                        data_reference={
                            "metric": metric,
                            "anomaly_indices": result.anomaly_indices,
                            "ewma_values": result.ewma_values[-5:],
                            "ucl": result.ucl,
                            "lcl": result.lcl,
                        },
                    )
                )
        return breakpoints

    def detect_node_missing(
        self, patient_id: str, surgery_id: str, billing_nodes: dict[str, Any]
    ) -> list[Breakpoint]:
        """检测节点缺失"""
        breakpoints = []
        required_nodes = ["anesthesia_start", "surgery_start", "surgery_end", "anesthesia_end", "out_or", "in_pacu"]

        missing = [n for n in required_nodes if n not in billing_nodes]
        if missing:
            breakpoints.append(
                Breakpoint(
                    breakpoint_type=BreakpointType.NODE_MISSING,
                    severity=self.SEVERITY_MAP[BreakpointType.NODE_MISSING],
                    description=f"患者{patient_id}的HIS计费节点缺失：{', '.join(missing)}",
                    patient_id=patient_id,
                    surgery_id=surgery_id,
                    data_reference={"missing_nodes": missing},
                )
            )
        return breakpoints

    def detect_time_reversal(
        self, patient_id: str, surgery_id: str, billing_nodes: dict[str, Any]
    ) -> list[Breakpoint]:
        """检测时间倒置"""
        breakpoints = []
        node_order = [
            "anesthesia_start",
            "surgery_start",
            "surgery_end",
            "anesthesia_end",
            "out_or",
            "in_pacu",
            "or_settlement",
        ]

        valid_times = {}
        for node in node_order:
            if node in billing_nodes:
                try:
                    from datetime import datetime

                    valid_times[node] = datetime.fromisoformat(billing_nodes[node])
                except (ValueError, TypeError):
                    pass

        # 检查时间顺序：每个节点的时间必须 >= 前一个节点的时间
        for i in range(1, len(node_order)):
            curr_node = node_order[i]
            prev_node = node_order[i - 1]

            # 只有当两个节点都有时间时才检查
            if curr_node not in valid_times or prev_node not in valid_times:
                continue

            curr_time = valid_times[curr_node]
            prev_time = valid_times[prev_node]

            if curr_time < prev_time:
                breakpoints.append(
                    Breakpoint(
                        breakpoint_type=BreakpointType.TIME_REVERSAL,
                        severity=self.SEVERITY_MAP[BreakpointType.TIME_REVERSAL],
                        description=f"患者{patient_id}的{prev_node}时间晚于{curr_node}，存在时间倒置",
                        patient_id=patient_id,
                        surgery_id=surgery_id,
                        data_reference={
                            "reversed_nodes": [prev_node, curr_node],
                            "times": [prev_time.isoformat(), curr_time.isoformat()],
                        },
                    )
                )
        return breakpoints

    def detect_data_delay(
        self, patient_id: str, surgery_id: str, anesthesia_out_time: str | None, pacu_in_time: str | None
    ) -> list[Breakpoint]:
        """检测数据延迟"""
        breakpoints = []
        if not anesthesia_out_time or not pacu_in_time:
            return breakpoints

        try:
            from datetime import datetime

            t_out = datetime.fromisoformat(anesthesia_out_time)
            t_in = datetime.fromisoformat(pacu_in_time)
            delay_minutes = (t_in - t_out).total_seconds() / 60

            if delay_minutes > 30:
                breakpoints.append(
                    Breakpoint(
                        breakpoint_type=BreakpointType.DATA_DELAY,
                        severity=self.SEVERITY_MAP[BreakpointType.DATA_DELAY],
                        description=f"患者{patient_id}从出手术室到入PACU延迟{delay_minutes:.0f}分钟",
                        patient_id=patient_id,
                        surgery_id=surgery_id,
                        data_reference={"delay_minutes": delay_minutes, "threshold": 30},
                    )
                )
        except (ValueError, TypeError):
            pass
        return breakpoints

    def detect_data_contradiction(
        self, patient_id: str, surgery_id: str, assessment: dict[str, Any], trend_data: dict[str, list[float]]
    ) -> list[Breakpoint]:
        """检测数据矛盾"""
        breakpoints = []
        # 例如：评估单记录spo2正常但趋势数据显示spo2持续下降
        if "spo2" in trend_data and "spo2" in assessment:
            trend_spo2 = trend_data["spo2"]
            assessment_spo2 = assessment["spo2"]

            if trend_spo2 and assessment_spo2:
                last_trend = trend_spo2[-1]
                if abs(last_trend - assessment_spo2) > 10:
                    breakpoints.append(
                        Breakpoint(
                            breakpoint_type=BreakpointType.DATA_CONTRADICTION,
                            severity=self.SEVERITY_MAP[BreakpointType.DATA_CONTRADICTION],
                            description=f"患者{patient_id}评估单血氧({assessment_spo2})与趋势数据末段({last_trend:.1f})存在明显矛盾",
                            patient_id=patient_id,
                            surgery_id=surgery_id,
                            data_reference={"assessment_spo2": assessment_spo2, "trend_spo2_last": last_trend},
                        )
                    )
        return breakpoints

    def detect_assessment_missing(
        self, patient_id: str, surgery_id: str, assessment: dict[str, Any]
    ) -> list[Breakpoint]:
        """检测评估缺失"""
        breakpoints = []
        required_fields = ["gcs", "heart_rate", "blood_pressure_systolic", "spo2"]

        missing = [f for f in required_fields if f not in assessment]
        if missing:
            breakpoints.append(
                Breakpoint(
                    breakpoint_type=BreakpointType.ASSESSMENT_MISSING,
                    severity=self.SEVERITY_MAP[BreakpointType.ASSESSMENT_MISSING],
                    description=f"患者{patient_id}的PACU入室评估单缺失必要字段：{', '.join(missing)}",
                    patient_id=patient_id,
                    surgery_id=surgery_id,
                    data_reference={"missing_fields": missing},
                )
            )
        return breakpoints

    def detect(
        self,
        patient_id: str,
        surgery_id: str,
        anesthesia_data: dict[str, Any],
        pacu_data: dict[str, Any],
        his_data: dict[str, Any],
    ) -> BreakpointReport:
        """对单个患者执行全量断点检测"""
        breakpoints = []

        # 趋势断崖
        if "trend_data" in anesthesia_data:
            breakpoints.extend(self.detect_trend_break(patient_id, surgery_id, anesthesia_data["trend_data"]))

        # 节点缺失
        if "billing_nodes" in his_data:
            breakpoints.extend(self.detect_node_missing(patient_id, surgery_id, his_data["billing_nodes"]))

        # 时间倒置
        if "billing_nodes" in his_data:
            breakpoints.extend(self.detect_time_reversal(patient_id, surgery_id, his_data["billing_nodes"]))

        # 数据延迟
        if anesthesia_data.get("out_time") and pacu_data.get("in_time"):
            breakpoints.extend(
                self.detect_data_delay(
                    patient_id, surgery_id, anesthesia_data.get("out_time"), pacu_data.get("in_time")
                )
            )

        # 数据矛盾
        if pacu_data.get("assessment") and anesthesia_data.get("trend_data"):
            breakpoints.extend(
                self.detect_data_contradiction(
                    patient_id, surgery_id, pacu_data["assessment"], anesthesia_data["trend_data"]
                )
            )

        # 评估缺失
        if pacu_data.get("assessment"):
            breakpoints.extend(self.detect_assessment_missing(patient_id, surgery_id, pacu_data["assessment"]))

        return BreakpointReport(patient_id=patient_id, surgery_id=surgery_id, breakpoints=breakpoints)
