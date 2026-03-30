# Prescription Anomaly Radar - Department Prescription Abuse Detector

## Project Overview

This project detects abnormal prescription patterns in HIS (Hospital Information System) order data, identifying suspicious behaviors such as doctors prescribing for non-department patients (prescribing for others, abnormal drug flow), and generates department/doctor-level suspicious behavior reports for review by the Medical Affairs Department and Medical Insurance Office.

## Background & Pain Points

In actual hospital operations, the following risks exist:
- Doctors prescribing for patients outside their department (prescribing on behalf of others)
- Abnormal concentration of prescriptions by specific doctors
- Abnormal timing between prescription and dispensing

These abnormal behaviors not only violate hospital management regulations but may also involve medical insurance fraud, requiring effective tools for monitoring and early warning.

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Department Prescription Abuse Detector                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                │
│  │   CLI Tool  │    │   FastAPI   │    │  Streamlit  │                │
│  │   (click)   │    │   Service   │    │  Web UI     │                │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘                │
│         │                  │                  │                        │
│         └──────────────────┼──────────────────┘                        │
│                            │                                           │
│                            ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                      Analysis Engine                              │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │   Patient    │  │  Cross-Dept  │  │ Association  │         │    │
│  │  │Affiliation   │  │ Anomaly      │  │    Mining     │         │    │
│  │  │  Analysis    │  │  Detection   │  │              │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │   Drug       │  │   Risk       │  │   Report     │         │    │
│  │  │   Timing     │  │   Scorer     │  │  Generator   │         │    │
│  │  │  Analyzer    │  │              │  │              │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                            │                                           │
│                            ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                      Data Layer                                  │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │   CSV File   │  │    Data      │  │   Config     │         │    │
│  │  │   Loader    │  │  Validation  │  │   Manager    │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Data Flow

```
HIS Orders CSV  ──► Data Loading ──► Validation ──► Patient Affiliation
                                          │
                                          ▼
                                    Cross-Dept Detection ◄──► Association Mining
                                          │
                                          ▼
                                    Drug Timing Analysis
                                          │
                                          ▼
                                    Comprehensive Risk Score
                                          │
                                          ▼
                              ┌───────────┼───────────┐
                              ▼           ▼           ▼
                           CLI Report   API Response  Streamlit
```

## Core Features

- **Cross-Department Prescription Detection**: Identifies doctors prescribing for patients not affiliated with their department
- **Association Rule Mining**: Uses Apriori algorithm to discover abnormal prescription patterns
- **Dispensing Time Anomaly Detection**: Detects anomalies such as "long delay between prescription and dispensing" or "dispensing time earlier than prescription time"
- **Comprehensive Risk Scoring**: Calculates suspiciousness score (0-100) for each doctor
- **Multiple Output Formats**: CLI, API, Streamlit Web UI, HTML reports

## Tech Stack

- **Python 3.11+**
- **pandas**: Data processing
- **mlxtend**: Association rule mining (Apriori algorithm)
- **FastAPI**: API service
- **Streamlit**: Web visualization interface
- **plotly / pyecharts**: Chart visualization
- **click**: Command-line tool

## Quick Start

### Environment Requirements

- Python 3.11 or higher
- Windows / Linux / macOS

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Generate Simulated Data

```bash
# Run in project directory
cd prescription-anomaly-radar

# Generate specified number of simulated order records
python -m src simulate --generate 1000

# Specify output path
python -m src simulate --generate 500 --output data/my_orders.csv
```

## CLI Usage

### Command List

| Command | Description |
|---------|-------------|
| `analyze` | Run full analysis pipeline |
| `risk-list` | View risk score rankings |
| `doctor-report` | Generate detailed doctor report |
| `timing-check` | Check dispensing time anomalies |
| `simulate` | Generate simulated data |

### analyze - Run Full Analysis

```bash
# Basic usage: analyze CSV file and output report
python -m src analyze data/his_orders.csv

# Specify output directory and format
python -m src analyze data/his_orders.csv --output reports/ --format html

# Generate JSON format report
python -m src analyze data/his_orders.csv --output reports/ --format json

# Verbose output mode
python -m src analyze data/his_orders.csv --verbose
```

### risk-list - Risk Score Rankings

```bash
# View TOP 10 high-risk doctors
python -m src risk-list data/his_orders.csv --top 10

# Specify output format
python -m src risk-list data/his_orders.csv --top 5 --format json

# Table format (default)
python -m src risk-list data/his_orders.csv --top 20 --format table
```

### doctor-report - Doctor Detailed Report

```bash
# Generate detailed risk report for specified doctor
python -m src doctor-report data/his_orders.csv DR0101

# JSON format output
python -m src doctor-report data/his_orders.csv DR0101 --format json

# Verbose output
python -m src doctor-report data/his_orders.csv DR0101 --verbose
```

### timing-check - Dispensing Time Anomaly Check

```bash
# Check all dispensing time anomalies
python -m src timing-check data/his_orders.csv

# Specify output format
python -m src timing-check data/his_orders.csv --format table

# JSON format
python -m src timing-check data/his_orders.csv --format json
```

### simulate - Generate Simulated Data

```bash
# Generate 1000 records (default)
python -m src simulate --generate 1000

# Specify output file
python -m src simulate --generate 500 --output data/test_orders.csv

# View generated data statistics
python -m src simulate --generate 100 --verbose
```

## API Usage

### Start API Service

```bash
# Default port 8000
python -m src

# Specify port and host
python -m src --port 8080 --host 0.0.0.0
```

API documentation: `http://localhost:8000/docs`

### Upload Order Data

```bash
curl -X POST "http://localhost:8000/upload" \
  -F "file=@data/his_orders.csv"
```

### Run Full Analysis

```bash
curl -X POST "http://localhost:8000/analyze"
```

### Get Risk Score Ranking

```bash
# Get TOP 10
curl -X GET "http://localhost:8000/risk-ranking?top_n=10"

# Get full ranking
curl -X GET "http://localhost:8000/risk-ranking"
```

### Get Specified Reports

```bash
# Doctor-level report
curl -X GET "http://localhost:8000/report/doctor"

# Department-level report
curl -X GET "http://localhost:8000/report/department"

# Drug-level report
curl -X GET "http://localhost:8000/report/drug"

# Dispensing time anomaly report
curl -X GET "http://localhost:8000/report/timing"

# Cross-department prescription report
curl -X GET "http://localhost:8000/report/cross_dept"

# Association rules report
curl -X GET "http://localhost:8000/report/association"
```

### Export Reports

```bash
# Export JSON format
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{"format": "json"}' \
  -o report.json

# Export CSV format
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{"format": "csv"}' \
  -o report.csv
```

### Download Report Files

```bash
curl -X GET "http://localhost:8000/download/report.html" -o report.html
```

### Get Data Statistics

```bash
curl -X GET "http://localhost:8000/stats"
```

### Clear Data

```bash
curl -X DELETE "http://localhost:8000/data"
```

### Health Check

```bash
# Simple check
curl -X GET "http://localhost:8000/"

# Detailed status
curl -X GET "http://localhost:8000/health"
```

## Streamlit Web UI

### Start Streamlit

```bash
# Run in project directory
streamlit run src/app.py

# Specify port
streamlit run src/app.py --server.port 8501

# Enable detailed logging
streamlit run src/app.py --logger_level debug
```

Access: `http://localhost:8501`

### Features

1. **File Upload**: Upload HIS order CSV file
2. **Risk Score Ranking**: View TOP N high-risk doctors
3. **Risk Distribution**: View overall risk score distribution
4. **Cross-Department Analysis**: Analyze cross-department prescriptions
5. **Dispensing Time Anomalies**: Detect abnormal dispensing records
6. **Association Rules**: View mined association rules
7. **Department Risk**: View risk summaries by department
8. **Doctor Details**: View detailed risk analysis for individual doctors

### Sidebar Configuration

- **Risk Threshold**: Adjust high-risk score threshold
- **Cross-Dept Threshold**: Adjust cross-department anomaly threshold
- **Scoring Weights**: Adjust weight ratios for each indicator
- **Display Count**: Adjust number of displayed records

## Simulated Data Generation

### Data Scale

```bash
# Small-scale test data (100 records)
python -m src simulate --generate 100

# Medium-scale (1000 records)
python -m src simulate --generate 1000

# Large-scale stress test (10000 records)
python -m src simulate --generate 10000
```

### Simulated Data Fields

| Field | Description | Example |
|-------|-------------|---------|
| Doctor ID | Unique doctor identifier | DR0101 |
| Department Code | Department identifier | DEPT01 |
| Patient ID | Patient identifier | P001 |
| Inpatient/Outpatient ID | Visit type identifier | A001 (inpatient) / O001 (outpatient) |
| Drug Code | Drug identifier | D001 |
| Drug Name | Drug name | Aspirin |
| Dosage | Single dose | 100mg |
| Usage | Administration route | Oral/IV |
| Prescription Time | Doctor prescription time | 2024-01-15 09:30:00 |
| Dispensing Time | Pharmacy dispensing time | 2024-01-15 10:15:00 |

### Injected Anomaly Patterns

1. **Cross-Department Prescription Anomaly**: A doctor prescribes for a large number of patients not in their department
2. **Drug Concentration Anomaly**: A doctor abnormally prescribes large quantities of a specific drug
3. **Timing Anomaly**: Dispensing time earlier than prescription time, or delay exceeding 48 hours

## Sample Datasets

The project provides ready-to-use sample datasets in the `data/` directory for quick start and testing.

### Data Files

| File | Description | Records | Contains Anomalies |
|------|-------------|---------|-------------------|
| `sample_orders.csv` | Normal order samples | 1000 | No |
| `anomalous_sample.csv` | Anomalous order samples | 100 | Yes |
| `his_orders.csv` | Complete simulated data | ~2100 | Yes |
| `patient_affiliation.csv` | Patient affiliation table | - | - |

### sample_orders.csv (Normal Data)

Contains 1000 normal prescription records covering:
- 10 departments, 50 doctors, ~285 patients
- 25 common drugs
- Prescription times from January to March 2024
- Normal dispensing delay (30-120 minutes)

### anomalous_sample.csv (Anomalous Data)

Contains 100 anomalous prescription records, divided into three types:

| Anomaly Type | Description | Records |
|--------------|-------------|---------|
| Cross-Dept | D01 Cardiology doctor prescribing Metformin for D05 Endocrinology patient | 40 |
| Drug Concentration | D02 Neurology doctor prescribing large amounts of Aspirin | 30 |
| Early Dispensing | Dispensing time earlier than prescription time | 10 |
| Long Delay | Dispensing delay exceeding 48 hours | 20 |

### Using Sample Datasets

```bash
# Analyze normal samples
python -m src analyze data/sample_orders.csv --output reports/

# Analyze anomalous samples
python -m src analyze data/anomalous_sample.csv --output reports/

# View risk rankings
python -m src risk-list data/his_orders.csv --top 10
```

### Jupyter Notebook Analysis Example

The project provides a complete Jupyter Notebook analysis example at `examples/analysis_example.ipynb`.

```bash
# Install jupyter (if not already installed)
pip install jupyter

# Start notebook
jupyter notebook examples/analysis_example.ipynb
```

The Notebook includes:
1. Data loading and exploration
2. Basic statistical analysis
3. Patient department affiliation analysis
4. Cross-department prescription anomaly detection
5. Association rule mining
6. Dispensing time anomaly detection
7. Comprehensive risk scoring
8. Risk visualization

## Configuration

### Default Configuration (config.yaml)

```yaml
# Analysis Parameters
analysis:
  # Cross-department prescription anomaly threshold (ratio)
  cross_dept_threshold: 0.3

  # Dispensing delay threshold (hours)
  timing_threshold_hours: 48
  timing_warning_hours: 72
  timing_serious_hours: 120

  # Association rule minimum support
  min_support: 0.01
  min_confidence: 0.5

# Risk Scoring Weights
risk_weights:
  cross_dept: 0.4      # Cross-department weight
  timing: 0.3          # Dispensing time weight
  association: 0.3     # Association rule weight

# Risk Level Thresholds
risk_levels:
  extremely_high: 80   # Extremely high risk
  high: 60             # High risk
  medium: 40           # Medium risk
  low: 20              # Low risk

# API Configuration
api:
  host: "0.0.0.0"
  port: 8000
  max_upload_size: 104857600  # 100MB

# Streamlit Configuration
streamlit:
  port: 8501
  title: "Department Prescription Abuse Detector"

# Logging Configuration
logging:
  level: "INFO"
  file: "logs/app.log"
```

### Override from Environment Variables

```bash
# Set API port
export API_PORT=8080

# Set log level
export LOG_LEVEL=DEBUG

# Set cross-department threshold
export CROSS_DEPT_THRESHOLD=0.4
```

### Configuration in Code

```python
from src.config import Config

# Modify default configuration
config = Config()
config.cross_dept_threshold = 0.35
config.timing_threshold_hours = 72
config.risk_weights = {
    'cross_dept': 0.5,
    'timing': 0.25,
    'association': 0.25
}
```

## Report Interpretation

### Risk Score Calculation

Comprehensive Risk Score = Cross-Dept Index×40% + Dispensing Time Anomaly×30% + Association Rule Anomaly×30%

**Calculation for Each Dimension**:

1. **Cross-Dept Index**: Cross-dept prescriptions / Total prescriptions
   - Range: 0.0 ~ 1.0
   - Above 0.3 considered anomalous

2. **Dispensing Time Anomaly**: Scored by anomaly type
   - Early dispensing: 20 points/record
   - Delay 48-72 hours: 15 points/record
   - Delay 72-120 hours: 25 points/record
   - Delay exceeding 120 hours: 40 points/record
   - Normalized to 0-100

3. **Association Rule Anomaly**: Based on rule confidence
   - Confidence × 100

### Risk Level Classification

| Level | Score Range | Description | Recommendation |
|-------|-------------|-------------|----------------|
| Extremely High | 80-100 | Severe anomaly, immediate investigation required | Refer to Medical Affairs/Medical Insurance Office |
| High | 60-79 | Significant anomaly, close attention | Schedule interview for verification |
| Medium | 40-59 | Suspicious signs present | Strengthen follow-up monitoring |
| Low | 20-39 | Mild anomaly | Routine attention |
| Normal | 0-19 | No significant anomaly | Normal process |

### Report Sections Explained

**Summary Cards**:
- Total orders, doctors, patients, departments
- Detected cross-dept prescription records and ratio
- Risk score distribution

**Risk Ranking Chart**:
- TOP 20 high-risk doctors bar chart
- Color-coded by risk level

**Cross-Department Analysis**:
- Cross-dept prescription ratio by department
- High-risk doctor cross-dept details

**Dispensing Time Anomalies**:
- Delay distribution statistics
- Anomaly record list

**Association Rules**:
- Mined abnormal association rules
- Rule network diagram

### Report Usage Recommendations

1. **Daily Monitoring**: Run weekly to identify newly high-risk doctors
2. **Special Investigation**: Generate detailed reports for specific departments or doctors
3. **Data Verification**: Manual verification of anomalous records
4. **Result Archival**: Retain analysis reports for future reference

## Project Structure

```
prescription-anomaly-radar/
├── data/                        # Data directory
│   ├── his_orders.csv          # HIS order data
│   ├── patient_affiliation.csv  # Patient affiliation table
│   ├── sample_orders.csv        # Normal sample data (1000 records)
│   └── anomalous_sample.csv     # Anomalous sample data (100 records)
├── examples/                    # Example notebooks
│   └── analysis_example.ipynb   # Complete analysis workflow example
├── src/
│   ├── __init__.py
│   ├── __main__.py             # Main entry
│   ├── data_loader.py          # Data loading module
│   ├── patient_affiliation.py  # Patient department affiliation module
│   ├── anomaly_detector.py     # Anomaly detection module
│   ├── association_miner.py    # Association rule mining module
│   ├── drug_timing_analyzer.py # Dispensing time analysis module
│   ├── risk_scorer.py          # Comprehensive risk scoring module
│   ├── report_generator.py     # HTML report generation module
│   ├── api.py                  # FastAPI service
│   ├── cli.py                  # CLI command-line tool
│   ├── app.py                  # Streamlit Web application
│   └── config.py               # Configuration management
├── templates/
│   └── report.html              # HTML report template
├── tests/                       # Unit tests
│   ├── conftest.py
│   ├── test_data_loader.py
│   ├── test_patient_affiliation.py
│   ├── test_anomaly_detector.py
│   ├── test_association_miner.py
│   ├── test_drug_timing_analyzer.py
│   ├── test_risk_scorer.py
│   └── test_report_generator.py
├── .env.example                # Environment variable example
├── .gitignore                   # Git ignore configuration
├── .dockerignore                # Docker ignore configuration
├── Dockerfile                   # Docker build file
├── docker-compose.yml           # Docker Compose configuration
├── entrypoint.sh                # Container startup script
├── requirements.txt
├── README.md
└── buymeacoffee.png           # Donation image
```

## Use Cases

- **Medical Affairs Daily Monitoring**: Regularly scan hospital-wide order data to detect abnormal behaviors
- **Medical Insurance Office Review**: Risk screening before medical insurance settlement
- **Hospital Grade Review Preparation**: Generate quality control indicator data
- **Unannounced Inspection Self-Check**: Discover and rectify issues in advance
- **Research Data Preprocessing**: Extract suspicious cases for further study

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific module tests
pytest tests/test_anomaly_detector.py -v

# Generate test coverage report
pytest tests/ --cov=src --cov-report=html
```

## Docker Deployment

### Environment Requirements

- Docker 20.10+
- Docker Compose 2.0+

### Quick Start

```bash
# After cloning the project, enter project directory
cd prescription-anomaly-radar

# Start all services (FastAPI + Streamlit)
docker-compose up -d

# Start API service only
docker-compose up -d api

# Start Streamlit service only
docker-compose up -d streamlit
```

### Access URLs

- **FastAPI Service**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Streamlit Web UI**: http://localhost:8501

### Docker Commands

```bash
# Build images
docker-compose build

# Start services (background)
docker-compose up -d

# Start services and view logs
docker-compose up

# View running status
docker-compose ps

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Rebuild and start
docker-compose up -d --build

# Remove all data volumes (cleanup data)
docker-compose down -v
```

### Custom Configuration

Customize via environment variables:

```bash
# Customize API port
API_PORT=8080 docker-compose up -d

# Customize Streamlit port
STREAMLIT_PORT=8502 docker-compose up -d

# Set log level
LOG_LEVEL=DEBUG docker-compose up -d
```

### Data Persistence

Data is stored in Docker volumes, mounted to host machine's `./data` directory:

```
./data/           # Order data files
./logs/           # Log files
```

### Debugging Inside Containers

```bash
# Enter API container
docker exec -it prescription-api /bin/bash

# Enter Streamlit container
docker exec -it prescription-streamlit /bin/bash
```

### Health Checks

Services automatically perform health checks after startup:

- API health check: `curl http://localhost:8000/health`
- Docker health status: `docker ps` to view `STATUS` column

## License

MIT License
