import { Command } from 'commander';
import chalk from 'chalk';
import * as fs from 'fs';
import * as path from 'path';
import ora from 'ora';
import { readJsonFile, printSuccess, printError, printInfo } from '../utils';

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

export const visualizeCommand = new Command('visualize')
  .description('生成HTML可视化页面')
  .option('-i, --input <path>', '输入数据文件路径', '../detect_result.json')
  .option('-o, --output <path>', '输出HTML文件路径', '../html/visualization.html')
  .option('-v, --verbose', '显示详细日志', false)
  .action(async (options) => {
    printInfo('PACU Handoff - 生成HTML可视化页面');
    console.log(chalk.gray('─'.repeat(66)));

    try {
      // 读取输入数据
      const projectRoot = path.join(process.cwd(), '..');
      // 解析输入路径：../detect_result.json 相对于 projectRoot 就是 detect_result.json
      const inputRelativePath = options.input === '../detect_result.json' ? 'detect_result.json' : options.input;
      const inputPath = path.resolve(projectRoot, inputRelativePath);

      const readSpinner = ora({
        text: chalk.cyan('正在读取检测结果文件...'),
        spinner: 'dots12',
      }).start();

      if (!fs.existsSync(inputPath)) {
        readSpinner.fail(chalk.red('检测结果文件不存在'));
        printError(`检测结果文件不存在: ${inputPath}`);
        process.exit(1);
      }

      const detectData: DetectResult = readJsonFile<DetectResult>(options.input);
      readSpinner.succeed(chalk.green('检测结果文件读取完成'));

      // 确保输出目录存在
      // 解析输出路径：../html/visualization.html 相对于 projectRoot 就是 html/visualization.html
      const outputRelativePath = options.output === '../html/visualization.html' ? 'html/visualization.html' : options.output;
      const outputPath = path.resolve(projectRoot, outputRelativePath);
      const outputDir = path.dirname(outputPath);
      if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
      }

      // 准备可视化数据
      const vizSpinner = ora({
        text: chalk.cyan('正在生成HTML可视化页面...'),
        spinner: 'dots12',
      }).start();

      const vizData = prepareVisualizationData(detectData);

      // 生成HTML内容
      const htmlContent = generateVisualizationHtml(vizData);

      // 写入HTML文件
      fs.writeFileSync(outputPath, htmlContent, 'utf-8');
      vizSpinner.succeed(chalk.green('HTML可视化页面生成完成'));
      printSuccess(`可视化页面已保存到: ${outputPath}`);

      console.log(chalk.gray('─'.repeat(66)));
      console.log(chalk.green.bold('\n✓ 可视化页面生成完成!'));

    } catch (error: any) {
      printError(`可视化页面生成失败: ${error.message}`);
      if (options.verbose) {
        console.error(chalk.gray(error.stack));
      }
      process.exit(1);
    }
  });

/**
 * 准备可视化数据
 */
function prepareVisualizationData(detectData: DetectResult): any {
  // 评分分布
  const scoreBuckets = [
    { range: '0-20', min: 0, max: 20 },
    { range: '20-40', min: 20, max: 40 },
    { range: '40-60', min: 40, max: 60 },
    { range: '60-80', min: 60, max: 80 },
    { range: '80-100', min: 80, max: 100 },
  ];

  const scoreDistribution = scoreBuckets.map(bucket => {
    const count = detectData.scores.filter(s => s.score >= bucket.min && s.score < bucket.max).length;
    return {
      range: bucket.range,
      count,
      percentage: detectData.scores.length > 0 ? (count / detectData.scores.length) * 100 : 0,
    };
  });

  // 科室评分
  const deptMap = new Map<string, { total: number; count: number }>();
  for (const report of detectData.breakpoint_reports) {
    const dept = report.department || '未知科室';
    const scoreEntry = detectData.scores.find(s => s.patient_id === report.patient_id);
    if (!deptMap.has(dept)) {
      deptMap.set(dept, { total: 0, count: 0 });
    }
    const deptData = deptMap.get(dept)!;
    if (scoreEntry) {
      deptData.total += scoreEntry.score;
      deptData.count++;
    }
  }

  const departmentScores = Array.from(deptMap.entries())
    .filter(([, data]) => data.count > 0)
    .map(([department, data]) => ({
      department,
      avg_score: Math.round((data.total / data.count) * 10) / 10,
      patient_count: data.count,
    }))
    .sort((a, b) => b.avg_score - a.avg_score)
    .slice(0, 8);

  // 断点类型统计
  const typeCountMap = new Map<string, number>();
  for (const report of detectData.breakpoint_reports) {
    for (const bp of report.breakpoints) {
      const type = bp.type || '未知类型';
      typeCountMap.set(type, (typeCountMap.get(type) || 0) + 1);
    }
  }

  const breakpointTypeStats = Array.from(typeCountMap.entries())
    .map(([type, count]) => ({ type, count }))
    .sort((a, b) => b.count - a.count);

  // 高风险患者时间线
  const highRiskPatients = detectData.breakpoint_reports
    .filter(r => r.has_critical)
    .map(report => {
      const scoreEntry = detectData.scores.find(s => s.patient_id === report.patient_id);
      return {
        patient_id: report.patient_id,
        surgery_id: report.surgery_id,
        department: report.department || '未知科室',
        score: scoreEntry ? scoreEntry.score : 0,
        breakpoint_count: report.total_breakpoints,
        breakpoints: report.breakpoints,
      };
    })
    .sort((a, b) => a.score - b.score)
    .slice(0, 10);

  return {
    detect_time: detectData.detect_time,
    total_patients: detectData.total_patients,
    avg_score: detectData.scores.length > 0
      ? Math.round((detectData.scores.reduce((sum, s) => sum + s.score, 0) / detectData.scores.length) * 10) / 10
      : 0,
    score_distribution: scoreDistribution,
    department_scores: departmentScores,
    breakpoint_type_stats: breakpointTypeStats,
    high_risk_patients: highRiskPatients,
  };
}

/**
 * 生成可视化HTML
 */
function generateVisualizationHtml(data: any): string {
  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PACU转运交接信息断点检测 - 可视化报告</title>
  <script src="https://cdn.jsdelivr.net/npm/d3@7.8.5/dist/d3.min.js"></script>
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
      background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
      min-height: 100vh;
      padding: 20px;
      color: #e0e0e0;
    }
    .container {
      max-width: 1400px;
      margin: 0 auto;
    }
    h1 {
      text-align: center;
      color: #00d4ff;
      margin-bottom: 10px;
      font-size: 2em;
      text-shadow: 0 0 20px rgba(0, 212, 255, 0.5);
    }
    .subtitle {
      text-align: center;
      color: #888;
      margin-bottom: 30px;
    }
    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
      gap: 20px;
      margin-bottom: 30px;
    }
    .stat-card {
      background: rgba(255, 255, 255, 0.05);
      border-radius: 12px;
      padding: 20px;
      text-align: center;
      border: 1px solid rgba(255, 255, 255, 0.1);
    }
    .stat-value {
      font-size: 2.5em;
      font-weight: bold;
      color: #00d4ff;
      text-shadow: 0 0 10px rgba(0, 212, 255, 0.3);
    }
    .stat-label {
      color: #888;
      margin-top: 5px;
      font-size: 0.9em;
    }
    .chart-section {
      background: rgba(255, 255, 255, 0.03);
      border-radius: 12px;
      padding: 25px;
      margin-bottom: 25px;
      border: 1px solid rgba(255, 255, 255, 0.08);
    }
    .chart-title {
      color: #fff;
      margin-bottom: 20px;
      font-size: 1.3em;
      border-left: 4px solid #00d4ff;
      padding-left: 15px;
    }
    .charts-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 25px;
    }
    @media (max-width: 900px) {
      .charts-row {
        grid-template-columns: 1fr;
      }
    }
    .chart-container {
      background: rgba(0, 0, 0, 0.2);
      border-radius: 8px;
      padding: 15px;
    }
    svg {
      width: 100%;
      height: auto;
    }
    .axis-label {
      fill: #888;
      font-size: 12px;
    }
    .bar {
      transition: opacity 0.3s;
    }
    .bar:hover {
      opacity: 0.8;
    }
    .tooltip {
      position: absolute;
      background: rgba(0, 0, 0, 0.85);
      color: #fff;
      padding: 10px 15px;
      border-radius: 6px;
      font-size: 13px;
      pointer-events: none;
      z-index: 100;
      box-shadow: 0 4px 15px rgba(0, 0, 0, 0.5);
      border: 1px solid rgba(255, 255, 255, 0.1);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 15px;
    }
    th, td {
      padding: 12px 15px;
      text-align: left;
      border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    }
    th {
      background: rgba(0, 212, 255, 0.1);
      color: #00d4ff;
      font-weight: 600;
    }
    tr:hover {
      background: rgba(255, 255, 255, 0.05);
    }
    .score-low { color: #ff4757; }
    .score-mid { color: #ffa502; }
    .score-high { color: #2ed573; }
    .legend-item {
      display: inline-block;
      margin-right: 20px;
      font-size: 13px;
    }
    .legend-color {
      display: inline-block;
      width: 14px;
      height: 14px;
      border-radius: 3px;
      margin-right: 6px;
      vertical-align: middle;
    }
  </style>
</head>
<body>
  <div class="container">
    <h1>🏥 PACU转运交接信息断点检测报告</h1>
    <p class="subtitle">生成时间: ${new Date().toLocaleString('zh-CN')}</p>

    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-value">${data.total_patients}</div>
        <div class="stat-label">患者总数</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${data.avg_score}</div>
        <div class="stat-label">平均完整度评分</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${data.high_risk_patients.length}</div>
        <div class="stat-label">高风险患者</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">${data.breakpoint_type_stats.reduce((sum: number, t: any) => sum + t.count, 0)}</div>
        <div class="stat-label">断点总数</div>
      </div>
    </div>

    <div class="charts-row">
      <div class="chart-section">
        <div class="chart-title">📊 评分分布直方图</div>
        <div class="chart-container" id="histogram-chart"></div>
      </div>
      <div class="chart-section">
        <div class="chart-title">🥧 断点类型分布</div>
        <div class="chart-container" id="pie-chart"></div>
      </div>
    </div>

    <div class="chart-section">
      <div class="chart-title">🏆 科室评分排名</div>
      <div class="chart-container" id="radar-chart"></div>
    </div>

    <div class="chart-section">
      <div class="chart-title">⚠️ 高风险患者时间线</div>
      <div class="chart-container" id="timeline-chart"></div>
    </div>

    <div class="chart-section">
      <div class="chart-title">📋 整改清单</div>
      <div id="fix-list"></div>
    </div>
  </div>

  <script>
    // 数据
    const vizData = ${JSON.stringify(data, null, 2)};

    // 颜色映射
    const COLORS = {
      '趋势断崖': '#ff4757',
      '节点缺失': '#ffa502',
      '时间倒置': '#ff6b81',
      '数据延迟': '#3742fa',
      '数据矛盾': '#a55eea',
      '评估缺失': '#2ed573',
      '未知类型': '#747d8c'
    };

    // 评分颜色
    function getScoreColor(score) {
      if (score < 40) return '#ff4757';
      if (score < 60) return '#ffa502';
      return '#2ed573';
    }

    // 直方图
    function drawHistogram() {
      const container = d3.select('#histogram-chart');
      const width = container.node().getBoundingClientRect().width;
      const height = 300;
      const margin = { top: 20, right: 20, bottom: 40, left: 50 };

      container.selectAll('*').remove();

      const svg = container.append('svg')
        .attr('viewBox', \`0 0 \${width} \${height}\`)
        .attr('height', height);

      const data = vizData.score_distribution;
      const maxCount = Math.max(...data.map(d => d.count), 1);

      const x = d3.scaleBand()
        .domain(data.map(d => d.range))
        .range([margin.left, width - margin.right])
        .padding(0.3);

      const y = d3.scaleLinear()
        .domain([0, maxCount])
        .nice()
        .range([height - margin.bottom, margin.top]);

      // 网格线
      svg.append('g')
        .attr('class', 'grid')
        .selectAll('line')
        .data(y.ticks(5))
        .join('line')
        .attr('x1', margin.left)
        .attr('x2', width - margin.right)
        .attr('y1', d => y(d))
        .attr('y2', d => y(d))
        .attr('stroke', 'rgba(255,255,255,0.1)');

      // 柱状图
      svg.append('g')
        .selectAll('rect')
        .data(data)
        .join('rect')
        .attr('class', 'bar')
        .attr('x', d => x(d.range))
        .attr('y', d => y(d.count))
        .attr('width', x.bandwidth())
        .attr('height', d => y(0) - y(d.count))
        .attr('fill', d => getScoreColor((parseInt(d.range.split('-')[0]) + parseInt(d.range.split('-')[1])) / 2))
        .attr('rx', 4);

      // 数值标签
      svg.append('g')
        .selectAll('text')
        .data(data)
        .join('text')
        .attr('x', d => x(d.range) + x.bandwidth() / 2)
        .attr('y', d => y(d.count) - 8)
        .attr('text-anchor', 'middle')
        .attr('fill', '#fff')
        .attr('font-size', '12px')
        .text(d => d.count > 0 ? d.count : '');

      // X轴
      svg.append('g')
        .attr('transform', \`translate(0,\${height - margin.bottom})\`)
        .call(d3.axisBottom(x))
        .attr('color', '#888');

      // Y轴
      svg.append('g')
        .attr('transform', \`translate(\${margin.left},0)\`)
        .call(d3.axisLeft(y).ticks(5))
        .attr('color', '#888');
    }

    // 饼图
    function drawPieChart() {
      const container = d3.select('#pie-chart');
      const size = Math.min(container.node().getBoundingClientRect().width, 300);
      const radius = size / 2 - 20;

      container.selectAll('*').remove();

      const svg = container.append('svg')
        .attr('viewBox', \`0 0 \${size} \${size}\`)
        .attr('width', size)
        .attr('height', size);

      const data = vizData.breakpoint_type_stats;
      const total = data.reduce((sum, d) => sum + d.count, 0);

      const color = d3.scaleOrdinal()
        .domain(data.map(d => d.type))
        .range(Object.values(COLORS));

      const pie = d3.pie().value(d => d.count).sort(null);
      const arc = d3.arc().innerRadius(radius * 0.4).outerRadius(radius);

      const arcs = svg.append('g')
        .attr('transform', \`translate(\${size / 2},\${size / 2})\`)
        .selectAll('path')
        .data(pie(data))
        .join('path')
        .attr('d', arc)
        .attr('fill', d => COLORS[d.data.type] || COLORS['未知类型'])
        .attr('stroke', '#1a1a2e')
        .attr('stroke-width', 2);

      // 图例
      const legend = container.append('div')
        .style('display', 'flex')
        .style('flex-wrap', 'wrap')
        .style('margin-top', '15px')
        .style('gap', '10px');

      data.forEach(d => {
        const item = legend.append('div').attr('class', 'legend-item');
        item.append('span')
          .style('background', COLORS[d.type] || COLORS['未知类型'])
          .attr('class', 'legend-color');
        item.append('span')
          .style('color', '#888')
          .text(\`\${d.type}: \${d.count} (\${((d.count / total) * 100).toFixed(1)}%)\`);
      });
    }

    // 雷达图 - 多科室叠加显示
    function drawRadarChart() {
      const container = d3.select('#radar-chart');
      const width = container.node().getBoundingClientRect().width;
      const height = 400;
      const margin = 80;
      const radius = Math.min(width, height) / 2 - margin;

      container.selectAll('*').remove();

      const svg = container.append('svg')
        .attr('viewBox', \`0 0 \${width} \${height}\`)
        .attr('height', height);

      const deptData = vizData.department_scores;
      const maxScore = 100;

      // 科室颜色映射
      const DEPT_COLORS = [
        '#00d4ff', '#ff6b6b', '#feca57', '#48dbfb',
        '#ff9ff3', '#54a0ff', '#5f27cd', '#00d2d2'
      ];

      // 角度：每个科室一个维度（从中心放射）
      const numDepts = deptData.length;
      const angleSlice = (2 * Math.PI) / numDepts;

      const r = d3.scaleLinear()
        .domain([0, maxScore])
        .range([0, radius]);

      const g = svg.append('g')
        .attr('transform', \`translate(\${width / 2},\${height / 2})\`);

      // 背景圆和刻度
      [20, 40, 60, 80, 100].forEach(level => {
        g.append('circle')
          .attr('r', r(level))
          .attr('fill', 'none')
          .attr('stroke', 'rgba(255,255,255,0.1)')
          .attr('stroke-dasharray', '4,4');

        g.append('text')
          .attr('y', -r(level) - 5)
          .attr('text-anchor', 'middle')
          .attr('fill', '#666')
          .attr('font-size', '10px')
          .text(level);
      });

      // 维度线（从中心到每个科室）
      deptData.forEach((d, i) => {
        const angle = angleSlice * i - Math.PI / 2;
        const x2 = Math.cos(angle) * radius;
        const y2 = Math.sin(angle) * radius;

        g.append('line')
          .attr('x1', 0)
          .attr('y1', 0)
          .attr('x2', x2)
          .attr('y2', y2)
          .attr('stroke', 'rgba(255,255,255,0.15)')
          .attr('stroke-width', 1);
      });

      // 科室名称标签
      deptData.forEach((d, i) => {
        const angle = angleSlice * i - Math.PI / 2;
        const labelRadius = radius + 30;
        const x = Math.cos(angle) * labelRadius;
        const y = Math.sin(angle) * labelRadius;

        g.append('text')
          .attr('x', x)
          .attr('y', y)
          .attr('text-anchor', 'middle')
          .attr('dominant-baseline', 'middle')
          .attr('fill', '#e0e0e0')
          .attr('font-size', '11px')
          .text(d.department.length > 6 ? d.department.substring(0, 5) + '…' : d.department);
      });

      // 存储每个科室的可见状态
      const visibleState = new Map(deptData.map((d, i) => [d.department, true]));

      // 绘制每个科室的多边形
      deptData.forEach((dept, deptIdx) => {
        const color = DEPT_COLORS[deptIdx % DEPT_COLORS.length];
        const points = [];

        // 科室的评分点（在对应维度上）
        const angle = angleSlice * deptIdx - Math.PI / 2;
        const px = Math.cos(angle) * r(dept.avg_score);
        const py = Math.sin(angle) * r(dept.avg_score);
        points.push({ x: px, y: py });

        // 连接中心点和评分点形成楔形
        const polygonPoints = [
          { x: 0, y: 0 },
          { x: px, y: py },
          { x: px * 0.3, y: py * 0.3 } // 回到靠近中心的位置
        ];

        const polygon = g.append('polygon')
          .attr('points', polygonPoints.map(p => \`\${p.x},\${p.y}\`).join(' '))
          .attr('fill', color)
          .attr('fill-opacity', 0.25)
          .attr('stroke', color)
          .attr('stroke-width', 2)
          .attr('stroke-opacity', 0.8)
          .style('cursor', 'pointer')
          .style('transition', 'fill-opacity 0.3s');

        // 数据点
        g.append('circle')
          .attr('cx', px)
          .attr('cy', py)
          .attr('r', 6)
          .attr('fill', color)
          .attr('stroke', '#1a1a2e')
          .attr('stroke-width', 2)
          .style('cursor', 'pointer');

        // 评分标注
        g.append('text')
          .attr('x', px * 1.15)
          .attr('y', py * 1.15)
          .attr('text-anchor', 'middle')
          .attr('dominant-baseline', 'middle')
          .attr('fill', color)
          .attr('font-size', '11px')
          .attr('font-weight', 'bold')
          .text(dept.avg_score.toFixed(1));
      });

      // 图例容器
      const legendContainer = container.append('div')
        .style('display', 'flex')
        .style('flex-wrap', 'wrap')
        .style('gap', '12px')
        .style('margin-top', '15px')
        .style('justify-content', 'center');

      // 创建图例项
      deptData.forEach((dept, i) => {
        const color = DEPT_COLORS[i % DEPT_COLORS.length];
        const legendItem = legendContainer.append('div')
          .attr('class', 'legend-item')
          .style('cursor', 'pointer')
          .style('padding', '4px 8px')
          .style('border-radius', '4px')
          .style('background', 'rgba(255,255,255,0.05)')
          .style('opacity', 1)
          .style('transition', 'opacity 0.3s, background 0.3s');

        const colorBox = legendItem.append('span')
          .style('display', 'inline-block')
          .style('width', '14px')
          .style('height', '14px')
          .style('border-radius', '3px')
          .style('background', color)
          .style('margin-right', '6px')
          .style('vertical-align', 'middle');

        const label = legendItem.append('span')
          .style('color', '#ccc')
          .style('font-size', '12px');

        label.text(\`\${dept.department}: \${dept.avg_score}分(\${dept.patient_count}人)\`);

        // 点击图例切换显示/隐藏
        legendItem.on('click', function() {
          const isVisible = visibleState.get(dept.department);
          visibleState.set(dept.department, !isVisible);

          // 更新所有同名多边形和数据点的透明度
          g.selectAll('polygon')
            .filter(function() {
              return d3.select(this).attr('fill') === color;
            })
            .style('fill-opacity', isVisible ? 0 : 0.25)
            .style('stroke-opacity', isVisible ? 0 : 0.8);

          g.selectAll('circle')
            .filter(function(d, j, nodes) {
              const cx = d3.select(this).attr('cx');
              const cy = d3.select(this).attr('cy');
              const angle = angleSlice * i - Math.PI / 2;
              const expectedPx = Math.cos(angle) * r(dept.avg_score);
              const expectedPy = Math.sin(angle) * r(dept.avg_score);
              return Math.abs(parseFloat(cx) - expectedPx) < 1 &&
                     Math.abs(parseFloat(cy) - expectedPy) < 1;
            })
            .style('opacity', isVisible ? 0 : 1);

          legendItem.style('opacity', isVisible ? 0.4 : 1);
          legendItem.style('background', isVisible ? 'rgba(255,255,255,0.02)' : 'rgba(255,255,255,0.08)');
        });

        // 悬停效果
        legendItem.on('mouseenter', function() {
          if (visibleState.get(dept.department)) {
            legendItem.style('background', 'rgba(255,255,255,0.1)');
          }
        });
        legendItem.on('mouseleave', function() {
          if (visibleState.get(dept.department)) {
            legendItem.style('background', 'rgba(255,255,255,0.05)');
          }
        });
      });
    }

    // 时间线
    function drawTimeline() {
      const container = d3.select('#timeline-chart');
      const width = container.node().getBoundingClientRect().width;
      const height = Math.max(300, vizData.high_risk_patients.length * 45 + 40);
      const margin = { top: 30, right: 30, bottom: 30, left: 100 };

      container.selectAll('*').remove();

      const svg = container.append('svg')
        .attr('viewBox', \`0 0 \${width} \${height}\`)
        .attr('height', height);

      const data = vizData.high_risk_patients;

      const y = d3.scaleBand()
        .domain(data.map(d => d.patient_id))
        .range([margin.top, height - margin.bottom])
        .padding(0.4);

      // Y轴标签
      svg.append('g')
        .selectAll('text')
        .data(data)
        .join('text')
        .attr('x', margin.left - 10)
        .attr('y', d => y(d.patient_id) + y.bandwidth() / 2)
        .attr('text-anchor', 'end')
        .attr('dominant-baseline', 'middle')
        .attr('fill', d => getScoreColor(d.score))
        .attr('font-size', '12px')
        .text(d => d.patient_id);

      // 时间线轴
      const timelineWidth = width - margin.left - margin.right;
      svg.append('line')
        .attr('x1', margin.left)
        .attr('x2', width - margin.right)
        .attr('y1', height / 2)
        .attr('y2', height / 2)
        .attr('stroke', 'rgba(255,255,255,0.3)')
        .attr('stroke-width', 3)
        .attr('stroke-linecap', 'round');

      // 节点
      data.forEach(d => {
        const cx = margin.left + timelineWidth * 0.5;
        const cy = y(d.patient_id) + y.bandwidth() / 2;
        const color = getScoreColor(d.score);

        svg.append('circle')
          .attr('cx', cx)
          .attr('cy', cy)
          .attr('r', 12)
          .attr('fill', color)
          .attr('stroke', '#1a1a2e')
          .attr('stroke-width', 2);

        svg.append('text')
          .attr('x', cx)
          .attr('y', cy)
          .attr('text-anchor', 'middle')
          .attr('dominant-baseline', 'middle')
          .attr('fill', '#fff')
          .attr('font-size', '10px')
          .attr('font-weight', 'bold')
          .text(d.score.toFixed(0));
      });

      // 标签
      svg.append('text')
        .attr('x', margin.left)
        .attr('y', height - 10)
        .attr('fill', '#666')
        .attr('font-size', '10px')
        .text('出手术室');

      svg.append('text')
        .attr('x', width - margin.right)
        .attr('y', height - 10)
        .attr('text-anchor', 'end')
        .attr('fill', '#666')
        .attr('font-size', '10px')
        .text('入PACU');
    }

    // 整改清单表格
    function drawFixList() {
      const container = d3.select('#fix-list');
      const data = vizData.breakpoint_type_stats;

      if (data.length === 0) {
        container.append('p').attr('style', 'color:#888;text-align:center;padding:20px;').text('暂无数据');
        return;
      }

      const table = container.append('table');
      table.append('thead').append('tr')
        .selectAll('th')
        .data(['断点类型', '数量', '严重程度', '整改建议'])
        .join('th')
        .text(d => d);

      const tbody = table.append('tbody');
      const suggestions = {
        '趋势断崖': '检查监护设备数据采集稳定性',
        '节点缺失': '补充缺失的计费/评估节点记录',
        '时间倒置': '核对并纠正时间戳记录',
        '数据延迟': '优化数据传输链路或升级设备',
        '数据矛盾': '核查多源数据一致性',
        '评估缺失': '补充PACU入室评估内容',
        '未知类型': '进一步分析断点原因'
      };

      data.forEach(d => {
        const severity = d.count > 10 ? '高' : d.count > 5 ? '中' : '低';
        tbody.append('tr')
          .selectAll('td')
          .data([d.type, d.count, severity, suggestions[d.type] || suggestions['未知类型']])
          .join('td')
          .attr('style', (s, i) => i === 2 ? (s === '高' ? 'color:#ff4757' : s === '中' ? 'color:#ffa502' : 'color:#2ed573') : 'color:#e0e0e0')
          .text(t => t);
      });
    }

    // 初始化
    drawHistogram();
    drawPieChart();
    drawRadarChart();
    drawTimeline();
    drawFixList();

    // 响应式
    window.addEventListener('resize', () => {
      drawHistogram();
      drawRadarChart();
    });
  </script>
</body>
</html>`;
}