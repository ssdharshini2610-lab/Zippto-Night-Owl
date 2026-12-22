
import pandas as pd
import json
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
OUTPUT_DIR = BASE_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("ZIPTO NIGHT OWL - DATA CLEANING")
print("=" * 45)

# 1. Load raw orders
orders = pd.read_csv(RAW_DIR / "orders.csv")

print("\nOriginal order rows:", len(orders))

# 2. Count exact duplicate rows before removing them
duplicate_count = int(orders.duplicated().sum())
print("Exact duplicate rows:", duplicate_count)

orders = orders.drop_duplicates().copy()

# 3. Count raw UTC timestamp rows from original data
utc_count = int(
    pd.read_csv(RAW_ORDERS)["created_at"]
    .astype(str).str.strip().str.endswith("Z").sum()
)
# 4. Standardize timestamps to IST
timestamp_text = orders["created_at"].astype(str).str.strip()

utc_mask = timestamp_text.str.endswith("Z")

# Convert both timestamp types into one consistent IST datetime column
utc_times = pd.to_datetime(
    timestamp_text.where(utc_mask),
    utc=True,
    errors="coerce"
).dt.tz_convert("Asia/Kolkata")

ist_times = pd.to_datetime(
    timestamp_text.where(~utc_mask),
    errors="coerce"
).dt.tz_localize(
    "Asia/Kolkata",
    ambiguous="NaT",
    nonexistent="NaT"
)
orders["created_at_ist"] = utc_times.fillna(ist_times)

# Remove duplicate order IDs after timestamp normalization
orders = orders.drop_duplicates(subset="order_id", keep="first").copy()

# 5. Remove test orders
orders["is_test"] = (
    orders["is_test"].astype(str).str.lower().isin(["true", "1", "yes"])
)

test_count = int(orders["is_test"].sum())
orders = orders[~orders["is_test"]].copy()

print("Test orders removed:", test_count)

# 6. Standardize city names
orders["city"] = (
    orders["city"]
    .astype(str)
    .str.strip()
    .str.lower()
    .str.replace(r"\s+", " ", regex=True)
    .str.title()
)


city_fixes = {
    "Bombay": "Mumbai",
    "Mumbay": "Mumbai",
    "Bangalore": "Bengaluru",
    "Banglore": "Bengaluru",
    "Blr": "Bengaluru",
    "Gurgaon": "Gurugram",
    "Hyd": "Hyderabad"
}

orders["city"] = orders["city"].replace(city_fixes)

# 7. Separate delivered orders and refunds
delivered = orders[
    orders["status"].astype(str).str.upper() == "DELIVERED"
].copy()

refunds = orders[
    orders["status"].astype(str).str.upper() == "REFUNDED"
].copy()

# 8. Identify night and day orders
delivered["hour"] = delivered["created_at_ist"].dt.hour

delivered["period"] = delivered["hour"].apply(
    lambda hour: "Night" if 0 <= hour < 4 else "Day"
)

delivered["since_launch"] = (
    delivered["created_at_ist"]
    >= pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
)

refunds["hour"] = refunds["created_at_ist"].dt.hour

refunds["period"] = refunds["hour"].apply(
    lambda hour: "Night" if 0 <= hour < 4 else "Day"
)

refunds["since_launch"] = (
    refunds["created_at_ist"]
    >= pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
)

# 9. Save cleaned datasets
delivered.to_csv(OUTPUT_DIR / "delivered_orders.csv", index=False)
refunds.to_csv(OUTPUT_DIR / "refunds.csv", index=False)

# 10. Save cleaning summary
summary = {
    "raw_order_rows": int(len(pd.read_csv(RAW_DIR / "orders.csv"))),
    "duplicate_rows_removed": duplicate_count,
    "utc_timestamp_rows": utc_count,
    "test_orders_removed": test_count,
    "delivered_orders": int(len(delivered)),
    "refund_rows": int(len(refunds)),
    "invalid_timestamps_after_cleaning": int(
        orders["created_at_ist"].isna().sum()
    )
}

with open(OUTPUT_DIR / "cleaning_summary.json", "w") as file:
    json.dump(summary, file, indent=4)

print("\nCLEANING COMPLETED")
print("=" * 45)

for key, value in summary.items():
    print(f"{key}: {value}")

print("\nFiles saved in data/processed/")
