import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
n = 400
df = pd.DataFrame({
    "invoice_id": [f"INV-2026{i:04d}" for i in range(n)],
    "date": pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 240, n), "D"),
    "region": rng.choice(["North", "South", "East", "West"], n),
    "sales_rep": rng.choice(["A. Mehta", "R. Iyer", "S. Khan", "P. Rao", None], n,
                            p=[.24, .24, .24, .24, .04]),
    "units": rng.integers(1, 60, n),
    "unit_price": np.round(rng.uniform(120, 4800, n), 2),
    "discount_pct": rng.choice([0, 5, 10, 15, 20], n),
    "status": rng.choice(["Paid", "Pending", "Overdue", "paid ", "PAID"], n),
})
df["revenue"] = np.round(df["units"] * df["unit_price"] * (1 - df["discount_pct"] / 100), 2)
df.loc[rng.choice(n, 30, replace=False), "revenue"] = np.nan
df = pd.concat([df, df.sample(12, random_state=1)], ignore_index=True)

df.to_csv("assets/sample_sales.csv", index=False)
print(df.shape, "-> assets/sample_sales.csv")