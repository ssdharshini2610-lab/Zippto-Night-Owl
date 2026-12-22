
from pathlib import Path
import json

import pandas as pd
import streamlit as st
import plotly.express as px

# ==========================================
# 1. PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Zippto Night Owl",
    page_icon="🌙",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

# ==========================================
# 2. LOAD DATA
# ==========================================

@st.cache_data
def load_data():

    orders = pd.read_csv(
        PROCESSED_DIR / "delivered_orders.csv"
    )

    refunds = pd.read_csv(
        PROCESSED_DIR / "refunds.csv"
    )

    rider_costs = pd.read_csv(
        RAW_DIR / "cost_rider_by_hour.csv"
    )

    stores = pd.read_csv(
        RAW_DIR / "stores.csv"
    )

    assignments = pd.read_csv(
        RAW_DIR / "experiment_assignment.csv"
    )

    with open(RAW_DIR / "cost_sheet.json") as file:
        costs = json.load(file)

    raw_orders = pd.read_csv(
        RAW_DIR / "orders.csv"
    )

    return (
        orders, refunds, rider_costs,
        stores, assignments, costs, raw_orders
    )


try:
    (
        orders, refunds, rider_costs,
        stores, assignments, costs, raw_orders
    ) = load_data()

except Exception as error:
    st.error(f"Data loading error: {error}")
    st.stop()


# ==========================================
# 3. SIDEBAR FILTERS
# ==========================================

st.sidebar.title("🌙 Dashboard Filters")

city_options = ["All Cities"] + sorted(
    orders["city"].dropna().unique().tolist()
)

selected_city = st.sidebar.selectbox(
    "Select City",
    city_options
)

selected_period = st.sidebar.selectbox(
    "Select Period",
    ["Both", "Day", "Night"]
)

st.sidebar.divider()

st.sidebar.write("**Project:** Zippto Night Owl")
st.sidebar.write("**Analysis:** Day vs Night")
st.sidebar.write("**Launch date:** 28 September 2026")

if st.sidebar.button("Reset Filters"):
    st.rerun()


# ==========================================
# 4. PREPARE DATA
# ==========================================

orders["since_launch"] = (
    orders["since_launch"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

launch_orders = orders[
    orders["since_launch"]
].copy()

# Apply city filter

if selected_city != "All Cities":

    orders = orders[
        orders["city"] == selected_city
    ].copy()

    launch_orders = launch_orders[
        launch_orders["city"] == selected_city
    ].copy()

# Apply period filter

if selected_period != "Both":

    orders = orders[
        orders["period"].str.lower()
        == selected_period.lower()
    ].copy()

    launch_orders = launch_orders[
        launch_orders["period"].str.lower()
        == selected_period.lower()
    ].copy()

night_orders = launch_orders[
    launch_orders["period"].str.lower() == "night"
].copy()


# Match refunds to filtered original orders

refunds["original_order_id"] = (
    refunds["order_id"].astype(str)
    .str.replace(r"-R$", "", regex=True)
)

refund_details = refunds[
    [
        "gmv", "discount", "delivery_fee",
        "original_order_id"
    ]
].copy()

refund_details = refund_details.rename(
    columns={
        "gmv": "gmv_refund",
        "discount": "discount_refund",
        "delivery_fee": "delivery_fee_refund"
    }
)

refund_details = refund_details.merge(
    launch_orders[
        ["order_id", "city", "period"]
    ],
    left_on="original_order_id",
    right_on="order_id",
    how="inner"
)


# ==========================================
# 5. BUSINESS METRICS
# ==========================================

total_orders = len(orders)
launch_count = len(launch_orders)
night_count = len(night_orders)

night_share = (
    night_count / launch_count * 100
    if launch_count else 0
)

# AOV

aov = launch_orders.groupby(
    "period"
)["gmv"].mean()

# On-time delivery

launch_orders["on_time"] = (
    launch_orders["delivered_minutes"]
    <= launch_orders["promised_minutes"]
)

on_time = (
    launch_orders.groupby("period")["on_time"].mean()
    * 100
)

# Refund analysis

period_gmv = launch_orders.groupby(
    "period"
)["gmv"].sum()

period_refunds = (
    refund_details.groupby("period")["gmv_refund"]
    .sum().abs()
)

refund_summary = pd.DataFrame({
    "Gross GMV": period_gmv,
    "Refund GMV": period_refunds
}).fillna(0)

refund_summary["Refund Rate (%)"] = (
    refund_summary["Refund GMV"]
    / refund_summary["Gross GMV"] * 100
)

# City GMV

city_gmv = launch_orders.groupby(
    "city"
)["gmv"].sum()

city_refunds = (
    refund_details.groupby("city")["gmv_refund"]
    .sum().abs()
)

city_summary = pd.DataFrame({
    "Gross GMV": city_gmv,
    "Refund GMV": city_refunds
}).fillna(0)

city_summary["Net GMV"] = (
    city_summary["Gross GMV"]
    - city_summary["Refund GMV"]
)


# ==========================================
# 6. CONTRIBUTION MARGIN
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

refund_details["refund_contribution"] = (
    (
        refund_details["gmv_refund"]
        - refund_details["discount_refund"]
    )
    * costs["gross_margin_on_goods"]
    + refund_details["delivery_fee_refund"]
)

refund_adjustment = (
    refund_details.groupby("period")[
        "refund_contribution"
    ].sum()
)

margin_summary = (
    margin_data.groupby("period")["contribution"]
    .sum().to_frame("Total Contribution")
)

margin_summary["Total Contribution"] += (
    refund_adjustment.reindex(
        margin_summary.index
    ).fillna(0)
)

stores["night_enabled"] = (
    stores["night_enabled"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

night_enabled_stores = stores[
    stores["night_enabled"]
].copy()

if selected_city != "All Cities":
    night_enabled_stores = night_enabled_stores[
        night_enabled_stores["city"] == selected_city
    ]

all_launch_dates = pd.to_datetime(
    pd.read_csv(
        PROCESSED_DIR / "delivered_orders.csv"
    ).query("since_launch == True")["created_at_ist"]
).dt.date

number_of_nights = (
    (max(all_launch_dates) - min(all_launch_dates)).days + 1
)

night_store_cost = (
    len(night_enabled_stores)
    * number_of_nights
    * costs["night_store_cost_per_store_per_night_inr"]
)

if selected_period in ["Both", "Night"] and "Night" in margin_summary.index:
    margin_summary.loc["Night", "Total Contribution"] -= (
        night_store_cost
    )

margin_summary["Orders"] = (
    margin_data.groupby("period")["order_id"].count()
)

margin_summary["Contribution Per Order"] = (
    margin_summary["Total Contribution"]
    / margin_summary["Orders"]
)


# ==========================================
# 7. NIGHT CUSTOMER ANALYSIS
# ==========================================

# Night-only metrics are based on night orders.
# They remain visible when the period filter is Day.

all_launch_orders = pd.read_csv(
    PROCESSED_DIR / "delivered_orders.csv"
)

all_launch_orders["since_launch"] = (
    all_launch_orders["since_launch"].astype(str).str.lower()
    .isin(["true", "1", "yes"])
)

all_launch_orders = all_launch_orders[
    all_launch_orders["since_launch"]
].copy()

if selected_city != "All Cities":
    all_launch_orders = all_launch_orders[
        all_launch_orders["city"] == selected_city
    ]

all_night_orders = all_launch_orders[
    all_launch_orders["period"].str.lower() == "night"
]

night_customer_counts = (
    all_night_orders.groupby("customer_id")["order_id"].count()
)

customers_with_night = len(night_customer_counts)

repeat_customers = (
    night_customer_counts >= 2
).sum()

repeat_rate = (
    repeat_customers / customers_with_night * 100
    if customers_with_night else 0
)


# ==========================================
# 8. EXPERIMENT ANALYSIS
# ==========================================

assignments = assignments.copy()

night_counts = (
    all_night_orders.groupby("customer_id")["order_id"]
    .count()
    .rename("night_orders")
)

experiment_data = assignments.merge(
    night_counts,
    on="customer_id",
    how="left"
)

experiment_data["night_orders"] = (
    experiment_data["night_orders"].fillna(0)
)

# Filter experiment by selected city when possible

if selected_city != "All Cities":

    customers = pd.read_csv(
        RAW_DIR / "customers.csv"
    )

    experiment_data = experiment_data.merge(
        customers[["customer_id", "city"]],
        on="customer_id",
        how="left"
    )

    experiment_data = experiment_data[
        experiment_data["city"] == selected_city
    ]

experiment_summary = experiment_data.groupby(
    "experiment_group"
).agg(
    Assigned_Users=("customer_id", "nunique"),
    Total_Night_Orders=("night_orders", "sum")
)

experiment_summary["Orders_Per_User"] = (
    experiment_summary["Total_Night_Orders"]
    / experiment_summary["Assigned_Users"]
)

if {"free_delivery", "control"}.issubset(
    experiment_summary.index
):

    free_rate = experiment_summary.loc[
        "free_delivery", "Orders_Per_User"
    ]

    control_rate = experiment_summary.loc[
        "control", "Orders_Per_User"
    ]

    experiment_lift = (
        (free_rate / control_rate - 1) * 100
        if control_rate else 0
    )

else:
    experiment_lift = 0


# ==========================================
# 9. CITY-WISE NIGHT PROFITABILITY
# ==========================================

# Use night-specific data irrespective of period filter.

all_night_margin = all_night_orders.merge(
    rider_costs,
    on="hour",
    how="left"
)

all_night_margin["contribution"] = (
    (
        all_night_margin["gmv"]
        - all_night_margin["discount"]
    )
    * costs["gross_margin_on_goods"]
    + all_night_margin["delivery_fee"]
    - all_night_margin["rider_cost_per_order"]
    - costs["packaging_cost_per_order"]
)

# Match night refunds

all_refund_details = refunds[
    [
        "gmv", "discount", "delivery_fee",
        "order_id"
    ]
].copy()

all_refund_details["original_order_id"] = (
    all_refund_details["order_id"].astype(str)
    .str.replace(r"-R$", "", regex=True)
)

all_refund_details = all_refund_details.rename(
    columns={
        "gmv": "gmv_refund",
        "discount": "discount_refund",
        "delivery_fee": "delivery_fee_refund"
    }
)

all_refund_details = all_refund_details.merge(
    all_launch_orders[
        ["order_id", "city", "period"]
    ],
    left_on="original_order_id",
    right_on="order_id",
    how="inner"
)

all_refund_details["refund_contribution"] = (
    (
        all_refund_details["gmv_refund"]
        - all_refund_details["discount_refund"]
    )
    * costs["gross_margin_on_goods"]
    + all_refund_details["delivery_fee_refund"]
)

all_night_refunds = all_refund_details[
    all_refund_details["period"].str.lower() == "night"
]

city_night = all_night_margin.groupby("city").agg(
    Night_Orders=("order_id", "count"),
    Total_Contribution=("contribution", "sum")
)

city_night_refunds = (
    all_night_refunds.groupby("city")[
        "refund_contribution"
    ].sum()
)

city_night["Total_Contribution"] += (
    city_night_refunds.reindex(city_night.index).fillna(0)
)

night_store_counts = (
    night_enabled_stores.groupby("city")["store_id"].count()
)

city_night["Total_Contribution"] -= (
    night_store_counts.reindex(city_night.index).fillna(0)
    * number_of_nights
    * costs["night_store_cost_per_store_per_night_inr"]
)

city_night["Contribution_Per_Order"] = (
    city_night["Total_Contribution"]
    / city_night["Night_Orders"]
)


# ==========================================
# 10. DATA QUALITY
# ==========================================

exact_duplicates = int(
    raw_orders.duplicated().sum()
)

after_exact = raw_orders.drop_duplicates()

repeated_ids = int(
    after_exact.duplicated(subset=["order_id"]).sum()
)

total_duplicates = (
    len(raw_orders)
    - len(after_exact.drop_duplicates(subset=["order_id"]))
)

utc_rows = int(
    raw_orders["created_at"].astype(str)
    .str.strip().str.endswith("Z").sum()
)


# ==========================================
# 11. DASHBOARD DISPLAY
# ==========================================

st.title("🌙 ZIPTO NIGHT OWL")

st.subheader(
    "Are late-night orders making or losing money?"
)

st.markdown(
    "Business Performance Analysis | "
    "Day vs Night | Since 28 September 2026"
)

st.caption(
    f"Selected City: {selected_city} | "
    f"Selected Period: {selected_period}"
)

st.divider()

# BUSINESS OVERVIEW

st.subheader("📊 Business Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Delivered Orders",
    f"{total_orders:,}"
)

c2.metric(
    "Since-launch Orders",
    f"{launch_count:,}"
)

c3.metric(
    "Night Order Share",
    f"{night_share:.2f}%"
)

c4.metric(
    "Night Repeat Rate",
    f"{repeat_rate:.2f}%"
)

# PROFITABILITY

st.divider()

st.subheader("💰 Day vs Night Profitability")

p1, p2, p3 = st.columns(3)

if "Day" in margin_summary.index:
    p1.metric(
        "Day Contribution / Order",
        f"₹{margin_summary.loc['Day', 'Contribution Per Order']:.2f}"
    )
else:
    p1.metric("Day Contribution / Order", "N/A")

if "Night" in margin_summary.index:
    p2.metric(
        "Night Contribution / Order",
        f"₹{margin_summary.loc['Night', 'Contribution Per Order']:.2f}"
    )
else:
    p2.metric("Night Contribution / Order", "N/A")

p3.metric(
    "Free Delivery Lift",
    f"{experiment_lift:.2f}%"
)

st.caption(
    "Contribution includes refunds, rider cost, packaging "
    "and fixed night store costs."
)

# CITY GMV

st.divider()

st.subheader("🏙️ City-wise Net GMV")

city_chart = city_summary.reset_index()

if not city_chart.empty:

    fig_city = px.bar(
        city_chart,
        x="city",
        y="Net GMV",
        color="city",
        title="Net GMV by City",
        text_auto=".2s"
    )

    st.plotly_chart(
        fig_city,
        use_container_width=True
    )

    st.dataframe(
        city_summary.style.format("₹{:,.2f}"),
        use_container_width=True
    )

else:
    st.info("No city GMV data for this selection.")

# DAY VS NIGHT COMPARISON

st.divider()

st.subheader("🌞 Day vs 🌙 Night Comparison")

comparison = pd.DataFrame({
    "Period": ["Day", "Night"],
    "Average GMV AOV": [
        aov.get("Day", 0),
        aov.get("Night", 0)
    ],
    "On-time Delivery (%)": [
        on_time.get("Day", 0),
        on_time.get("Night", 0)
    ],
    "Refund Rate (%)": [
        refund_summary["Refund Rate (%)"].get("Day", 0),
        refund_summary["Refund Rate (%)"].get("Night", 0)
    ],
    "Contribution / Order": [
        margin_summary["Contribution Per Order"].get("Day", 0),
        margin_summary["Contribution Per Order"].get("Night", 0)
    ]
})

if selected_period != "Both":
    comparison = comparison[
        comparison["Period"] == selected_period
    ]

st.dataframe(
    comparison.style.format({
        "Average GMV AOV": "₹{:,.2f}",
        "On-time Delivery (%)": "{:.2f}%",
        "Refund Rate (%)": "{:.2f}%",
        "Contribution / Order": "₹{:,.2f}"
    }),
    use_container_width=True
)

if not comparison.empty:

    col1, col2 = st.columns(2)

    with col1:

        fig_aov = px.bar(
            comparison,
            x="Period",
            y="Average GMV AOV",
            color="Period",
            title="Average Order Value"
        )

        st.plotly_chart(
            fig_aov,
            use_container_width=True
        )

    with col2:

        fig_refund = px.bar(
            comparison,
            x="Period",
            y="Refund Rate (%)",
            color="Period",
            title="Refund Rate Comparison"
        )

        st.plotly_chart(
            fig_refund,
            use_container_width=True
        )

# NIGHT CITY PROFITABILITY

st.divider()

st.subheader("🌃 Night Contribution by City")

if not city_night.empty:

    city_night_chart = city_night.reset_index()

    fig_night = px.bar(
        city_night_chart,
        x="city",
        y="Contribution_Per_Order",
        color="Contribution_Per_Order",
        title="Night Contribution Per Order by City",
        text_auto=".2f"
    )

    fig_night.add_hline(
        y=0,
        line_dash="dash"
    )

    st.plotly_chart(
        fig_night,
        use_container_width=True
    )

    st.dataframe(
        city_night.style.format({
            "Total_Contribution": "₹{:,.2f}",
            "Contribution_Per_Order": "₹{:,.2f}"
        }),
        use_container_width=True
    )

    worst_city = city_night[
        "Contribution_Per_Order"
    ].idxmin()

    st.warning(
        f"{worst_city} has the most negative "
        "night contribution per order."
    )

else:
    st.info("No night profitability data for this selection.")

# CUSTOMER BEHAVIOUR

st.divider()

st.subheader("🔁 Night Customer Behaviour")

r1, r2, r3 = st.columns(3)

r1.metric(
    "Customers with Night Orders",
    f"{customers_with_night:,}"
)

r2.metric(
    "Repeat Night Customers",
    f"{repeat_customers:,}"
)

r3.metric(
    "Night Repeat Rate",
    f"{repeat_rate:.2f}%"
)

# EXPERIMENT

st.divider()

st.subheader("🧪 Free Delivery Experiment")

if not experiment_summary.empty:

    experiment_chart = experiment_summary.reset_index()

    fig_experiment = px.bar(
        experiment_chart,
        x="experiment_group",
        y="Orders_Per_User",
        color="experiment_group",
        title="Night Orders per Assigned User",
        text_auto=".4f"
    )

    st.plotly_chart(
        fig_experiment,
        use_container_width=True
    )

    st.dataframe(
        experiment_summary.style.format({
            "Orders_Per_User": "{:.4f}"
        }),
        use_container_width=True
    )

    st.info(
        f"Free delivery group showed a {experiment_lift:.2f}% "
        "higher night orders-per-user rate than control. "
        "This is an observed difference, not proof of causation."
    )

# DATA QUALITY

st.divider()

st.subheader("🧹 Data Quality & Cleaning")

d1, d2, d3 = st.columns(3)

d1.metric(
    "Original Raw Rows",
    f"{len(raw_orders):,}"
)

d2.metric(
    "Duplicate Rows Removed",
    f"{total_duplicates:,}"
)

d3.metric(
    "Raw UTC Timestamp Rows",
    f"{utc_rows:,}"
)

st.write("**Duplicate breakdown**")

st.write(
    f"- Exact duplicate rows: {exact_duplicates:,}"
)

st.write(
    f"- Repeated order ID rows after exact deduplication: {repeated_ids:,}"
)

# ==========================================
# DOWNLOAD REPORTS
# ==========================================

st.divider()
st.subheader("📥 Download Reports")

d1, d2, d3 = st.columns(3)

with d1:
    st.download_button(
        "Download Orders",
        data=launch_orders.to_csv(index=False).encode("utf-8"),
        file_name="zippto_filtered_orders.csv",
        mime="text/csv"
    )

with d2:
    st.download_button(
        "Download City GMV",
        data=city_summary.reset_index().to_csv(index=False).encode("utf-8"),
        file_name="zippto_city_gmv.csv",
        mime="text/csv"
    )

with d3:
    st.download_button(
        "Download Comparison",
        data=comparison.to_csv(index=False).encode("utf-8"),
        file_name="zippto_day_night_comparison.csv",
        mime="text/csv"
    )


# FOOTER

st.divider()

st.caption(
    "Zippto Night Owl | Data Analytics Project | "
    "Based on the supplied project dataset."
)
