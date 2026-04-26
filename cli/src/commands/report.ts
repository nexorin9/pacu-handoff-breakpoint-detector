import { Command } from 'commander';
import chalk from 'chalk';
import * as fs from 'fs';
import * as path from 'path';
import ora from 'ora';
import { readJsonFile, printSuccess, printError, printInfo, writeJsonFile } from '../utils';

interface Breakpoint {
  type: string;
  severity: string;
  description: string;
}

interface PatientReport {
  patient_id: string;
  surgery_id: string;
  department?: string;
  total_breakpoints: number;
  has_critical: boolean;
  breakpoints: Breakpoint[];
}

interface ScoreEntry {
  patient_id: string;
  surgery_id: string;
  score: number;
  deductions: any;
}

interface DetectResult {
  detect_time: string;
  total_patients: number;
  breakpoint_reports: PatientReport[];
  scores: ScoreEntry[];
  distribution: any;
  department_stats?: Array<{
    department: string;
    avg_score: number;
    patient_count: number;
    breakpoint_count: number;
  }>;
  breakpoint_type_stats?: Array<{
    type: string;
    count: number;
    severity: string;
  }>;
}

interface ReportData {
  report_time: string;
  total_patients: number;
  avg_score: number;
  score_distribution: Array<{ range: string; count: number; percentage: number }>;
  department_ranking: Array<{ rank: number; department: string; avg_score: number; patient_count: number }>;
  breakpoint_type_ranking: Array<{ rank: number; type: string; count: number }>;
  top_high_risk_patients: Array<{ rank: number; patient_id: string; score: number; breakpoint_count: number }>;
}

/**
 * 生成文字直方图
 */
function generateTextHistogram(
  distribution: Array<{ range: string; count: number; percentage: number }>,
  options: { width?: number } = {}
): string {
  const { width = 40 } = options;
  const maxCount = Math.max(...distribution.map(d => d.count));
  if (maxCount === 0) return '无可用数据';

  const lines: string[] = [];
  lines.push(chalk.bold.cyan('\n评分分布直方图:'));
  lines.push(chalk.gray('─'.repeat(width + 20)));

  for (const item of distribution) {
    const barLength = Math.round((item.count / maxCount) * width);
    const bar = '█'.repeat(barLength);
    const label = `${item.range} (${item.count}人, ${item.percentage.toFixed(1)}%)`;
    lines.push(`${chalk.green(bar.padEnd(width))} ${chalk.white(label)}`);
  }

  lines.push(chalk.gray('─'.repeat(width + 20)));
  return lines.join('\n');
}

/**
 * 生成排名表格
 */
function formatRankingTable(
  title: string,
  headers: string[],
  rows: string[][],
  options: { colorHeader?: boolean; padding?: number } = {}
): string {
  const { colorHeader = true, padding = 2 } = options;
  const lines: string[] = [];

  lines.push(chalk.bold.cyan(`\n${title}:`));
  lines.push(chalk.gray('─'.repeat(70)));

  if (rows.length === 0) {
    lines.push(chalk.gray('  暂无数据'));
    return lines.join('\n');
  }

  // 计算每列的最大宽度
  const columnWidths = headers.map((header, colIndex) => {
    const headerWidth = header.length;
    const dataWidth = Math.max(...rows.map(row => (row[colIndex] || '').toString().length));
    return Math.max(headerWidth, dataWidth) + padding * 2;
  });

  // 生成水平分隔线
  const separator = '+' + columnWidths.map(w => '-'.repeat(w)).join('+') + '+';

  // 格式化表头
  const headerRow = '|' + headers.map((h, i) => {
    const cell = h.padStart(h.length + padding).padEnd(columnWidths[i]);
    return colorHeader ? chalk.bold.yellow(cell) : cell;
  }).join('|') + '|';

  lines.push(separator);
  lines.push(headerRow);
  lines.push(separator);

  // 格式化数据行
  for (const row of rows) {
    const dataRow = '|' + row.map((cell, i) => {
      const paddedCell = cell.toString().padStart(cell.toString().length + padding).padEnd(columnWidths[i]);
      // 根据排名字段着色
      if (i === 0) {
        // 排名列
        const rank = parseInt(cell);
        if (rank <= 3) return chalk.red(paddedCell);
        if (rank <= 5) return chalk.yellow(paddedCell);
        return chalk.white(paddedCell);
      }
      return chalk.white(paddedCell);
    }).join('|') + '|';
    lines.push(dataRow);
  }

  lines.push(separator);
  return lines.join('\n');
}

/**
 * 计算评分分布
 */
function calculateScoreDistribution(scores: ScoreEntry[]): Array<{ range: string; count: number; percentage: number }> {
  const buckets = [
    { range: '0-20', min: 0, max: 20 },
    { range: '20-40', min: 20, max: 40 },
    { range: '40-60', min: 40, max: 60 },
    { range: '60-80', min: 60, max: 80 },
    { range: '80-100', min: 80, max: 100 },
  ];

  const distribution = buckets.map(bucket => {
    const count = scores.filter(s => s.score >= bucket.min && s.score < bucket.max).length;
    return {
      range: bucket.range,
      count,
      percentage: scores.length > 0 ? (count / scores.length) * 100 : 0,
    };
  });

  return distribution;
}

/**
 * 生成科室评分排名
 */
function generateDepartmentRanking(
  breakpointReports: PatientReport[],
  scores: ScoreEntry[]
): Array<{ rank: number; department: string; avg_score: number; patient_count: number }> {
  // 按科室分组计算平均分
  const deptMap = new Map<string, { total: number; count: number; patients: Set<string> }>();

  for (const report of breakpointReports) {
    const dept = report.department || '未知科室';
    const scoreEntry = scores.find(s => s.patient_id === report.patient_id);

    if (!deptMap.has(dept)) {
      deptMap.set(dept, { total: 0, count: 0, patients: new Set() });
    }
    const deptData = deptMap.get(dept)!;

    if (!deptData.patients.has(report.patient_id) && scoreEntry) {
      deptData.total += scoreEntry.score;
      deptData.count++;
      deptData.patients.add(report.patient_id);
    }
  }

  const rankings = Array.from(deptMap.entries())
    .map(([department, data]) => ({
      department,
      avg_score: data.count > 0 ? data.total / data.count : 0,
      patient_count: data.count,
    }))
    .filter(d => d.patient_count > 0)
    .sort((a, b) => b.avg_score - a.avg_score)
    .slice(0, 10)
    .map((item, index) => ({
      rank: index + 1,
      department: item.department,
      avg_score: Math.round(item.avg_score * 10) / 10,
      patient_count: item.patient_count,
    }));

  return rankings;
}

/**
 * 生成断点类型排行榜
 */
function generateBreakpointTypeRanking(
  breakpointReports: PatientReport[]
): Array<{ rank: number; type: string; count: number }> {
  const typeCountMap = new Map<string, number>();

  for (const report of breakpointReports) {
    for (const bp of report.breakpoints) {
      const type = bp.type || '未知类型';
      typeCountMap.set(type, (typeCountMap.get(type) || 0) + 1);
    }
  }

  const rankings = Array.from(typeCountMap.entries())
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6)
    .map((item, index) => ({
      rank: index + 1,
      type: item.type,
      count: item.count,
    }));

  return rankings;
}

/**
 * 获取高风险患者列表
 */
function getTopHighRiskPatients(
  breakpointReports: PatientReport[],
  scores: ScoreEntry[],
  topN: number = 5
): Array<{ rank: number; patient_id: string; score: number; breakpoint_count: number }> {
  const highRisk = breakpointReports
    .filter(r => r.has_critical)
    .map(report => {
      const scoreEntry = scores.find(s => s.patient_id === report.patient_id);
      return {
        patient_id: report.patient_id,
        score: scoreEntry ? scoreEntry.score : 0,
        breakpoint_count: report.total_breakpoints,
      };
    })
    .sort((a, b) => {
      // 先按评分升序，再按断点数降序
      if (a.score !== b.score) return a.score - b.score;
      return b.breakpoint_count - a.breakpoint_count;
    })
    .slice(0, topN)
    .map((item, index) => ({
      rank: index + 1,
      ...item,
    }));

  return highRisk;
}

export const reportCommand = new Command('report')
  .description('生成完整度评分统计报告')
  .option('-i, --input <path>', '输入数据文件路径', '../detect_result.json')
  .option('-o, --output <path>', '输出报告文件路径', '../report.json')
  .option('-v, --verbose', '显示详细日志', false)
  .action(async (options) => {
    console.log(chalk.cyan('╔══════════════════════════════════════════════════════════════╗'));
    console.log(chalk.cyan('║') + chalk.white.bold('  PACU Handoff - 完整度评分统计报告') + chalk.cyan('                      ║'));
    console.log(chalk.cyan('╚══════════════════════════════════════════════════════════════╝'));
    console.log(chalk.gray('─'.repeat(66)));

    try {
      // 读取输入数据
      const projectRoot = path.join(process.cwd(), '..');
      // 解析路径：../detect_result.json 相对于 projectRoot 就是 detect_result.json
      const inputRelativePath = options.input === '../detect_result.json' ? 'detect_result.json' : options.input;

      const readSpinner = ora({
        text: chalk.cyan('正在读取检测结果文件...'),
        spinner: 'dots12',
      }).start();

      const inputPath = path.resolve(projectRoot, inputRelativePath);

      if (!fs.existsSync(inputPath)) {
        readSpinner.fail(chalk.red('检测结果文件不存在'));
        printError(`检测结果文件不存在: ${inputPath}`);
        process.exit(1);
      }

      const detectData: DetectResult = readJsonFile<DetectResult>(options.input);
      readSpinner.succeed(chalk.green('检测结果文件读取完成'));

      // 显示基本信息
      console.log(chalk.gray('─'.repeat(66)));
      printSuccess(`报告生成时间: ${new Date().toLocaleString('zh-CN')}`);
      printInfo(`检测患者总数: ${detectData.total_patients} 人`);

      // 计算平均评分
      const avgScore = detectData.scores.length > 0
        ? detectData.scores.reduce((sum, s) => sum + s.score, 0) / detectData.scores.length
        : 0;
      console.log(chalk.cyan(`  - 平均完整度评分: ${chalk.bold.yellow(avgScore.toFixed(1))}`));

      // 计算评分分布
      const scoreDistribution = calculateScoreDistribution(detectData.scores);

      // 生成评分分布直方图
      const histogram = generateTextHistogram(scoreDistribution, { width: 35 });
      console.log(histogram);

      // 评分区间统计表格
      console.log(chalk.bold.cyan('\n评分区间统计:'));
      console.log(chalk.gray('─'.repeat(50)));
      const distHeaders = ['评分区间', '患者数', '占比'];
      const distRows = scoreDistribution.map(d => [
        d.range,
        d.count.toString(),
        `${d.percentage.toFixed(1)}%`
      ]);
      console.log(formatRankingTable('', distHeaders, distRows, { padding: 1 }));

      // 生成科室评分排名
      const deptRanking = generateDepartmentRanking(detectData.breakpoint_reports, detectData.scores);
      const deptTable = formatRankingTable('科室评分排名 (Top 10)', ['排名', '科室', '平均分', '患者数'], deptRanking.map(d => [
        d.rank.toString(),
        d.department,
        d.avg_score.toString(),
        d.patient_count.toString()
      ]));
      console.log(deptTable);

      // 生成断点类型排行榜
      const bpTypeRanking = generateBreakpointTypeRanking(detectData.breakpoint_reports);
      const bpTable = formatRankingTable('各类型断点数量排行榜', ['排名', '断点类型', '数量'], bpTypeRanking.map(b => [
        b.rank.toString(),
        b.type,
        b.count.toString()
      ]));
      console.log(bpTable);

      // 高风险患者列表
      const highRiskPatients = getTopHighRiskPatients(detectData.breakpoint_reports, detectData.scores, 5);
      console.log(chalk.bold.red('\n⚠ Top-5 高风险患者 (需要重点关注):'));
      console.log(chalk.gray('─'.repeat(66)));

      if (highRiskPatients.length === 0) {
        console.log(chalk.green('  ✓ 暂无高风险患者'));
      } else {
        const hrHeaders = ['排名', '患者ID', '评分', '断点数'];
        const hrRows = highRiskPatients.map(p => [
          p.rank.toString(),
          p.patient_id,
          p.score.toFixed(0),
          p.breakpoint_count.toString()
        ]);
        // 使用自定义格式，因为高风险要特别着色
        console.log(chalk.gray('─'.repeat(50)));
        for (const row of hrRows) {
          const rank = parseInt(row[0]);
          const rankColor = rank === 1 ? chalk.red : rank === 2 ? chalk.red : chalk.yellow;
          const scoreColor = parseInt(row[2]) < 40 ? chalk.red : parseInt(row[2]) < 60 ? chalk.yellow : chalk.green;
          console.log(
            `  ${rankColor(row[0].padStart(2))}  ${chalk.white(row[1].padEnd(12))}  ${scoreColor(row[2].padStart(4))}  ${chalk.yellow(row[3].padStart(4))}`
          );
        }
      }

      console.log(chalk.gray('─'.repeat(66)));

      // 生成报告JSON
      const generateSpinner = ora({
        text: chalk.cyan('正在生成统计报告...'),
        spinner: 'dots12',
      }).start();

      const reportData: ReportData = {
        report_time: new Date().toISOString(),
        total_patients: detectData.total_patients,
        avg_score: Math.round(avgScore * 10) / 10,
        score_distribution: scoreDistribution,
        department_ranking: deptRanking,
        breakpoint_type_ranking: bpTypeRanking,
        top_high_risk_patients: highRiskPatients,
      };

      generateSpinner.succeed(chalk.green('统计报告生成完成'));

      // 保存JSON报告
      // 解析输出路径：../report.json 相对于 projectRoot 就是 report.json
      const outputRelativePath = options.output === '../report.json' ? 'report.json' : options.output;
      const outputPath = path.resolve(projectRoot, outputRelativePath);
      writeJsonFile(outputPath, reportData);
      printSuccess(`报告已保存到: ${outputPath}`);

      console.log(chalk.gray('─'.repeat(66)));
      console.log(chalk.green.bold('\n✓ 报告生成完成!'));

    } catch (error: any) {
      printError(`报告生成失败: ${error.message}`);
      if (options.verbose) {
        console.error(chalk.gray(error.stack));
      }
      process.exit(1);
    }
  });