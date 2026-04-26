"""
Python CLI 主入口
用Click框架提供命令行接口
支持日志级别控制和配置文件
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import click
import yaml

from ..data_sim import AnesthesiaMonitorSimulator, HISBillingSimulator, PACUAssessmentSimulator
from ..core import BreakpointDetector, CompletenessScorer


def setup_logging(verbose: bool = False, config_level: str = None):
    """配置日志记录器

    Args:
        verbose: 是否显示详细日志
        config_level: 配置文件中的日志级别
    """
    if verbose:
        level = logging.DEBUG
    elif config_level:
        level = getattr(logging, config_level.upper(), logging.INFO)
    else:
        level = logging.INFO

    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_config(config_path: str = None) -> dict:
    """加载配置文件

    Args:
        config_path: 配置文件路径，None时使用默认config.yaml

    Returns:
        配置字典
    """
    if config_path is None:
        # 尝试从默认位置加载
        default_path = Path(__file__).parent.parent.parent / "config.yaml"
        if default_path.exists():
            config_path = str(default_path)

    if config_path and Path(config_path).exists():
        with open(config_path, encoding="utf-8") as f:
            return yaml.safe_load(f)
    return {}


@click.group()
@click.version_option(version="0.1.0")
@click.option("-v", "--verbose", is_flag=True, help="显示详细日志")
@click.option("-c", "--config", type=click.Path(exists=True), default=None, help="配置文件路径")
@click.pass_context
def cli(ctx, verbose, config):
    """PACU转运交接信息断点检测系统

    检测手麻末段监护数据、PACU入室评估单、HIS计费节点中的信息断点，
    用SPC EWMA量化断点严重程度，输出交接信息完整度评分和整改清单。
    """
    # 加载配置
    config_data = load_config(config)
    logging_level = None
    if config_data:
        logging_level = config_data.get("logging", {}).get("level", None)

    # 设置日志
    setup_logging(verbose=verbose, config_level=logging_level)

    # 将配置存储在context中供后续命令使用
    ctx.ensure_object(dict)
    ctx.obj["config"] = config_data


@cli.command("generate-data")
@click.option("--output-dir", "-o", type=click.Path(), default="data", help="输出目录")
@click.option("--num-records", "-n", type=int, default=100, help="生成记录数")
def generate_data(output_dir: str, num_records: int):
    """生成模拟数据"""
    logger = logging.getLogger(__name__)
    logger.info(f"开始生成 {num_records} 条模拟数据")

    click.echo(f"生成 {num_records} 条模拟数据到 {output_dir}/")

    base_time = datetime.now()

    # 生成手麻末段数据
    anesthesia_sim = AnesthesiaMonitorSimulator(seed=42)
    anesthesia_data = anesthesia_sim.generate(
        num_records, Path(output_dir) / "anesthesia_mon.json"
    )
    logger.info(f"手麻末段数据生成完成: {len(anesthesia_data)} 条")
    click.echo(f"  - 手麻末段监护数据: {len(anesthesia_data)} 条")

    # 生成PACU入室评估单
    pacu_sim = PACUAssessmentSimulator(seed=43)
    pacu_data = pacu_sim.generate(
        num_records, Path(output_dir) / "pacu_assessment.json", base_time=base_time
    )
    logger.info(f"PACU入室评估单生成完成: {len(pacu_data)} 条")
    click.echo(f"  - PACU入室评估单: {len(pacu_data)} 条")

    # 生成HIS计费节点
    his_sim = HISBillingSimulator(seed=44)
    his_data = his_sim.generate(
        num_records, Path(output_dir) / "his_billing.json", base_time=base_time
    )
    logger.info(f"HIS计费节点生成完成: {len(his_data)} 条")
    click.echo(f"  - HIS计费节点: {len(his_data)} 条")

    click.echo("模拟数据生成完成!")


@cli.command("detect")
@click.option("--data-dir", "-d", type=click.Path(exists=True), default="data", help="数据目录")
@click.option("--output", "-o", type=click.Path(), default=None, help="输出文件路径")
def detect(data_dir: str, output: str | None):
    """执行断点检测"""
    logger = logging.getLogger(__name__)
    logger.info("开始执行断点检测")

    data_path = Path(data_dir)

    click.echo("读取数据源...")

    # 读取三源数据
    with open(data_path / "anesthesia_mon.json", encoding="utf-8") as f:
        anesthesia_data = json.load(f)
    with open(data_path / "pacu_assessment.json", encoding="utf-8") as f:
        pacu_data = json.load(f)
    with open(data_path / "his_billing.json", encoding="utf-8") as f:
        his_data = json.load(f)

    logger.info(f"数据加载完成: 手麻{len(anesthesia_data)}条, PACU{len(pacu_data)}条, HIS{len(his_data)}条")
    click.echo(f"  - 手麻数据: {len(anesthesia_data)} 条")
    click.echo(f"  - PACU数据: {len(pacu_data)} 条")
    click.echo(f"  - HIS数据: {len(his_data)} 条")

    # 执行检测
    click.echo("执行断点检测...")
    logger.info("初始化检测器和评分器")
    detector = BreakpointDetector()
    scorer = CompletenessScorer()

    reports = []
    scores = []

    # 按患者ID对齐
    patient_ids = set(a["patient_id"] for a in anesthesia_data)

    for patient_id in patient_ids:
        # 查找对应数据
        anes = next((a for a in anesthesia_data if a["patient_id"] == patient_id), None)
        pacu = next((p for p in pacu_data if p["patient_id"] == patient_id), None)
        his = next((h for h in his_data if h["patient_id"] == patient_id), None)

        if not anes or not pacu or not his:
            logger.warning(f"患者 {patient_id} 缺少必要数据，跳过")
            continue

        # 检测断点
        report = detector.detect(
            patient_id=patient_id,
            surgery_id=anes["surgery_id"],
            anesthesia_data=anes,
            pacu_data=pacu,
            his_data=his,
        )
        reports.append(report)

        # 计算评分
        patient_score = scorer.calculate_patient_score(report)
        scores.append(patient_score)

    # 生成结果
    result = {
        "detect_time": datetime.now().isoformat(),
        "total_patients": len(reports),
        "breakpoint_reports": [
            {
                "patient_id": r.patient_id,
                "surgery_id": r.surgery_id,
                "total_breakpoints": r.total_breakpoints,
                "has_critical": r.has_critical,
                "breakpoints": [
                    {
                        "type": bp.breakpoint_type.value,
                        "severity": bp.severity.name,
                        "description": bp.description,
                    }
                    for bp in r.breakpoints
                ],
            }
            for r in reports
        ],
        "scores": [
            {
                "patient_id": s.patient_id,
                "surgery_id": s.surgery_id,
                "score": s.score,
                "deductions": s.deductions,
            }
            for s in scores
        ],
        "distribution": scorer.calculate_distribution(scores),
    }

    # 输出
    if output:
        with open(output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        logger.info(f"检测结果已保存到: {output}")
        click.echo(f"检测结果已保存到: {output}")
    else:
        click.echo(json.dumps(result, ensure_ascii=False, indent=2))

    # 打印摘要
    click.echo(f"\n检测完成: {len(reports)} 名患者")
    critical_count = sum(1 for r in reports if r.has_critical)
    click.echo(f"  - 发现 {sum(r.total_breakpoints for r in reports)} 个断点")
    click.echo(f"  - 其中危重 {critical_count} 例")

    avg_score = sum(s.score for s in scores) / len(scores) if scores else 0
    click.echo(f"  - 平均完整度评分: {avg_score:.1f}")

    logger.info(f"检测完成: {len(reports)}名患者, 发现{sum(r.total_breakpoints for r in reports)}个断点")


@cli.command("report")
@click.option("--data-dir", "-d", type=click.Path(exists=True), default="data", help="数据目录")
@click.option("--detect-result", "-i", type=click.Path(exists=True), default=None, help="检测结果文件")
@click.option("--output", "-o", type=click.Path(), default=None, help="输出文件路径")
def report(data_dir: str, detect_result: str | None, output: str | None):
    """生成完整度评分统计报告"""
    logger = logging.getLogger(__name__)
    logger.info("开始生成统计报告")

    if detect_result:
        with open(detect_result, encoding="utf-8") as f:
            result = json.load(f)
    else:
        # 复用detect结果
        detect_output = Path(data_dir).parent / "detect_result.json"
        if detect_output.exists():
            with open(detect_output, encoding="utf-8") as f:
                result = json.load(f)
        else:
            logger.error("请先执行 detect 命令或提供 --detect-result")
            click.echo("错误: 请先执行 detect 命令或提供 --detect-result", err=True)
            sys.exit(1)

    scores = result.get("scores", [])
    dist = result.get("distribution", {})

    click.echo("\n" + "=" * 50)
    click.echo("交接信息完整度评分报告")
    click.echo("=" * 50)

    click.echo("\n总体统计:")
    click.echo(f"  - 受检患者: {dist.get('total', 0)} 人")
    click.echo(f"  - 平均评分: {dist.get('average', 0):.1f}")
    click.echo(f"  - 评分范围: {dist.get('min', 0)} - {dist.get('max', 0)}")

    click.echo("\n评分分布:")
    dist_data = dist.get("distribution", {})
    for band, count in dist_data.items():
        bar = "█" * (count // 2)
        click.echo(f"  {band:>8}: {bar} {count}人")

    # 高风险患者
    high_risk = [s for s in scores if s["score"] < 40]
    if high_risk:
        click.echo(f"\n高风险患者 ({len(high_risk)} 人):")
        for s in sorted(high_risk, key=lambda x: x["score"])[:5]:
            click.echo(f"  - {s['patient_id']}: {s['score']}分")

    if output:
        with open(output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        logger.info(f"报告已保存到: {output}")
        click.echo(f"\n报告已保存到: {output}")


if __name__ == "__main__":
    cli()
