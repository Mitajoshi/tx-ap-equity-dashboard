# Central Texas AP Participation & Mastery Explorer (2024–25)

Interactive analytics dashboard comparing **Leander ISD** (including Cedar Park HS) and **Round Rock ISD** across 12 public high schools using Texas Education Agency (TEA) 2024–25 AP data.

## Quickstart in Antigravity IDE (Windows PowerShell)

```powershell
# 1. Create project folders
mkdir data\raw, data\processed, src -Force
# Place ap-campus-data-2024-25.xlsx inside data\raw\

# 2. Set up virtual environment & install packages
python -m venv .isdapenv # python -m venv .venv
.isdapenv\Scripts\activate # .venv\Scripts\activate
pip install -r requirements.txt

# 3. Run one-time ETL to build fast Parquet dataset
python -m src.prepare_data

# 4. Launch dashboard locally
streamlit run app.py