from __future__ import annotations
import json
import pandas as pd
from core.config import SAMPLE_VALUES_IN_PROMPT


def profile_dataframe(df: pd.DataFrame) -> dict:
    """Compact, token-cheap description of the frame for the model."""
    cols = []
    for c in df.columns:
        s = df[c]
        entry = {
            "name": str(c),
            "dtype": str(s.dtype),
            "nulls": int(s.isna().sum()),
            "unique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s) and s.notna().any():
            entry["min"] = float(s.min())
            entry["max"] = float(s.max())
        elif pd.api.types.is_datetime64_any_dtype(s) and s.notna().any():
            entry["min"] = str(s.min())
            entry["max"] = str(s.max())
        else:
            vals = s.dropna().astype(str).unique()[:SAMPLE_VALUES_IN_PROMPT]
            entry["samples"] = [v[:40] for v in vals]
        cols.append(entry)

    return {"row_count": int(len(df)), "column_count": int(df.shape[1]), "columns": cols}


def schema_block(df: pd.DataFrame) -> str:
    return json.dumps(profile_dataframe(df), indent=1, default=str)


def health_metrics(df: pd.DataFrame) -> dict:
    total = df.size or 1
    nulls = int(df.isna().sum().sum())
    return {
        "rows": int(len(df)),
        "cols": int(df.shape[1]),
        "nulls": nulls,
        "null_pct": round(nulls / total * 100, 2),
        "duplicates": int(df.duplicated().sum()),
        "memory_kb": round(float(df.memory_usage(deep=True).sum()) / 1024, 1),
    }


def null_profile(df: pd.DataFrame) -> pd.DataFrame:
    s = df.isna().sum()
    return pd.DataFrame({"column": s.index.astype(str),
                         "missing": s.values}).set_index("column")