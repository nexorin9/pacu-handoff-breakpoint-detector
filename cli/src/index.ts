#!/usr/bin/env node

import { Command } from 'commander';
import chalk from 'chalk';
import { detectCommand } from './commands/detect';
import { reportCommand } from './commands/report';
import { visualizeCommand } from './commands/visualize';

/**
 * PACU Handoff Breakpoint Detector CLI
 * 麻醉复苏室转运交接信息断点检测与整改清单生成系统
 */

// 彩色横幅
const BANNER = `
${chalk.cyan('╔══════════════════════════════════════════════════════════════╗')}
${chalk.cyan('║')}  ${chalk.white.bold('PACU Handoff Breakpoint Detector')} ${chalk.cyan('                    ║')}
${chalk.cyan('║')}  ${chalk.white('麻醉复苏室转运交接信息断点检测系统')} ${chalk.cyan('                      ║')}
${chalk.cyan('╚══════════════════════════════════════════════════════════════╝')}
${chalk.gray('─'.repeat(66))}
`;

// 帮助信息
const HELP_INFO = `
${chalk.bold('使用方法:')}
  ${chalk.green('pacu-handoff')} ${chalk.cyan('<command>')} ${chalk.yellow('[options]')}

${chalk.bold('命令:')}
  ${chalk.green('detect')}    ${chalk.white('执行断点检测')}
  ${chalk.green('report')}    ${chalk.white('生成完整度评分统计报告')}
  ${chalk.green('visualize')} ${chalk.white('生成HTML可视化页面')}

${chalk.bold('全局选项:')}
  ${chalk.yellow('-h, --host <hostname>')}   Python引擎主机地址 (默认: http://localhost)
  ${chalk.yellow('-p, --port <port>')}        Python引擎端口 (默认: 8000)
  ${chalk.yellow('-o, --output <path>')}      输出文件路径 (默认: ./output)
  ${chalk.yellow('-v, --verbose')}            显示详细日志
  ${chalk.yellow('-V, --version')}             显示版本信息
  ${chalk.yellow('-h, --help')}                显示帮助信息

${chalk.bold('示例:')}
  ${chalk.gray('# 执行断点检测')}
  ${chalk.green('pacu-handoff detect')} ${chalk.yellow('-d ./data')}
  ${chalk.gray('# 生成统计报告')}
  ${chalk.green('pacu-handoff report')} ${chalk.yellow('-i ./detect_result.json')}
  ${chalk.gray('# 生成可视化')}
  ${chalk.green('pacu-handoff visualize')} ${chalk.yellow('-i ./detect_result.json')}

${chalk.bold('更多信息:')}
  访问 ${chalk.blue('https://github.com/your-repo/pacu-handoff-breakpoint-detector')}
`;

// 错误信息映射
const ERROR_MESSAGES: Record<string, string> = {
  'E001': '数据文件不存在或无法读取',
  'E002': 'Python引擎调用失败',
  'E003': '输出目录无写入权限',
  'E004': 'JSON格式解析错误',
  'E005': '网络连接失败',
  'E999': '未知错误',
};

// 退出码映射
const EXIT_CODES: Record<string, number> = {
  'success': 0,
  'E001': 1,
  'E002': 2,
  'E003': 3,
  'E004': 4,
  'E005': 5,
  'E999': 99,
};

export function getErrorMessage(code: string): string {
  return ERROR_MESSAGES[code] || ERROR_MESSAGES['E999'];
}

export function getExitCode(code: string): number {
  return EXIT_CODES[code] || EXIT_CODES['E999'];
}

// 错误处理函数
export function handleError(code: string, message?: string, details?: string): never {
  const errorMsg = message || getErrorMessage(code);
  console.error(chalk.red(`${chalk.bold('✖')} ${chalk.bold('错误')} ${chalk.gray(`[${code}]`)}`));
  console.error(chalk.red(`  ${errorMsg}`));
  if (details) {
    console.error(chalk.gray(`  ${details}`));
  }
  console.error(chalk.gray(`\n运行 ${chalk.green('pacu-handoff --help')} 查看帮助信息`));
  process.exit(getExitCode(code));
}

// 显示横幅
export function showBanner(): void {
  console.log(BANNER);
}

// 显示帮助
export function showHelp(): void {
  showBanner();
  console.log(HELP_INFO);
  console.log(chalk.gray('─'.repeat(66)));
}

const program = new Command();

// 主命令配置
program
  .name('pacu-handoff')
  .description('PACU转运交接信息断点检测与整改清单生成系统')
  .version('1.0.0', '-V, --version', '显示版本信息')
  .helpOption('-h, --help', '显示帮助信息')
  .addHelpText('after', HELP_INFO);

// 全局选项
program
  .option('-h, --host <hostname>', 'Python引擎主机地址', 'http://localhost')
  .option('-p, --port <port>', 'Python引擎端口', '8000')
  .option('-o, --output <path>', '输出文件路径', './output')
  .option('-v, --verbose', '显示详细日志', false);

// 注册子命令
program.addCommand(detectCommand);
program.addCommand(reportCommand);
program.addCommand(visualizeCommand);

// 解析参数前显示横幅
program.action((options, cmd) => {
  if (process.argv.includes('--version') || process.argv.includes('-V')) {
    showBanner();
  }
});

// 错误处理
program.on('command:*', () => {
  console.error(chalk.red(`${chalk.bold('✖')} 无效命令: ${chalk.yellow(process.argv.slice(2).join(' '))}`));
  console.error(chalk.gray(`运行 ${chalk.green('pacu-handoff --help')} 查看可用命令`));
  process.exit(1);
});

// 自定义错误输出
process.on('uncaughtException', (err) => {
  if (process.argv.includes('--verbose') || process.argv.includes('-v')) {
    console.error(chalk.red('未捕获的异常:'), err);
  }
  handleError('E999', '程序执行遇到未处理的错误', err.message);
});

process.on('unhandledRejection', (reason) => {
  if (process.argv.includes('--verbose') || process.argv.includes('-v')) {
    console.error(chalk.red('未处理的Promise拒绝:'), reason);
  }
  handleError('E999', '异步操作失败');
});

// 解析命令行参数
program.parse(process.argv);
