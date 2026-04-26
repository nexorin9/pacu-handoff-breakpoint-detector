# PACU Handoff Breakpoint Detector

Information Breakpoint Detection and Remediation Checklist Generation System for Post-Anesthesia Care Unit (PACU) Transfer and Handoff

## Project Overview

This system integrates end-of-procedure monitoring data from the surgical system, PACU admission nursing assessment forms, and HIS billing nodes. It detects information breakpoints during the transfer process of general anesthesia patients, quantifies breakpoint severity using SPC EWMA, and outputs handoff information completeness scores along with missing node remediation checklists.

## Core Features

- **Three-Source Data Adapter Layer**: Reads and parses end-of-procedure monitoring data, PACU admission assessment forms, and HIS billing nodes
- **SPC EWMA Engine**: Uses Exponentially Weighted Moving Average to detect monitoring trend cliffs
- **Time Alignment Engine**: Aligns three-source timestamps on a unified timeline to identify delays, missing data, and inversions
- **Breakpoint Detection Rule Engine**: Detects 6 types of breakpoints (trend cliff, missing node, time inversion, data delay, data contradiction, assessment missing)
- **Handoff Information Completeness Scoring**: Calculates 0-100 completeness score
- **Remediation Checklist Generator**: Generates structured remediation checklists with priority ranking
- **CLI Tool**: TypeScript command-line tool supporting detect/report/visualize subcommands
- **HTML Visualization Dashboard**: D3.js implementation with patient score distribution histogram, department score radar chart, breakpoint type pie chart, high-risk patient timeline

## Tech Stack

- **Python**: Core engine (SPC EWMA, time alignment, breakpoint detection, scoring engine)
- **TypeScript/Node.js**: CLI tool + HTML visualization

## Directory Structure

```
pacu-handoff-breakpoint-detector/
├── src/                    # Python source code
│   ├── data_sim/          # Data simulation layer
│   ├── core/              # Core engine
│   └── cli/               # CLI entry point
├── cli/                   # TypeScript CLI
│   └── src/              # TypeScript source code
├── html/                  # HTML visualization
├── data/                  # Simulated data
├── templates/             # Template files
├── README.md
└── buymeacoffee.png
```

## Installation

### Python Dependencies

```bash
# Create virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

**Python Dependencies**:
| Package | Version | Purpose |
|---------|---------|---------|
| numpy | ≥1.21 | Numerical computation |
| scipy | ≥1.7 | Scientific computing |
| pandas | ≥1.3 | Data processing |
| faker | ≥13.0 | Simulated data generation |
| click | ≥8.0 | CLI framework |
| pyyaml | ≥6.0 | Configuration files |

### Node.js Dependencies

```bash
cd cli
npm install
npm run build
```

**Node.js Dependencies**:
| Package | Version | Purpose |
|---------|---------|---------|
| typescript | ^5.0 | TypeScript compilation |
| commander | ^11.0 | CLI framework |
| chalk | ^5.0 | Colored output |
| ora | ^7.0 | Progress bar |
| d3 | ^7.8 | Data visualization |

## Usage

### Complete Workflow

```bash
# 1. Generate simulated data (generates 100 patient transfer records)
python -m src.cli generate -d ./data -n 100

# 2. Execute breakpoint detection
cd cli
node dist/index.js detect -d ../data -o ../detect_result.json

# 3. Generate statistical report
node dist/index.js report -i ../detect_result.json -o ../report.json

# 4. Generate HTML visualization
node dist/index.js visualize -i ../detect_result.json -o ../html/visualization.html
```

### Command Details

#### Python CLI (Data Generation)

```bash
python -m src.cli [OPTIONS]
```

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--generate-data`, `-g` | Generate simulated data | false |
| `--data-dir`, `-d` | Data output directory | ./data |
| `--num`, `-n` | Number of records to generate | 100 |

#### detect Subcommand (Breakpoint Detection)

```bash
node dist/index.js detect [OPTIONS]
```

| Parameter | Short | Description | Default |
|-----------|-------|-------------|---------|
| `--data-dir` | `-d` | Data directory path | ../data |
| `--output` | `-o` | Detection result output file | ./detect_result.json |
| `--verbose` | `-v` | Show detailed logs | false |

**Detection Result Output Format** (`detect_result.json`):

```json
{
  "detect_time": "2026-04-26T10:30:00",
  "total_patients": 100,
  "breakpoint_reports": [
    {
      "patient_id": "P001",
      "surgery_id": "S001",
      "department": "Anesthesiology Dept",
      "total_breakpoints": 2,
      "has_critical": true,
      "breakpoints": [
        {
          "type": "Trend Cliff",
          "severity": "critical",
          "description": "SpO2 dropped more than 15% within 5 minutes after room exit"
        }
      ]
    }
  ],
  "scores": [
    {
      "patient_id": "P001",
      "surgery_id": "S001",
      "score": 72.5,
      "deductions": {"Trend Cliff": 15, "Missing Node": 12.5}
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

#### report Subcommand (Statistical Report)

```bash
node dist/index.js report [OPTIONS]
```

| Parameter | Short | Description | Default |
|-----------|-------|-------------|---------|
| `--input` | `-i` | Detection result file path | ../detect_result.json |
| `--output` | `-o` | Report output file path | ../report.json |
| `--verbose` | `-v` | Show detailed logs | false |

**Console Output Example**:

```
╔══════════════════════════════════════════════════════════════╗
║  PACU Handoff - Completeness Score Statistical Report       ║
╚══════════════════════════════════════════════════════════════╝
──────────────────────────────────────────────────────────
✓ Report generated at: 2026/4/26 10:35:00
✓ Total patients detected: 100
  - Average completeness score: 68.5

Score Distribution Histogram:
███████████████████████████████████ 80-100 (30 patients, 30.0%)
████████████████████ 60-80 (45 patients, 45.0%)
████████████████ 40-60 (18 patients, 18.0%)
█████ 20-40 (5 patients, 5.0%)
██ 0-20 (2 patients, 2.0%)
```

#### visualize Subcommand (HTML Visualization)

```bash
node dist/index.js visualize [OPTIONS]
```

| Parameter | Short | Description | Default |
|-----------|-------|-------------|---------|
| `--input` | `-i` | Detection result file path | ../detect_result.json |
| `--output` | `-o` | HTML output file path | ../html/visualization.html |
| `--verbose` | `-v` | Show detailed logs | false |

**HTML Visualization Page Includes**:
- Patient score distribution histogram (D3.js bar chart)
- Department score radar chart (multi-department overlaid semi-transparent display)
- Breakpoint type distribution pie chart (6 types of breakpoints)
- High-risk patient timeline (Top-10 lowest score patients)
- Remediation checklist table (sortable and filterable)

## Output File Description

| File | Description | Format |
|------|-------------|--------|
| `detect_result.json` | Raw breakpoint detection results | JSON, contains breakpoint details and scores for each patient |
| `report.json` | Statistical report summary | JSON, contains score distribution, department ranking, breakpoint ranking |
| `visualization.html` | HTML visualization page | Single HTML file, can be opened directly in browser |

### detect_result.json Field Description

| Field | Type | Description |
|-------|------|-------------|
| `detect_time` | string | Detection execution time (ISO format) |
| `total_patients` | number | Total number of patients detected |
| `breakpoint_reports` | array | Array of breakpoint reports for each patient |
| `breakpoint_reports[].patient_id` | string | Patient ID |
| `breakpoint_reports[].surgery_id` | string | Surgery ID |
| `breakpoint_reports[].department` | string | Department name |
| `breakpoint_reports[].total_breakpoints` | number | Total number of breakpoints |
| `breakpoint_reports[].has_critical` | boolean | Whether critical breakpoints exist |
| `breakpoint_reports[].breakpoints` | array | Array of breakpoint details |
| `breakpoint_reports[].breakpoints[].type` | string | Breakpoint type (one of 6 types) |
| `breakpoint_reports[].breakpoints[].severity` | string | Severity level (critical/high/medium/low) |
| `breakpoints[].description` | string | Breakpoint description text |
| `scores` | array | Array of score details |
| `scores[].patient_id` | string | Patient ID |
| `scores[].score` | number | Completeness score (0-100) |
| `scores[].deductions` | object | Deduction details by breakpoint type |

### Breakpoint Type Description

| Type | Description | Deduction Weight |
|------|-------------|-----------------|
| Trend Cliff | Significant deviation in monitoring data (e.g., SpO2 sudden drop at room exit) | 15-25 |
| Missing Node | Required billing/assessment node is missing | 10-20 |
| Time Inversion | Timestamp order error (later node earlier than earlier node) | 20-30 |
| Data Delay | Data transmission delay exceeds threshold | 5-15 |
| Data Contradiction | Multi-source data inconsistency (e.g., billing does not match actual) | 10-20 |
| Assessment Missing | PACU admission assessment content incomplete | 8-15 |

## Use Cases

- Anesthesiology/PACU Quality Control: Monitor handoff transfer information completeness
- Operating Room Transfer Handoff Management: Identify high-risk patients and weak points
- Hospital Quality Control Office Data Analysis: Generate department comparisons and remediation suggestions
- Information Department Interface Monitoring: Discover data synchronization anomalies

## Example Output Screenshots

### detect Command Output
```
Breakpoint Detection Details:
──────────────────────────────────────────────────────────────────────────────
Patient ID   Surgery ID   Score   Breakpoints   Critical   Breakpoint Types
──────────────────────────────────────────────────────────────────────────────
P001         S001         72         2          ●          Trend Cliff, Missing Node
P002         S002         85         1          ○          Data Delay
P003         S003         45         3          ●          Trend Cliff, Time Inversion, Assessment Missing
...
──────────────────────────────────────────────────────────────────────────────

⚠ High-Risk Patients (Require Attention):
  ● P003 (Score: 45, Breakpoints: 3)
  ● P015 (Score: 52, Breakpoints: 2)
  ● P028 (Score: 58, Breakpoints: 2)
```

### HTML Visualization Page
Opening `visualization.html` shows:
- **Top Statistics Cards**: Total patients, average score, high-risk patient count, total breakpoints
- **Score Distribution Histogram**: Bar chart of patient counts in 5 score ranges (0-20/20-40/40-60/60-80/80-100)
- **Breakpoint Type Pie Chart**: Proportion of 6 breakpoint types (with color legend)
- **Department Score Radar Chart**: Multi-department score comparison, click legend to toggle display
- **High-Risk Patient Timeline**: Timeline visualization of Top-10 lowest score patients
- **Remediation Checklist Table**: Lists breakpoint counts, severity levels, and remediation suggestions by type

## Use Cases

- Anesthesiology/PACU Quality Control
- Operating Room Transfer Handoff Management
- Hospital Quality Control Office Data Analysis
- Information Department Interface Monitoring
