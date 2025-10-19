# FAERS-DiAna Analytics Platform

> **Interactive Analysis & Visualization of FDA Adverse Event Reporting System (FAERS) Data**

A unified data pipeline and analytics platform for FAERS Q1 2024 data, built with DuckDB, Python, and Streamlit, transforming over 15 million reports into an interactive dashboard for pharmacovigilance research.

## Quick Start

---
### **1. Clone Repository**

```bash
git clone https://github.com/LeChau01/FAERS-24Q1-Dashboard.git
cd FAERS-DiAna-Analytics-Platform
```

### **2. Download Data Package**

Download the ZIP data package from [Direct Download (Google Drive)](https://drive.google.com/uc?export=download&id=1ixqAgtKGaRsfpgrW5Kf1dPozS_2cKXjA).

After downloading, extract the ZIP file.
You should see two main folders inside:
```
./data/
./data_warehouse/
```

Next, copy or move these folders into the cloned project directory:

```
FAERS-DiAna-Analytics-Platform/
│
├── data/
├── data_warehouse/
│   └── faers_24.duckdb
│
├── faers_analysis.py
├── diana_dashboard.py
├── requirements.txt
└── README.md
```

### **3. Create Environment**

```bash
# Create environment
python3 -m venv venv

# Activate
source venv/bin/activate          # macOS/Linux
venv\Scripts\activate             # Windows
```

### **4. Install Dependencies**

#### **Python Packages:**
```bash
pip install -r requirements.txt
```

### **5. Build warehouse (Optional)**
The primary data warehouse, data_warehouse/faers_24.duckdb, has already been generated. You can skip these steps and proceed directly to analysis or dashboard launch.

If you need to rebuild the warehouse from scratch:

```bash
install.packages(c("DBI", "duckdb", "dplyr", "data.table"))
```

Place DiAna-cleaned RDS files in:
```
Data/2024/24Q1/RDS/*.rds
```

```bash
# In R or RStudio:
source("faers_duckdb.R")
# Output: data_warehouse/faers_24.duckdb
```

### **6. Run Analysis**

```bash
python faers_analysis.py
```

### **7. Launch Dashboard**

```bash
streamlit run diana_dashboard.py
```

**Opens at:** `http://localhost:8501`

---

## Architecture

### **Data Flow:**

```
┌─────────────────┐
│  DiAna RDS      │  Raw quarterly data
│  (Q1)           │  DEMO, DRUG, REAC, etc.
└────────┬────────┘
         │
         ▼ faers_pipeline.R
┌───────────────────┐
│  DuckDB           │  Unified warehouse
│  faers_24Q1.duckdb│  40 tables + 10 views
└────────┬──────────┘
         │
         ├─────► faers_analysis.py ──► HTML charts
         │                             summary_report.txt
         │
         └─────► visualize_faers_dashboard.py
                        │
                        ▼
                 📊 Interactive Dashboard
                 http://localhost:8501
```

## 📖 Citation

**DiAna Project:**
```bibtex
@article{fusaroli2023standardization,
  title={Standardization of drug names in the FDA adverse event reporting system: the DiAna dictionary},
  author={Fusaroli, Michele and Giunchi, Valentina and Battini, Vera and Puligheddu, Stefano and Khouri, Charles and Carnovale, Carla and Raschi, Emanuel and Poluzzi, Elisabetta},
  journal={medRxiv},
  pages={2023--06},
  year={2023},
  publisher={Cold Spring Harbor Laboratory Press}
}
```