"""
整改清单生成器
根据断点检测结果和完整度评分，生成结构化整改清单
"""

from dataclasses import dataclass, field
from typing import Any

from .breakpoint_rules import Breakpoint, BreakpointReport, BreakpointType, Severity
from .scoring import PatientScore


@dataclass
class RemediationItem:
    """整改项目"""

    breakpoint_description: str
    affected_patients: list[str]
    affected_departments: list[str]
    suggested_action: str
    priority: int  # 1=最高
    breakpoint_type: str
    severity: str


@dataclass
class RemediationReport:
    """整改清单报告"""

    items: list[RemediationItem] = field(default_factory=list)
    total_affected_patients: int = 0
    total_affected_departments: int = 0


# 断点类型 -> 整改建议模板
REMEDIATION_TEMPLATES = {
    BreakpointType.TREND_BREAK: "检查监护设备数据采集和传输稳定性，排查网络延迟或设备故障",
    BreakpointType.NODE_MISSING: "核查HIS计费系统节点记录，补录缺失的计费节点时间戳",
    BreakpointType.TIME_REVERSAL: "核查手术麻醉时间轴记录，修正异常的时间节点顺序",
    BreakpointType.DATA_DELAY: "优化PACU入室流程，减少患者在手术室与PACU之间的转运时间",
    BreakpointType.DATA_CONTRADICTION: "核查评估单与监护数据来源，确保护理评估与客观数据一致",
    BreakpointType.ASSESSMENT_MISSING: "完善PACU入室评估流程，确保必要评估字段完整填写",
}


class RemediationGenerator:
    """整改清单生成器"""

    def classify_by_breakpoint(self, reports: list[BreakpointReport]) -> dict[BreakpointType, list[Breakpoint]]:
        """按断点类型归类"""
        classified: dict[BreakpointType, list[Breakpoint]] = {}
        for report in reports:
            for bp in report.breakpoints:
                if bp.breakpoint_type not in classified:
                    classified[bp.breakpoint_type] = []
                classified[bp.breakpoint_type].append(bp)
        return classified

    def classify_by_department(self, reports: list[BreakpointReport]) -> dict[str, list[Breakpoint]]:
        """按科室归类（简化：使用患者ID前缀映射到模拟科室）"""
        classified: dict[str, list[Breakpoint]] = {}
        for report in reports:
            # 模拟科室映射逻辑
            dept = f"科室{int(report.patient_id[1:]) % 5 + 1}"
            if dept not in classified:
                classified[dept] = []
            classified[dept].extend(report.breakpoints)
        return classified

    def generate_suggested_action(self, bp_type: BreakpointType, severity: Severity) -> str:
        """生成整改建议"""
        template = REMEDIATION_TEMPLATES.get(bp_type, "核查相关记录")
        severity_suffix = {
            Severity.CRITICAL: "（紧急处理）",
            Severity.HIGH: "（优先处理）",
            Severity.MEDIUM: "（建议处理）",
            Severity.LOW: "（观察处理）",
        }
        return template + severity_suffix.get(severity, "")

    def calculate_priority(self, bp_type: BreakpointType, severity: Severity, affected_count: int) -> int:
        """计算优先级（1=最高）"""
        # 基础优先级
        type_priority = {
            BreakpointType.TIME_REVERSAL: 1,
            BreakpointType.TREND_BREAK: 2,
            BreakpointType.DATA_CONTRADICTION: 3,
            BreakpointType.NODE_MISSING: 4,
            BreakpointType.DATA_DELAY: 5,
            BreakpointType.ASSESSMENT_MISSING: 6,
        }

        base = type_priority.get(bp_type, 10)

        # 严重程度调整
        severity_adjustment = {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
        }

        return base + severity_adjustment.get(severity, 0) - (1 if affected_count > 10 else 0)

    def generate(
        self, reports: list[BreakpointReport], scores: list[PatientScore]
    ) -> RemediationReport:
        """
        生成整改清单

        Args:
            reports: 断点检测报告列表
            scores: 患者评分列表

        Returns:
            RemediationReport
        """
        items: list[RemediationItem] = []
        all_affected_patients = set()
        all_affected_departments = set()

        # 按断点类型分组
        by_type = self.classify_by_breakpoint(reports)

        for bp_type, breakpoints in by_type.items():
            if not breakpoints:
                continue

            # 涉及的患者
            patients = list(set(bp.patient_id for bp in breakpoints))
            all_affected_patients.update(patients)

            # 涉及科室
            departments = list(set(f"科室{int(p[1:]) % 5 + 1}" for p in patients))
            all_affected_departments.update(departments)

            # 最高严重程度
            max_severity = max(bp.severity for bp in breakpoints)

            # 生成整改项目
            item = RemediationItem(
                breakpoint_description=f"{bp_type.value}：共{len(breakpoints)}例，涉及{len(patients)}名患者",
                affected_patients=patients[:10],  # 只保留前10个示例
                affected_departments=departments,
                suggested_action=self.generate_suggested_action(bp_type, max_severity),
                priority=self.calculate_priority(bp_type, max_severity, len(patients)),
                breakpoint_type=bp_type.value,
                severity=max_severity.name,
            )
            items.append(item)

        # 按优先级排序
        items.sort(key=lambda x: x.priority)

        return RemediationReport(
            items=items,
            total_affected_patients=len(all_affected_patients),
            total_affected_departments=len(all_affected_departments),
        )

    def to_dict(self, report: RemediationReport) -> dict[str, Any]:
        """将整改清单报告转换为字典（用于JSON序列化）"""
        return {
            "total_affected_patients": report.total_affected_patients,
            "total_affected_departments": report.total_affected_departments,
            "items": [
                {
                    "breakpoint_description": item.breakpoint_description,
                    "affected_patients": item.affected_patients,
                    "affected_departments": item.affected_departments,
                    "suggested_action": item.suggested_action,
                    "priority": item.priority,
                    "breakpoint_type": item.breakpoint_type,
                    "severity": item.severity,
                }
                for item in report.items
            ],
        }

    def format_table(self, report: RemediationReport) -> str:
        """格式化整改清单表格"""
        if not report.items:
            return "无整改项目"

        lines = []
        lines.append("=" * 80)
        lines.append("PACU 转运交接信息断点整改清单")
        lines.append("=" * 80)
        lines.append(f"涉及患者总数：{report.total_affected_patients}，涉及科室总数：{report.total_affected_departments}")
        lines.append("")
        lines.append(f"{'优先级':<6} {'断点类型':<20} {'涉及患者数':<10} {'涉及科室':<15} {'建议整改动作':<30}")
        lines.append("-" * 80)

        for item in report.items:
            dept_str = ", ".join(item.affected_departments[:3])
            if len(item.affected_departments) > 3:
                dept_str += "..."
            action_preview = item.suggested_action[:28] + "..." if len(item.suggested_action) > 30 else item.suggested_action
            lines.append(
                f"{item.priority:<6} {item.breakpoint_type:<20} {len(item.affected_patients):<10} {dept_str:<15} {action_preview:<30}"
            )

        lines.append("=" * 80)
        return "\n".join(lines)
