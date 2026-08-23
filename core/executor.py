from __future__ import annotations

import ast
import numpy as np
import pandas as pd


class UnsafeCodeError(Exception):
    pass


BANNED_NAMES = {
    "eval", "exec", "compile", "open", "input", "__import__", "globals", "locals",
    "vars", "getattr", "setattr", "delattr", "exit", "quit", "os", "sys",
    "subprocess", "shutil", "socket", "requests", "pickle", "importlib",
}

BANNED_METHODS = {
    "to_csv", "to_excel", "to_pickle", "to_sql", "to_json", "to_parquet",
    "read_csv", "read_excel", "read_sql", "read_pickle", "eval", "system",
}

SAFE_BUILTINS = {
    "abs": abs, "min": min, "max": max, "sum": sum, "len": len, "round": round,
    "sorted": sorted, "range": range, "list": list, "dict": dict, "set": set,
    "tuple": tuple, "str": str, "int": int, "float": float, "bool": bool,
    "enumerate": enumerate, "zip": zip, "map": map, "filter": filter,
    "any": any, "all": all, "isinstance": isinstance,
    "True": True, "False": False, "None": None,
}


def validate_code(code: str) -> None:
    """Static AST gate. Raises UnsafeCodeError before anything executes."""
    if not code.strip():
        raise UnsafeCodeError("Model returned empty code.")
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise UnsafeCodeError(f"Generated code is not valid Python: {e}")

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise UnsafeCodeError("Import statements are not permitted.")
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                             ast.Lambda, ast.Global, ast.Nonlocal)):
            raise UnsafeCodeError("Function and class definitions are not permitted.")
        if isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            raise UnsafeCodeError(f"Blocked identifier: {node.id}")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise UnsafeCodeError(f"Blocked private attribute: {node.attr}")
            if node.attr in BANNED_METHODS:
                raise UnsafeCodeError(f"Blocked method: {node.attr}")


def run_transform(df: pd.DataFrame, code: str) -> pd.DataFrame:
    """Execute validated code against a deep copy. The original is never touched."""
    validate_code(code)
    env = {"df": df.copy(deep=True), "pd": pd, "np": np, "__builtins__": SAFE_BUILTINS}
    try:
        exec(compile(ast.parse(code), "<macro>", "exec"), env)
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e}")

    out = env.get("df")
    if not isinstance(out, pd.DataFrame):
        raise RuntimeError("Code did not leave a DataFrame bound to `df`.")
    if out.empty:
        raise RuntimeError("That operation would leave the sheet empty. Not applied.")
    return out


def diff_report(before: pd.DataFrame, after: pd.DataFrame) -> dict:
    added = [c for c in after.columns if c not in before.columns]
    removed = [c for c in before.columns if c not in after.columns]

    changed = None
    common = [c for c in after.columns if c in before.columns]
    if len(before) == len(after) and common:
        b = before[common].reset_index(drop=True)
        a = after[common].reset_index(drop=True)
        changed = int((b.astype(str) != a.astype(str)).sum().sum())

    return {
        "rows_before": len(before), "rows_after": len(after),
        "row_delta": len(after) - len(before),
        "cols_before": before.shape[1], "cols_after": after.shape[1],
        "col_delta": after.shape[1] - before.shape[1],
        "added_cols": added, "removed_cols": removed,
        "nulls_before": int(before.isna().sum().sum()),
        "nulls_after": int(after.isna().sum().sum()),
        "cells_changed": changed,
    }