
import pandas as pd
import json
from pathlib import Path

# ==========================================
# 1. PROJECT PATHS AND DATA LOADING
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed"
RAW_DIR = BASE_DIR / "data" / "raw"

orders = pd.read_csv(DATA_DIR / "delivered_orders.csv")
refunds = pd.read_csv(DATA_DIR / "refunds.csv")

rider_costs = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
stores = pd.read_csv(RAW_DIR / "stores.csv")

with open(RAW_DIR / "cost_sheet.json", "r") as file:
    costs = json.load(file)

print("=" * 55)
print("ZIPTO NIGHT OWL - DATA ANALYSIS")
print("=" * 55)

# ==========================================
# 2. PREPARE SINCE-LAUNCH DATA
# ==========================================

launch_orders = orders[
    orders["since_launch"] == True
].copy()

night_orders = launch_orders[
    launch_orders["period"] == "Night"
].copy()

# Match refunds to original delivered orders
refunds["original_order_id"] = (
    refunds["order_id"].astype(str)
    .str.replace(r"-R$", "", regex=True)
)


refund_details = refunds[
    ["order_id", "gmv", "discount", "delivery_fee",
     "original_order_id"]
].copy()

refund_details = refund_details.rename(
    columns={
        "gmv": "gmv_refund",
        "discount": "discount_refund",
        "delivery_fee": "delivery_fee_refund"
    }
)

refund_details = refund_details.merge(
    launch_orders[["order_id", "city", "period"]],
    left_on="original_order_id",
    right_on="order_id",
    how="inner"
)

# ==========================================
# Q1. TOTAL DELIVERED ORDERS
# ==========================================

print("\nQ1. Total delivered orders:", len(orders))

# ==========================================
# Q2. NET GMV BY CITY
# ==========================================

city_gmv = (
    launch_orders.groupby("city")["gmv"]
    .sum()
    .rename("gross_gmv")
)

city_refunds = (
    refund_details.groupby("city")["gmv_refund"]
    .sum()
    .abs()
    .rename("refund_gmv")
)

city_summary = pd.concat(
    [city_gmv, city_refunds], axis=1
).fillna(0)

city_summary["net_gmv"] = (
    city_summary["gross_gmv"]
    - city_summary["refund_gmv"]
)

city_summary = city_summary.sort_values(
    "net_gmv", ascending=False
)

print("\nQ2. Net GMV by city since launch:")
print(city_summary.round(2).to_string())

# ==========================================
# Q3. NIGHT ORDER SHARE
# ==========================================

night_share = (
    len(night_orders) / len(launch_orders) * 100
)

print("\nQ3. Since-launch delivered orders:", len(launch_orders))
print("Night orders:", len(night_orders))
print(f"Night order share: {night_share:.2f}%")

# ==========================================
# Q4. AVERAGE ORDER VALUE
# ==========================================

aov = launch_orders.groupby("period")["gmv"].mean()

print("\nQ4. Average GMV AOV:")
print(aov.round(2).to_string())

# ==========================================
# Q5. ON-TIME DELIVERY
# ==========================================

launch_orders["is_on_time"] = (
    launch_orders["delivered_minutes"]
    <= launch_orders["promised_minutes"]
)

on_time = (
    launch_orders.groupby("period")["is_on_time"].mean() * 100
)

print("\nQ5. On-time delivery percentage:")
print(on_time.round(2).to_string())

# ==========================================
# Q6. CONTRIBUTION MARGIN PER ORDER
# ==========================================

margin_data = launch_orders.merge(
    rider_costs,
    on="hour",
    how="left"
)

margin_data["net_revenue"] = (
    (margin_data["gmv"] - margin_data["discount"])
    * costs["gross_margin_on_goods"]
    + margin_data["delivery_fee"]
)

margin_data["contribution"] = (
    margin_data["net_revenue"]
    - margin_data["rider_cost_per_order"]
    - costs["packaging_cost_per_order"]
)

# Refund contribution adjustment
refund_details["refund_contribution"] = (
    (
        refund_details["gmv_refund"]
        - refund_details["discount_refund"]
    )
    * costs["gross_margin_on_goods"]
    + refund_details["delivery_fee_refund"]
)

refund_adjustment = (
    refund_details.groupby("period")["refund_contribution"].sum()
)

margin_summary = (
    margin_data.groupby("period")["contribution"]
    .sum()
    .to_frame("total_contribution")
)

margin_summary["total_contribution"] += (
    refund_adjustment.reindex(margin_summary.index).fillna(0)
)

# Night store costs
night_enabled_stores = stores[
    stores["night_enabled"] == True
]

night_enabled_count = len(night_enabled_stores)

launch_dates = pd.to_datetime(
    launch_orders["created_at_ist"]
).dt.date

number_of_nights = (
    (max(launch_dates) - min(launch_dates)).days + 1
)

total_night_store_cost = (
    night_enabled_count
    * number_of_nights
    * costs["night_store_cost_per_store_per_night_inr"]
)

margin_summary.loc["Night", "total_contribution"] -= (
    total_night_store_cost
)

margin_summary["orders"] = (
    margin_data.groupby("period")["order_id"].count()
)

margin_summary["contribution_per_order"] = (
    margin_summary["total_contribution"]
    / margin_summary["orders"]
)

print("\nQ6. Contribution Margin After Refunds:")
print("Night-enabled stores:", night_enabled_count)
print("Number of nights:", number_of_nights)
print("Total night store cost: ₹", round(total_night_store_cost, 2))
print(margin_summary.round(2).to_string())

# ==========================================
# Q7. LOWEST NIGHT CONTRIBUTION BY CITY
# ==========================================

night_margin = margin_data[
    margin_data["period"] == "Night"
].copy()

city_night_margin = night_margin.groupby("city").agg(
    night_orders=("order_id", "count"),
    total_contribution=("contribution", "sum")
)

# Night refunds only, grouped by original city
night_refunds = refund_details[
    refund_details["period"] == "Night"
].copy()

refund_by_city = (
    night_refunds.groupby("city")["refund_contribution"].sum()
)

city_night_margin["total_contribution"] += (
    refund_by_city.reindex(city_night_margin.index).fillna(0)
)

# Allocate store costs to each city
store_cost_per_city = (
    night_enabled_stores.groupby("city")["store_id"].count()
    * number_of_nights
    * costs["night_store_cost_per_store_per_night_inr"]
)

city_night_margin["total_contribution"] -= (
    store_cost_per_city.reindex(city_night_margin.index).fillna(0)
)

city_night_margin["contribution_per_night_order"] = (
    city_night_margin["total_contribution"]
    / city_night_margin["night_orders"]
)

city_night_margin = city_night_margin.sort_values(
    "contribution_per_night_order"
)

print("\nQ7. Night Contribution Margin by City:")
print(city_night_margin.round(2).to_string())

print(
    "\nMost negative city:",
    city_night_margin["contribution_per_night_order"].idxmin()
)

print("\n" + "=" * 55)
print("ANALYSIS COMPLETED: Q1 TO Q7")
print("=" * 55)

# Q8: Night repeat customer rate

night_customer_orders = (
    night_orders.groupby("customer_id")["order_id"]
    .count()
)

customers_with_night_orders = len(night_customer_orders)

repeat_night_customers = (
    night_customer_orders >= 2
).sum()

night_repeat_rate = (
    repeat_night_customers
    / customers_with_night_orders * 100
)

print("\nQ8. Night Repeat Customer Rate:")
print("Customers with night orders:", customers_with_night_orders)
print("Repeat night customers:", repeat_night_customers)
print(f"Night repeat rate: {night_repeat_rate:.2f}%")
# Q9: Refund Rate - Night vs Day

period_gmv = launch_orders.groupby("period")["gmv"].sum()

period_refunds = (
    refund_details.groupby("period")["gmv_refund"]
    .sum()
    .abs()
)

refund_summary = pd.DataFrame({
    "gross_gmv": period_gmv,
    "refund_gmv": period_refunds
}).fillna(0)

refund_summary["refund_rate_percent"] = (
    refund_summary["refund_gmv"]
    / refund_summary["gross_gmv"] * 100
)

print("\nQ9. Refund Rate - Night vs Day:")
print(refund_summary.round(2))
# Q12: Experiment Analysis

assignments = pd.read_csv(
    RAW_DIR / "experiment_assignment.csv"
)

night_customer_counts = (
    night_orders.groupby("customer_id")["order_id"]
    .count()
    .rename("night_orders")
)

experiment_data = assignments.merge(
    night_customer_counts,
    on="customer_id",
    how="left"
)

experiment_data["night_orders"] = (
    experiment_data["night_orders"].fillna(0)
)

experiment_summary = experiment_data.groupby(
    "experiment_group"
).agg(
    assigned_users=("customer_id", "nunique"),
    total_night_orders=("night_orders", "sum")
)

experiment_summary["night_orders_per_user"] = (
    experiment_summary["total_night_orders"]
    / experiment_summary["assigned_users"]
)

print("\nQ12. Experiment Analysis:")
print(experiment_summary.round(4))

free_rate = experiment_summary.loc[
    "free_delivery", "night_orders_per_user"
]

control_rate = experiment_summary.loc[
    "control", "night_orders_per_user"
]

lift = (free_rate / control_rate - 1) * 100

print(f"\nFree-delivery lift: {lift:.2f}%")