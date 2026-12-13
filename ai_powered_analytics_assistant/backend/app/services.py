from pathlib import Path
import pandas as pd
import numpy as np

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

def load_dataframe(path: str) -> pd.DataFrame:
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("Only CSV, XLSX and XLS files are supported")

def overview(df):
    return {"rows": int(df.shape[0]), "columns": int(df.shape[1]),
            "column_names": [str(c) for c in df.columns],
            "memory_mb": round(float(df.memory_usage(deep=True).sum()/1024**2), 3),
            "duplicate_rows": int(df.duplicated().sum())}

def statistics(df):
    numeric = df.select_dtypes(include=np.number)
    if numeric.empty:
        return {}
    return numeric.describe().replace({np.nan: None}).to_dict()

def missing_analysis(df):
    counts = df.isna().sum()
    return [{"column": str(c), "missing": int(counts[c]),
             "percentage": round(float(counts[c]/max(len(df),1)*100), 2)} for c in df.columns]

def outlier_analysis(df):
    result = {}
    for col in df.select_dtypes(include=np.number).columns:
        q1, q3 = df[col].quantile([.25,.75])
        iqr = q3-q1
        result[str(col)] = int(((df[col] < q1-1.5*iqr) | (df[col] > q3+1.5*iqr)).sum())
    return result

def correlation(df):
    numeric = df.select_dtypes(include=np.number)
    if numeric.shape[1] < 2:
        return {}
    return numeric.corr().round(4).replace({np.nan: None}).to_dict()

def column_info(df):
    return [{"column": str(c), "dtype": str(df[c].dtype),
             "unique": int(df[c].nunique(dropna=True)),
             "nulls": int(df[c].isna().sum())} for c in df.columns]

def quality(df):
    total = max(df.shape[0]*df.shape[1], 1)
    completeness = 1 - (df.isna().sum().sum()/total)
    duplicates = df.duplicated().sum()/max(len(df),1)
    return {"score": round(max(0, (completeness*.8 + (1-duplicates)*.2)*100), 2),
            "completeness_pct": round(completeness*100,2),
            "duplicate_pct": round(duplicates*100,2),
            "note": "Heuristic data-quality indicator, not a certified quality standard."}

def clean_dataframe(df, remove_duplicates=False, missing_strategy="none", outlier_strategy="none"):
    if missing_strategy not in {"none","drop_rows","mean","median","mode"}:
        raise ValueError("Invalid missing-value strategy")
    if outlier_strategy not in {"none","remove","cap"}:
        raise ValueError("Invalid outlier strategy")
    out = df.copy()
    before = len(out)
    if remove_duplicates:
        out = out.drop_duplicates()
    if missing_strategy == "drop_rows":
        out = out.dropna()
    elif missing_strategy in {"mean","median"}:
        nums = out.select_dtypes(include=np.number).columns
        fill = out[nums].mean() if missing_strategy == "mean" else out[nums].median()
        out[nums] = out[nums].fillna(fill)
        for col in out.columns.difference(nums):
            if out[col].isna().any():
                mode = out[col].mode()
                if not mode.empty: out[col] = out[col].fillna(mode.iloc[0])
    elif missing_strategy == "mode":
        for col in out.columns:
            mode = out[col].mode()
            if not mode.empty: out[col] = out[col].fillna(mode.iloc[0])
    if outlier_strategy in {"remove","cap"}:
        for col in out.select_dtypes(include=np.number).columns:
            q1, q3 = out[col].quantile([.25,.75]); iqr = q3-q1
            low, high = q1-1.5*iqr, q3+1.5*iqr
            if outlier_strategy == "remove":
                out = out[out[col].between(low, high) | out[col].isna()]
            else:
                out[col] = out[col].clip(low, high)
    return out, {"rows_before": before, "rows_after": len(out), "rows_removed": before-len(out)}
