import chalk from 'chalk';
import { execSync } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';

/**
 * 格式化表格输出
 * @param headers 表头数组
 * @param rows 行数据数组
 * @param options 格式化选项
 * @returns 格式化后的表格字符串
 */
export function formatTable(
  headers: string[],
  rows: string[][],
  options: { colorHeader?: boolean; padding?: number } = {}
): string {
  const { colorHeader = true, padding = 2 } = options;

  if (rows.length === 0) {
    return '';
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
    return colorHeader ? chalk.bold.cyan(cell) : cell;
  }).join('|') + '|';

  // 格式化数据行
  const dataRows = rows.map(row => {
    return '|' + row.map((cell, i) => {
      const paddedCell = cell.toString().padStart(cell.toString().length + padding).padEnd(columnWidths[i]);
      return chalk.white(paddedCell);
    }).join('|') + '|';
  });

  return [separator, headerRow, separator, ...dataRows, separator].join('\n');
}

/**
 * 调用Python引擎
 * @param args 命令行参数
 * @param options 调用选项
 * @returns Python进程的输出
 */
export function callPythonEngine(
  args: string[],
  options: { cwd?: string; verbose?: boolean } = {}
): Promise<string> {
  return new Promise((resolve, reject) => {
    try {
      if (options.verbose) {
        console.log(chalk.gray(`[Python] 执行: python -m src.cli ${args.join(' ')}`));
      }

      // 使用绝对路径执行Python模块
      const pythonPath = path.join(options.cwd || process.cwd(), '..');
      const result = execSync(`python -m src.cli ${args.join(' ')}`, {
        cwd: pythonPath,
        encoding: 'utf-8',
        stdio: ['pipe', 'pipe', 'pipe'],
      });

      resolve(result);
    } catch (error: any) {
      if (options.verbose) {
        console.error(chalk.red('[Python] 执行失败:'), error.message);
      }
      reject(error);
    }
  });
}

/**
 * 读取JSON文件
 * @param filePath 文件路径
 * @returns 解析后的JSON对象
 */
export function readJsonFile<T = any>(filePath: string): T {
  try {
    const absolutePath = path.resolve(process.cwd(), filePath);
    const content = fs.readFileSync(absolutePath, 'utf-8');
    return JSON.parse(content) as T;
  } catch (error: any) {
    throw new Error(`读取JSON文件失败: ${filePath}, 错误: ${error.message}`);
  }
}

/**
 * 写入JSON文件
 * @param filePath 文件路径
 * @param data 要写入的数据
 * @param pretty 是否格式化输出
 */
export function writeJsonFile(filePath: string, data: any, pretty: boolean = true): void {
  try {
    const absolutePath = path.resolve(process.cwd(), filePath);
    const dir = path.dirname(absolutePath);

    // 确保目录存在
    if (!fs.existsSync(dir)) {
      fs.mkdirSync(dir, { recursive: true });
    }

    const content = pretty ? JSON.stringify(data, null, 2) : JSON.stringify(data);
    fs.writeFileSync(absolutePath, content, 'utf-8');
  } catch (error: any) {
    throw new Error(`写入JSON文件失败: ${filePath}, 错误: ${error.message}`);
  }
}

/**
 * 打印成功消息
 * @param message 消息内容
 */
export function printSuccess(message: string): void {
  console.log(chalk.green(`${chalk.bold('✓')} ${message}`));
}

/**
 * 打印错误消息
 * @param message 消息内容
 */
export function printError(message: string): void {
  console.error(chalk.red(`${chalk.bold('✖')} ${message}`));
}

/**
 * 打印警告消息
 * @param message 消息内容
 */
export function printWarning(message: string): void {
  console.warn(chalk.yellow(`${chalk.bold('⚠')} ${message}`));
}

/**
 * 打印信息消息
 * @param message 消息内容
 */
export function printInfo(message: string): void {
  console.log(chalk.blue(`${chalk.bold('ℹ')} ${message}`));
}
