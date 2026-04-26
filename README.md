# PACU Handoff Breakpoint Detector

麻醉复苏室转运交接信息断点检测与整改清单生成系统

## 项目简介

本系统对接手麻系统末段监护数据、PACU入室护理评估单、HIS计费节点，检测全身麻醉患者转运过程中的信息断点，用SPC EWMA量化断点严重程度，输出交接信息完整度评分和缺失节点整改清单。

## 核心功能

- **三源数据适配层**：读取并解析手麻末段监护数据、PACU入室评估单、HIS计费节点
- **SPC EWMA引擎**：使用指数加权移动平均法检测监护趋势断崖
- **时间对齐引擎**：将三源时间戳在统一时间轴上对齐，识别延迟、缺失和倒置
- **断点检测规则引擎**：检测6类断点（趋势断崖、节点缺失、时间倒置、数据延迟、数据矛盾、评估缺失）
- **交接信息完整度评分**：计算0-100分完整度评分
- **整改清单生成器**：生成结构化整改清单，含优先级排序
- **CLI工具**：TypeScript命令行工具，支持detect/report/visualize子命令
- **HTML可视化看板**：D3.js实现患者评分分布直方图、科室评分雷达图、断点类型饼图、高风险患者时间线

## 技术栈

- **Python**：核心引擎（SPC EWMA、时间对齐、断点检测、评分引擎）
- **TypeScript/Node.js**：CLI工具 + HTML可视化

## 目录结构

```
pacu-handoff-breakpoint-detector/
├── src/                    # Python源码
│   ├── data_sim/          # 数据模拟层
│   ├── core/              # 核心引擎
│   └── cli/               # CLI入口
├── cli/                   # TypeScript CLI
│   └── src/              # TypeScript源码
├── html/                  # HTML可视化
├── data/                  # 模拟数据
├── templates/             # 模板文件
├── README.md
└── buymeacoffee.png
```

## 安装依赖

### Python依赖

```bash
# 创建虚拟环境（可选但推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

**Python依赖说明**：
| 包名 | 版本 | 用途 |
|------|------|------|
| numpy | ≥1.21 | 数值计算 |
| scipy | ≥1.7 | 科学计算 |
| pandas | ≥1.3 | 数据处理 |
| faker | ≥13.0 | 模拟数据生成 |
| click | ≥8.0 | CLI框架 |
| pyyaml | ≥6.0 | 配置文件 |

### Node.js依赖

```bash
cd cli
npm install
npm run build
```

**Node.js依赖说明**：
| 包名 | 版本 | 用途 |
|------|------|------|
| typescript | ^5.0 | TypeScript编译 |
| commander | ^11.0 | CLI框架 |
| chalk | ^5.0 | 彩色输出 |
| ora | ^7.0 | 进度条 |
| d3 | ^7.8 | 数据可视化 |

## 使用方法

### 完整工作流程

```bash
# 1. 生成模拟数据（生成100条患者转运记录）
python -m src.cli generate -d ./data -n 100

# 2. 执行断点检测
cd cli
node dist/index.js detect -d ../data -o ../detect_result.json

# 3. 生成统计报告
node dist/index.js report -i ../detect_result.json -o ../report.json

# 4. 生成HTML可视化
node dist/index.js visualize -i ../detect_result.json -o ../html/visualization.html
```

### 命令详解

#### Python CLI（数据生成）

```bash
python -m src.cli [OPTIONS]
```

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--generate-data`, `-g` | 生成模拟数据 | false |
| `--data-dir`, `-d` | 数据输出目录 | ./data |
| `--num`, `-n` | 生成记录数量 | 100 |

#### detect 子命令（断点检测）

```bash
node dist/index.js detect [OPTIONS]
```

| 参数 | 短参数 | 说明 | 默认值 |
|------|--------|------|--------|
| `--data-dir` | `-d` | 数据目录路径 | ../data |
| `--output` | `-o` | 检测结果输出文件 | ./detect_result.json |
| `--verbose` | `-v` | 显示详细日志 | false |

**检测结果输出格式** (`detect_result.json`)：

```json
{
  "detect_time": "2026-04-26T10:30:00",
  "total_patients": 100,
  "breakpoint_reports": [
    {
      "patient_id": "P001",
      "surgery_id": "S001",
      "department": "麻醉科",
      "total_breakpoints": 2,
      "has_critical": true,
      "breakpoints": [
        {
          "type": "趋势断崖",
          "severity": "critical",
          "description": "出室5分钟内血氧饱和度下降超过15%"
        }
      ]
    }
  ],
  "scores": [
    {
      "patient_id": "P001",
      "surgery_id": "S001",
      "score": 72.5,
      "deductions": {"趋势断崖": 15, "节点缺失": 12.5}
    }
  ],
  "distribution": {
    "0-20": 2,
    "20-40": 5,
    "40-60": 18,
    "60-80": 45,
    "80-100": 30
  }
}
```

#### report 子命令（统计报告）

```bash
node dist/index.js report [OPTIONS]
```

| 参数 | 短参数 | 说明 | 默认值 |
|------|--------|------|--------|
| `--input` | `-i` | 检测结果文件路径 | ../detect_result.json |
| `--output` | `-o` | 报告输出文件路径 | ../report.json |
| `--verbose` | `-v` | 显示详细日志 | false |

**控制台输出示例**：

```
╔══════════════════════════════════════════════════════════════╗
║  PACU Handoff - 完整度评分统计报告                           ║
╚══════════════════════════════════════════════════════════════╝
──────────────────────────────────────────────────────────
✓ 报告生成时间: 2026/4/26 10:35:00
✓ 检测患者总数: 100 人
  - 平均完整度评分: 68.5

评分分布直方图:
███████████████████████████████████ 80-100 (30人, 30.0%)
████████████████████ 60-80 (45人, 45.0%)
████████████████ 40-60 (18人, 18.0%)
█████ 20-40 (5人, 5.0%)
██ 0-20 (2人, 2.0%)
```

#### visualize 子命令（HTML可视化）

```bash
node dist/index.js visualize [OPTIONS]
```

| 参数 | 短参数 | 说明 | 默认值 |
|------|--------|------|--------|
| `--input` | `-i` | 检测结果文件路径 | ../detect_result.json |
| `--output` | `-o` | HTML输出文件路径 | ../html/visualization.html |
| `--verbose` | `-v` | 显示详细日志 | false |

**HTML可视化页面包含**：
- 患者评分分布直方图（D3.js柱状图）
- 科室评分雷达图（多科室叠加半透明显示）
- 断点类型分布饼图（6类断点占比）
- 高风险患者时间线（Top-10评分最低患者）
- 整改清单表格（可排序筛选）

## 输出文件说明

| 文件 | 说明 | 格式 |
|------|------|------|
| `detect_result.json` | 断点检测原始结果 | JSON，含每位患者的断点详情和评分 |
| `report.json` | 统计报告汇总 | JSON，含评分分布、科室排名、断点排行 |
| `visualization.html` | HTML可视化页面 | 单一HTML文件，可直接在浏览器打开 |

### detect_result.json 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `detect_time` | string | 检测执行时间（ISO格式） |
| `total_patients` | number | 检测患者总数 |
| `breakpoint_reports` | array | 每位患者的断点报告数组 |
| `breakpoint_reports[].patient_id` | string | 患者ID |
| `breakpoint_reports[].surgery_id` | string | 手术ID |
| `breakpoint_reports[].department` | string | 科室名称 |
| `breakpoint_reports[].total_breakpoints` | number | 断点总数 |
| `breakpoint_reports[].has_critical` | boolean | 是否存在危重断点 |
| `breakpoint_reports[].breakpoints` | array | 断点详情数组 |
| `breakpoint_reports[].breakpoints[].type` | string | 断点类型（6类之一） |
| `breakpoint_reports[].breakpoints[].severity` | string | 严重程度（critical/high/medium/low） |
| `breakpoints[].description` | string | 断点描述文本 |
| `scores` | array | 评分详情数组 |
| `scores[].patient_id` | string | 患者ID |
| `scores[].score` | number | 完整度评分（0-100） |
| `scores[].deductions` | object | 各类型断点扣分明细 |

### 断点类型说明

| 类型 | 说明 | 扣分权重 |
|------|------|----------|
| 趋势断崖 | 监护数据出现显著偏离（如出室时血氧骤降） | 15-25 |
| 节点缺失 | 必填计费/评估节点缺失 | 10-20 |
| 时间倒置 | 时间戳顺序错误（后节点早于前节点） | 20-30 |
| 数据延迟 | 数据传输延迟超过阈值 | 5-15 |
| 数据矛盾 | 多源数据不一致（如计费与实际不符） | 10-20 |
| 评估缺失 | PACU入室评估内容不完整 | 8-15 |

## 适用场景

- 麻醉科/PACU质量控制：监测转运交接信息完整性
- 手术室转运交接管理：识别高风险患者和薄弱环节
- 医院质控办数据分析：生成科室对比和整改建议
- 信息科接口监控：发现数据同步异常

## 示例输出截图描述

### detect 命令输出
```
断点检测详情:
──────────────────────────────────────────────────────────────────────────────
患者ID      手术ID      评分   断点数  严重   断点类型
──────────────────────────────────────────────────────────────────────────────
P001        S001         72        2    ●     趋势断崖, 节点缺失
P002        S002         85        1    ○     数据延迟
P003        S003         45        3    ●     趋势断崖, 时间倒置, 评估缺失
...
──────────────────────────────────────────────────────────────────────────────

⚠ 高风险患者 (需要重点关注):
  ● P003 (评分: 45, 断点: 3)
  ● P015 (评分: 52, 断点: 2)
  ● P028 (评分: 58, 断点: 2)
```

### HTML可视化页面
打开 `visualization.html` 可看到：
- **顶部统计卡片**：患者总数、平均评分、高风险患者数、断点总数
- **评分分布直方图**：5个评分区间（0-20/20-40/40-60/60-80/80-100）的患者数量柱状图
- **断点类型饼图**：6种断点类型的占比（带颜色图例）
- **科室评分雷达图**：多科室评分对比，可点击图例切换显示
- **高风险患者时间线**：Top-10低分患者的时间轴可视化
- **整改清单表格**：按类型列出断点数量、严重程度和整改建议

## 适用场景

- 麻醉科/PACU质量控制
- 手术室转运交接管理
- 医院质控办数据分析
- 信息科接口监控

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
