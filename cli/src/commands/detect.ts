import { Command } from 'commander';
import chalk from 'chalk';
import { execSync } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import ora from 'ora';
import { printSuccess, printError, printInfo } from '../utils';

interface Breakpoint {
  type: string;
  severity: string;
  description: string;
}

interface PatientReport {
  patient_id: string;
  surgery_id: string;
  total_breakpoints: number;
  has_critical: boolean;
  breakpoints: Breakpoint[];
}

interface DetectResult {
  detect_time: string;
  total_patients: number;
  breakpoint_reports: PatientReport[];
  scores: Array<{
    patient_id: string;
    surgery_id: string;
    score: number;
    deductions: any;
  }>;
  distribution: any;
}

export const detectCommand = new Command('detect')
  .description('执行断点检测')
  .option('-d, --data-dir <path>', '数据目录路径', './data')
  .option('-o, --output <path>', '输出文件路径', './detect_result.json')
  .option('-v, --verbose', '显示详细日志', false)
  .action(async (options) => {
    printInfo('PACU Handoff Breakpoint Detector - 执行断点检测');
    console.log(chalk.gray('─'.repeat(66)));

    // 项目根目录（cli/ 的父目录）
    const projectRoot = path.join(process.cwd(), '..');

    try {
      // 调用 Python 引擎执行检测
      printInfo(`读取数据目录: ${options.dataDir}`);

      // 构建 Python 命令（不指定 -o，让 JSON 输出到 stdout）
      // 从 cli/ 目录运行时，需要回到项目根目录才能找到 src/ 模块
      // Python 运行在 projectRoot，所以传入相对于 projectRoot 的路径
      // ../data 相对于 cli/ 就是 data 相对于 projectRoot
      const dataDirForPython = options.dataDir === '../data' ? 'data' : options.dataDir;
      const pythonCmd = `python -m src.cli detect -d "${dataDirForPython}"`;

      if (options.verbose) {
        console.log(chalk.gray(`[执行] ${pythonCmd}`));
      }

      // 使用 ora 显示执行进度
      const spinner = ora({
        text: chalk.cyan('正在执行断点检测...'),
        spinner: 'dots12',
      }).start();

      // 执行 Python 命令
      const result = execSync(pythonCmd, {
        cwd: projectRoot,
        encoding: 'utf-8',
        stdio: ['pipe', 'pipe', 'pipe'],
      });

      spinner.succeed(chalk.green('断点检测执行完成'));

      // 解析 JSON 输出
      let detectData: DetectResult;
      const resultTrimmed = result.trim();

      // Python 输出格式：先输出 JSON，再输出摘要文本（如"检测完成: 20 名患者"）
      // 需要找到真正的 JSON 结束位置
      // 方法：从第一个 '{' 开始，找到一个有效的 JSON（可能嵌套）
      const jsonStartIdx = resultTrimmed.indexOf('{');
      if (jsonStartIdx === -1) {
        throw new Error('输出中未找到有效的 JSON 数据');
      }

      // 尝试找到 JSON 的结束位置
      // 方法：找最后一个 '}' 后面紧跟换行或检测完成字样的位置
      const jsonEndIdx = resultTrimmed.lastIndexOf('}');
      if (jsonEndIdx !== -1) {
        // 从后向前找，确保 } 后面只有换行和文本，没有更多 JSON 结构
        const afterJson = resultTrimmed.substring(jsonEndIdx + 1).trim();
        if (!afterJson.startsWith('检测完成')) {
          // 可能还有更多 JSON，继续找
          // 这里简化处理，假设 JSON 在最后一个 } 处结束
        }
      }

      const jsonOutput = resultTrimmed.substring(jsonStartIdx, jsonEndIdx + 1);
      try {
        detectData = JSON.parse(jsonOutput);
      } catch (parseError) {
        throw new Error(`JSON 解析失败: ${parseError}`);
      }

      // 显示检测结果摘要
      console.log(chalk.gray('─'.repeat(66)));
      printSuccess(`检测完成: ${detectData.total_patients} 名患者`);

      const totalBreakpoints = detectData.breakpoint_reports.reduce(
        (sum, r) => sum + r.total_breakpoints, 0
      );
      const criticalCount = detectData.breakpoint_reports.filter(r => r.has_critical).length;

      console.log(chalk.yellow(`  - 发现 ${totalBreakpoints} 个断点`));
      console.log(chalk.red(`  - 其中危重 ${criticalCount} 例`));

      // 计算平均评分
      if (detectData.scores && detectData.scores.length > 0) {
        const avgScore = detectData.scores.reduce((sum, s) => sum + s.score, 0) / detectData.scores.length;
        console.log(chalk.cyan(`  - 平均完整度评分: ${avgScore.toFixed(1)}`));
      }

      // 显示详细表格
      console.log('\n' + chalk.bold.cyan('断点检测详情:'));
      console.log(chalk.gray('─'.repeat(80)));

      // 表头
      const headers = ['患者ID', '手术ID', '评分', '断点数', '严重', '断点类型'];
      const headerRow = chalk.bold.cyan(
        headers.map(h => h.padEnd(h.length + 2)).join('')
      );
      console.log(headerRow);
      console.log(chalk.gray('-'.repeat(80)));

      // 数据行
      for (const report of detectData.breakpoint_reports) {
        const scoreEntry = detectData.scores.find((s: any) => s.patient_id === report.patient_id);
        const score = scoreEntry ? scoreEntry.score.toFixed(0) : 'N/A';
        const hasCritical = report.has_critical ? chalk.red('●') : chalk.green('○');
        const breakpointTypes = report.breakpoints.map(bp => bp.type).join(', ') || '无';

        const row = [
          chalk.white(report.patient_id.padEnd(10)),
          chalk.white(report.surgery_id.padEnd(10)),
          chalk.yellow(score.padStart(4)),
          chalk.white(report.total_breakpoints.toString().padStart(3)),
          hasCritical,
          chalk.gray(breakpointTypes.substring(0, 30))
        ];
        console.log(row.join(' '));
      }

      console.log(chalk.gray('─'.repeat(80)));

      // 保存检测结果到文件
      try {
        // 输出路径也基于项目根目录解析
        const outputPath = path.resolve(projectRoot, options.output);
        const outputDir = path.dirname(outputPath);
        if (!fs.existsSync(outputDir)) {
          fs.mkdirSync(outputDir, { recursive: true });
        }
        fs.writeFileSync(outputPath, JSON.stringify(detectData, null, 2), 'utf-8');
        printSuccess(`结果已保存到: ${outputPath}`);
      } catch (writeError: any) {
        printError(`保存结果文件失败: ${writeError.message}`);
      }

      // 输出高风险患者列表
      const highRiskPatients = detectData.breakpoint_reports.filter(r => r.has_critical);
      if (highRiskPatients.length > 0) {
        console.log('\n' + chalk.bold.red('⚠ 高风险患者 (需要重点关注):'));
        for (const patient of highRiskPatients.slice(0, 5)) {
          const scoreEntry = detectData.scores.find((s: any) => s.patient_id === patient.patient_id);
          const score = scoreEntry ? scoreEntry.score.toFixed(0) : 'N/A';
          console.log(
            chalk.red(`  • ${patient.patient_id}`) +
            chalk.gray(` (评分: ${score}, 断点: ${patient.total_breakpoints})`)
          );
        }
      }

      console.log(chalk.gray('─'.repeat(66)));

    } catch (error: any) {
      // spinner 已在 execSync 异常时自然失败，无需额外处理
      printError(`检测执行失败: ${error.message}`);

      // 尝试读取已存在的检测结果文件
      if (options.output && fs.existsSync(path.resolve(projectRoot, options.output))) {
        console.log(chalk.yellow('尝试从已有结果文件加载...'));
        // 如果输出文件存在，可能检测已执行过
      }

      process.exit(1);
    }
  });
