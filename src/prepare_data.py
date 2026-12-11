import numpy as np
import pandas as pd
from src.config import (
    GROUP_TO_CATEGORY,
    PROCESSED_PARQUET_PATH,
    RAW_EXCEL_PATH,
    TARGET_DISTRICTS,
)


def parse_masked_count(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Parse TEA FERPA strings ('<25', '<1,050') into exact, upper-bound, and mask flags."""
    cleaned = series.astype(str).str.strip().str.replace(",", "", regex=False)
    is_masked = cleaned.str.startswith("<")
    upper = pd.to_numeric(cleaned.str.lstrip("<"), errors="coerce")
    exact = upper.where(~is_masked, np.nan)
    return exact, upper, is_masked


def parse_rate(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Parse TEA percentage columns, converting '<0.1' to 0.05 for plotting while flagging censorship."""
    cleaned = series.astype(str).str.strip().replace({"nan": np.nan, "None": np.nan})
    is_lt_01 = cleaned.eq("<0.1")
    numeric = pd.to_numeric(cleaned.where(~is_lt_01, "0.05"), errors="coerce")
    return numeric, is_lt_01


def build_clean_dataset() -> pd.DataFrame:
    if not RAW_EXCEL_PATH.exists():
        raise FileNotFoundError(f"Missing raw file: {RAW_EXCEL_PATH}")

    df = pd.read_excel(
        RAW_EXCEL_PATH,
        sheet_name="ap-campus-data-2024-25",
        dtype={"Campus": str, "District": str, "County": str, "Region": str, "Group": str},
    )

    df["DistName"] = df["DistName"].str.strip()
    df["CampName"] = df["CampName"].str.strip()
    df["Group"] = df["Group"].str.strip()
    df["Campus"] = df["Campus"].str.strip().str.zfill(9)
    df["District"] = df["District"].str.strip().str.zfill(6)
    df["County"] = df["County"].str.strip().str.zfill(3)
    df["Region"] = df["Region"].str.strip().str.zfill(2)

    if TARGET_DISTRICTS:
        df = df[df["DistName"].isin(TARGET_DISTRICTS)].copy()

    for col in ["Students_Mskd", "Exnees_Mskd", "Exnees_Crit_Mskd", "Exams_Mskd", "Exams_Crit_Mskd"]:
        base = col.replace("_Mskd", "")
        df[f"{base}_exact"], df[f"{base}_upper"], df[f"{base}_is_masked"] = parse_masked_count(df[col])

    for col in ["Part_Rate", "Exnees_Above_Crit_Rate", "Exams_Above_Crit_Rate"]:
        df[f"{col}_num"], df[f"{col}_lt_01"] = parse_rate(df[col])

    # Categorize student groups (pandas 2.2+ compatible)
    fallback_category = pd.Series(
        np.where(df["Group"].eq("All Students"), "Overall", "Missing / Unmatched Bucket"),
        index=df.index,
    )
    df["Category"] = df["Group"].map(GROUP_TO_CATEGORY).fillna(fallback_category)

    # Derived workload metrics (both exact and upper-bound estimated)
    df["Exams_Per_Examinee"] = np.where(
        df["Exnees_exact"] > 0, df["Exams_exact"] / df["Exnees_exact"], np.nan
    )
    df["Exams_Per_Examinee_Est"] = np.where(
        df["Exnees_upper"] > 0, df["Exams_upper"] / df["Exnees_upper"], np.nan
    )

    # Audit flag for unmatched College Board vs. PEIMS records
    df["is_unmatched_peims"] = (
        df["Group"].str.startswith("Missing ")
        & (df["Students_exact"] == 0)
        & (df["Exnees_exact"] > 0)
    )

    PROCESSED_PARQUET_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PROCESSED_PARQUET_PATH, index=False)
    print(f"Saved {len(df):,} rows -> {PROCESSED_PARQUET_PATH}")
    return df


if __name__ == "__main__":
    build_clean_dataset()









# RUN 1
# import numpy as np
# import pandas as pd
# from src.config import (
#     GROUP_TO_CATEGORY,
#     PROCESSED_PARQUET_PATH,
#     RAW_EXCEL_PATH,
#     TARGET_DISTRICTS,
# )


# def parse_masked_count(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
#     """Parse TEA FERPA strings ('<25', '<1,050') into exact, upper-bound, and mask flags."""
#     cleaned = series.astype(str).str.strip().str.replace(",", "", regex=False)
#     is_masked = cleaned.str.startswith("<")
#     upper = pd.to_numeric(cleaned.str.lstrip("<"), errors="coerce")
#     exact = upper.where(~is_masked, np.nan)
#     return exact, upper, is_masked


# def parse_rate(series: pd.Series) -> tuple[pd.Series, pd.Series]:
#     """Parse TEA percentage columns, converting '<0.1' to 0.05 and flagging low censorship."""
#     cleaned = series.astype(str).str.strip().replace({"nan": np.nan, "None": np.nan})
#     is_lt_01 = cleaned.eq("<0.1")
#     numeric = pd.to_numeric(cleaned.where(~is_lt_01, "0.05"), errors="coerce")
#     return numeric, is_lt_01


# def build_clean_dataset() -> pd.DataFrame:
#     if not RAW_EXCEL_PATH.exists():
#         raise FileNotFoundError(f"Missing raw file: {RAW_EXCEL_PATH}")

#     df = pd.read_excel(
#         RAW_EXCEL_PATH,
#         sheet_name="ap-campus-data-2024-25",
#         dtype={"Campus": str, "District": str, "County": str, "Region": str, "Group": str},
#     )

#     df["DistName"] = df["DistName"].str.strip()
#     df["CampName"] = df["CampName"].str.strip()
#     df["Group"] = df["Group"].str.strip()
#     df["Campus"] = df["Campus"].str.strip().str.zfill(9)
#     df["District"] = df["District"].str.strip().str.zfill(6)
#     df["County"] = df["County"].str.strip().str.zfill(3)
#     df["Region"] = df["Region"].str.strip().str.zfill(2)

#     if TARGET_DISTRICTS:
#         df = df[df["DistName"].isin(TARGET_DISTRICTS)].copy()

#     for col in ["Students_Mskd", "Exnees_Mskd", "Exnees_Crit_Mskd", "Exams_Mskd", "Exams_Crit_Mskd"]:
#         base = col.replace("_Mskd", "")
#         df[f"{base}_exact"], df[f"{base}_upper"], df[f"{base}_is_masked"] = parse_masked_count(df[col])

#     for col in ["Part_Rate", "Exnees_Above_Crit_Rate", "Exams_Above_Crit_Rate"]:
#         df[f"{col}_num"], df[f"{col}_lt_01"] = parse_rate(df[col])

#     # # Categorize student groups
#     # df["Category"] = df["Group"].map(GROUP_TO_CATEGORY).fillna(
#     #     np.where(df["Group"].eq("All Students"), "Overall", "Missing / Unmatched Bucket")
#     # )

#     # Categorize student groups (pandas 2.2+ compatible)
#     fallback_category = pd.Series(
#         np.where(df["Group"].eq("All Students"), "Overall", "Missing / Unmatched Bucket"),
#         index=df.index,
#     )
#     df["Category"] = df["Group"].map(GROUP_TO_CATEGORY).fillna(fallback_category)

#     # Derived workload & share metrics
#     df["Exams_Per_Examinee"] = np.where(
#         df["Exnees_exact"] > 0, df["Exams_exact"] / df["Exnees_exact"], np.nan
#     )
#     df["Exams_Per_Examinee_Est"] = np.where(
#         df["Exnees_upper"] > 0, df["Exams_upper"] / df["Exnees_upper"], np.nan
#     )

#     campus_totals = (
#         df[df["Group"].eq("All Students")][["Campus", "Exnees_upper", "Students_upper"]]
#         .rename(columns={
#             "Exnees_upper": "Campus_Total_Exnees_Est",
#             "Students_upper": "Campus_Total_Students_Est",
#         })
#     )
#     df = df.merge(campus_totals, on="Campus", how="left")
#     df["Share_Of_Campus_Examinees_Pct"] = (
#         df["Exnees_upper"] / df["Campus_Total_Exnees_Est"] * 100
#     ).clip(upper=100.0)

#     # Audit flag for unmatched College Board vs. PEIMS records
#     df["is_unmatched_peims"] = (
#         df["Group"].str.startswith("Missing ")
#         & (df["Students_exact"] == 0)
#         & (df["Exnees_exact"] > 0)
#     )

#     PROCESSED_PARQUET_PATH.parent.mkdir(parents=True, exist_ok=True)
#     df.to_parquet(PROCESSED_PARQUET_PATH, index=False)
#     print(f"Saved {len(df):,} rows across {df['DistName'].nunique()} districts and {df['Campus'].nunique()} campuses -> {PROCESSED_PARQUET_PATH}")
#     return df


# if __name__ == "__main__":
#     build_clean_dataset()