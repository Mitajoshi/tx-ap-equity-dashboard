from pathlib import Path

RAW_EXCEL_PATH = Path("data/raw/ap-campus-data-2024-25.xlsx")
PROCESSED_PARQUET_PATH = Path("data/processed/central_tx_ap_2024_25.parquet")

# Note: Cedar Park HS is a campus inside Leander ISD (246913).
# Set TARGET_DISTRICTS = None to scale to all districts in Texas.
TARGET_DISTRICTS = ["Leander ISD", "Round Rock ISD"]

CATEGORY_MAP = {
    "Race / Ethnicity": [
        "African American", "American Indian", "Asian", "Hispanic",
        "Pacific Islander", "White", "Multiracial"
    ],
    "Economic Status": [
        "Economically Disadvantaged", "Not Economically Disadvantaged"
    ],
    "Gender": ["Female", "Male"],
    "Academic & Support Programs": [
        "Gifted", "Not Gifted", "CTE Concentrator", "Not CTE Concentrator",
        "Section 504", "Not Section 504", "Special Ed", "Not Special Ed",
        "Dyslexia", "Not Dyslexia", "Bil/ESL", "Not Bil/ESL", "EB", "Not EB"
    ],
    "Student Circumstances": [
        "At-Risk", "Not At-Risk", "Title I", "Not Title I",
        "Military-Connected", "Not Military-Connected",
        "Immigrant", "Not Immigrant", "Homeless", "Not Homeless",
        "Foster Care", "Not Foster Care", "Migratory", "Not Migratory"
    ],
}

GROUP_TO_CATEGORY = {
    grp: cat for cat, groups in CATEGORY_MAP.items() for grp in groups
}