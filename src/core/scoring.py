"""
交接信息完整度评分引擎
根据断点检测结果，计算每个患者转运的"交接信息完整度评分"（0-100分）
"""

from dataclasses import dataclass, field
from typing import Any

from .breakpoint_rules import BreakpointReport, Severity


# 严重程度 -> 扣分权重
SEVERITY_DEDUCTIONS = {
    Severity.LOW: 5,
    Severity.MEDIUM: 10,
    Severity.HIGH: 20,
    Severity.CRITICAL: 30,
}

# 基准分
BASE_SCORE = 100


@dataclass
class PatientScore:
    """患者评分"""

    patient_id: str
    surgery_id: str
    score: int
    deductions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class DepartmentScore:
    """科室评分"""

    department: str
    avg_score: float
    patient_count: int
    high_risk_count: int


class CompletenessScorer:
    """交接信息完整度评分引擎"""

    def __init__(self, base_score: int = 100, max_score: int = 100):
        self.base_score = base_score
        self.max_score = max_score

    def calculate_patient_score(self, report: BreakpointReport) -> PatientScore:
        """
        计算单患者评分

        Args:
            report: 断点检测报告

        Returns:
            PatientScore
        """
        total_deduction = 0
        deductions = []

        for bp in report.breakpoints:
            deduction = SEVERITY_DEDUCTIONS.get(bp.severity, 5)
            total_deduction += deduction
            deductions.append(
                {
                    "type": bp.breakpoint_type.value,
                    "severity": bp.severity.name,
                    "deduction": deduction,
                    "description": bp.description,
                }
            )

        score = max(0, self.base_score - total_deduction)

        return PatientScore(
            patient_id=report.patient_id,
            surgery_id=report.surgery_id,
            score=score,
            deductions=deductions,
        )

    def calculate_distribution(self, scores: list[PatientScore]) -> dict[str, Any]:
        """
        计算评分分布统计

        Returns:
            分布统计字典
        """
        if not scores:
            return {"total": 0, "distribution": {}, "average": 0, "min": 0, "max": 0}

        score_values = [s.score for s in scores]
        distribution = {
            "0-20": len([v for v in score_values if v <= 20]),
            "21-40": len([v for v in score_values if 21 <= v <= 40]),
            "41-60": len([v for v in score_values if 41 <= v <= 60]),
            "61-80": len([v for v in score_values if 61 <= v <= 80]),
            "81-100": len([v for v in score_values if 81 <= v <= 100]),
        }

        return {
            "total": len(scores),
            "distribution": distribution,
            "average": sum(score_values) / len(score_values),
            "min": min(score_values),
            "max": max(score_values),
        }

    def calculate_department_ranking(self, scores: list[PatientScore], patient_dept_map: dict[str, str]) -> list[DepartmentScore]:
        """
        计算科室评分排名

        Args:
            scores: 患者评分列表
            patient_dept_map: 患者ID -> 科室 的映射

        Returns:
            科室评分排名列表
        """
        dept_scores: dict[str, list[int]] = {}
        dept_high_risk: dict[str, int] = {}

        for score in scores:
            dept = patient_dept_map.get(score.patient_id, "未知科室")
            if dept not in dept_scores:
                dept_scores[dept] = []
                dept_high_risk[dept] = 0
            dept_scores[dept].append(score.score)
            if score.score < 40:
                dept_high_risk[dept] += 1

        rankings = []
        for dept, score_list in dept_scores.items():
            rankings.append(
                DepartmentScore(
                    department=dept,
                    avg_score=sum(score_list) / len(score_list),
                    patient_count=len(score_list),
                    high_risk_count=dept_high_risk[dept],
                )
            )

        rankings.sort(key=lambda x: x.avg_score)
        return rankings

    def format_ranking_table(self, rankings: list[DepartmentScore]) -> str:
        """
        格式化科室评分排名表格

        Args:
            rankings: 科室评分排名列表

        Returns:
            格式化字符串
        """
        if not rankings:
            return "无科室评分数据"

        lines = []
        lines.append("=" * 70)
        lines.append(f"{'科室':<20} {'平均分':>8} {'患者数':>8} {'高风险数':>8}")
        lines.append("-" * 70)

        for i, dept_score in enumerate(rankings, 1):
            risk_marker = " ⚠️" if dept_score.high_risk_count > 0 else ""
            lines.append(
                f"{dept_score.department:<20} {dept_score.avg_score:>8.1f} "
                f"{dept_score.patient_count:>8} {dept_score.high_risk_count:>8}{risk_marker}"
            )

        lines.append("=" * 70)
        return "\n".join(lines)

    def format_score_output(
        self,
        patient_scores: list[PatientScore],
        distribution: dict[str, Any],
        rankings: list[DepartmentScore],
    ) -> str:
        """
        格式化完整评分输出

        Args:
            patient_scores: 患者评分列表
            distribution: 评分分布统计
            rankings: 科室评分排名

        Returns:
            格式化字符串
        """
        lines = []
        lines.append("=" * 70)
        lines.append("交接信息完整度评分报告")
        lines.append("=" * 70)

        # 总体统计
        lines.append("\n总体统计：")
        lines.append(f"  患者总数：{distribution['total']}")
        lines.append(f"  平均分：{distribution['average']:.1f}")
        lines.append(f"  最低分：{distribution['min']}")
        lines.append(f"  最高分：{distribution['max']}")

        # 分布
        lines.append("\n评分分布：")
        dist = distribution["distribution"]
        lines.append(f"  0-20分：{dist['0-20']}人")
        lines.append(f"  21-40分：{dist['21-40']}人")
        lines.append(f"  41-60分：{dist['41-60']}人")
        lines.append(f"  61-80分：{dist['61-80']}人")
        lines.append(f"  81-100分：{dist['81-100']}人")

        # 科室排名
        lines.append("\n科室评分排名：")
        lines.append(self.format_ranking_table(rankings))

        return "\n".join(lines)
