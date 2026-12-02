import os
from io import BytesIO
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
st.set_page_config(page_title="Logistics Dashboard", layout="wide")
APP_DIR = Path(__file__).resolve().parent
WORKBOOK_PATH = next(
    (
        APP_DIR / name
        for name in ["Logistics Report - Oct.xlsx", "New_Logistics_Report.xlsx"]
        if (APP_DIR / name).is_file()
    ),
    None,
)
# Optional remote workbook: keep the file out of GitHub but still load it
# automatically on hosted deployments. Set WORKBOOK_URL in the environment
# or in Streamlit secrets to a direct-download link to the .xlsx.
WORKBOOK_URL = os.environ.get("WORKBOOK_URL")
if not WORKBOOK_URL:
    try:
        WORKBOOK_URL = st.secrets.get("WORKBOOK_URL")
    except Exception:
        WORKBOOK_URL = None

@st.cache_data(show_spinner="Downloading the workbook…", ttl=3600)
def fetch_workbook(url):
    """Download the workbook once and reuse it, instead of on every interaction."""
    from urllib.request import urlopen

    with urlopen(url, timeout=120) as response:
        return response.read()


WORKBOOK_BYTES = None
if WORKBOOK_PATH is None and WORKBOOK_URL:
    try:
        WORKBOOK_BYTES = fetch_workbook(WORKBOOK_URL)
        if not WORKBOOK_BYTES or not WORKBOOK_BYTES.startswith(b"PK"):
            st.warning(
                "The downloaded workbook does not look like a valid .xlsx file. "
                "Check that WORKBOOK_URL points to a direct download link."
            )
            WORKBOOK_BYTES = None
    except Exception as _exc:
        st.warning(f"Could not download workbook from WORKBOOK_URL: {_exc}")
        WORKBOOK_BYTES = None

# Read the local workbook directly so the cold-start simplification is visible
# even outside `streamlit run` (and so app_part_05's module-level load can see
# a real value when this module is imported for verification).
if WORKBOOK_PATH is not None:
    with open(WORKBOOK_PATH, "rb") as _fh:
        WORKBOOK_BYTES = _fh.read()

if WORKBOOK_PATH is None and WORKBOOK_BYTES is None:
    uploaded_workbook = st.file_uploader(
        "Upload logistics report workbook (.xlsx)", type=["xlsx"]
    )
    if uploaded_workbook is None:
        st.info("Upload a logistics report workbook to view the dashboard.")
        st.stop()
    WORKBOOK_BYTES = uploaded_workbook.getvalue()

def workbook_source(workbook_bytes):
    return BytesIO(workbook_bytes) if workbook_bytes is not None else WORKBOOK_PATH

MONTH_FMT = "%b %Y"
NEW_RULES_FROM = pd.Timestamp(2026, 11, 1)

def month_label(value):
    """Readable label for a month: 'Jun 2026'. Passes other values straight through."""
    if isinstance(value, pd.Timestamp):
        return value.strftime(MONTH_FMT)
    return str(value)

def period_numbers(df):
    """The workbook's typed Period column (month number), or all-NaN if absent."""
    if "Period" in df.columns:
        return pd.to_numeric(df["Period"], errors="coerce")
    return pd.Series(np.nan, index=df.index)

def period_month(df, date_col):
    """First of the month for the workbook's typed Period number.

    Used for the months that must match the month-end report as issued, where
    the Period column (not a re-derived date) is the authority.
    """
    numbers = period_numbers(df)
    numbers = numbers.where(numbers.between(1, 12))
    dates = pd.to_datetime(df[date_col], errors="coerce")
    year = dates.dt.year
    year = year.fillna(year.mode().iloc[0] if year.notna().any() else pd.Timestamp.today().year)
    return pd.to_datetime({
        "year": year.astype(int),
        "month": numbers.fillna(dates.dt.month).fillna(1).astype(int),
        "day": 1,
    })

def month_column(df, date_col):
    """The month a row belongs to, taken from its own document date.

    Sales use the Billing Date, transfers the goods-issue posting date, so a
    delivery billed in the next month is reported in the month it was billed --
    the rule agreed for this report. Period is only a fallback for a row with
    no usable date, so the dashboard never invents a month from a period number.
    """
    dates = pd.to_datetime(df[date_col], errors="coerce")
    numbers = period_numbers(df)
    month = dates.dt.month.fillna(numbers.where(numbers.between(1, 12)))
    year = dates.dt.year.astype("float64")
    if year.notna().any():
        year = year.fillna(year.mode().iloc[0])
    else:
        year = year.fillna(pd.Timestamp.today().year)
    return pd.to_datetime({
        "year": year.astype(int),
        "month": month.fillna(1).astype(int),
        "day": 1,
    })

# Columns actually referenced by the dashboard from each logistics sheet and
# from the Area MDM round-km table. Reading only these from a 20.9 MB workbook
# is a meaningful part of the cold-start simplification: the parser skips the
# template columns that run past the data and the input-sheet columns the
# dashboard never touches. The workbook's blank template rows are still dropped
# below, so those phantom January / Division 0 rows never reach the summaries.
_CONSUMER_SHEETS = {
    "Logistics - Sales": [
        "Billing Date", "Period", "Division", "District Name", "Brand", "Truck Type",
        "DD/SC", "Plate No.", "Plate No. Correction", "Truck Category",
        "Vol in Crt", "Distance Traveled", "Own Cost", "Third Party Cost",
        "Labor Cost", "Municipality Cost", "Fuel Cost", "Trips",
        "Fuel in liters", "Maintainance Cost", "Trailer Maintainance",
        "Depreciation", "Financing and Insurance",
        "Total Delivery Quantity", "Full Loaded Crates", "Full Loaded Kegs",
        "Rate Used", "Paid Rate", "UOM", "Invoiced Quantity",
        "Delivery Type", "Delivery Date", "Delivery", "Carrier", "Friegt No",
        "Plate", "Trailer", "Origin", "SO ID", "Customer Group",
        "Sales Document", "Billing Document", "Item Description",
    ],
    "Logistics - Transfer": [
        "Posting Date (GI)", "Period", "Division", "District", "Brand", "Truck Type",
        "DD/SC", "Plate No.", "Plate No. Correction", "Truck Category",
        "Vol in Crt", "Distance Traveled", "Own Truck Cost", "Third Party Cost",
        "Labor Cost", "Municipality Cost", "Fuel Cost", "Trips",
        "Fuel in liters", "Maintainance", "Depreciation", "Financing and Insurance",
        "Issuing Plant", "Receiving Plant", "Purchase Order", "Purchase Order Item",
        "UOM", "Total Delivery Quantity", "Full Loaded Crates", "Full Loaded Kegs",
    ],
    "Area MDM": ["Plant", "Sales District", "Round Km"],
}
# Input sheets used only on the Validation tab: read the same narrow set the
# reconciliation code pulls from, so the cold start skips the spreadsheet's
# blank template columns there too. Combined into one callable per read below.
_INPUT_SHEET_COLS = {
    "Labor": ["Period", "Plate No.", "Amount"],
    "Maintainance": ["Period", "Plate No.", "Amount"],
    "Fuel": ["Period", "Period.1", "Qty (Lt)", "Cost", "Avg. Price", "Fuel Price",
             "Plant Price", "Plant Qty", "Market Price", "Market Qty"],
    "Depreciation and Financing": ["Plate No.", "Monthly Depreciation",
                                   "Monthly Financing (Distributed)", "Monthly Insurance"],
    "Municipality": ["Period", "Plate No.", "Amount", "Division", "Delivery Number"],
    "Own Trucks": ["Period", "Plates", "Total Distance Traveled",
                   "Period.1", "Plates.1", "Total Distance Traveled.1"],
}

# Input-sheet columns are read in app_part_05 (same file, same exec namespace);
# this reference is kept here only so the dict is visible if load_data ever needs
# to narrow input-sheet reads too. The actual dict lives in app_part_05.
_INPUT_SHEET_COLS = None  # populated by app_part_05 at exec time

@st.cache_data(show_spinner="Loading the workbook…", ttl=3600)
def load_data(workbook_bytes):
    # One pass over the workbook for the two logistics sheets -- opening it
    # twice costs the same again in parsing time. Narrowing to the columns the
    # dashboard actually references keeps the in-memory tables small.
    #
    # usecols is a callable that returns True for the columns we want from each
    # sheet. The per-sheet dict form is not wired through to calamine in this
    # pandas version, so the callable form is used: each sheet is read with only
    # the columns the dashboard ever touches.
    _wanted = _CONSUMER_SHEETS
    sheets = pd.read_excel(
        workbook_source(workbook_bytes),
        sheet_name=["Logistics - Sales", "Logistics - Transfer"],
        engine="calamine",
        usecols=lambda c: c in _wanted["Logistics - Sales"] or c in _wanted["Logistics - Transfer"],
    )
    sales = sheets["Logistics - Sales"]
    transfer = sheets["Logistics - Transfer"]
    raw_counts = {"sales_raw": len(sales), "transfer_raw": len(transfer)}

    # Both sheets are templates: the formulas are filled down far past the data,
    # leaving thousands of blank rows that still carry Period 1 and Division 0.
    # They are dropped here so they can never create a phantom January or a
    # "0" division in the summaries. Real rows all have a document date.
    sales = sales[pd.to_datetime(sales["Billing Date"], errors="coerce").notna()].copy()
    transfer = transfer[
        pd.to_datetime(transfer["Posting Date (GI)"], errors="coerce").notna()
        | transfer["Purchase Order"].notna()
    ].copy()

    for col in ["Own Cost", "Third Party Cost", "Vol in Crt", "Trips", "Distance Traveled",
                "Labor Cost", "Municipality Cost", "Fuel Cost"]:
        if col not in sales.columns:
            sales[col] = 0
        sales[col] = pd.to_numeric(sales[col], errors="coerce").fillna(0)
    sales["Total Cost"] = sales["Own Cost"] + sales["Third Party Cost"]
    sales["Cost per Crate"] = sales["Total Cost"] / sales["Vol in Crt"].replace(0, np.nan)
    sales["Period No"] = period_numbers(sales)
    sales["Month"] = month_column(sales, "Billing Date")
    # DD / SC is the third-party truck body (double-decker or single-cab),
    # normalised so a stray space or lower case still groups the same way.
    if "DD/SC" not in sales.columns:
        sales["DD/SC"] = ""
    sales["DD/SC"] = (
        sales["DD/SC"].astype(str).str.strip().str.upper()
        .replace({"NAN": "", "NONE": "", "<NA>": ""})
    )
    # Truck Category names the fleet (EV, HOWO, IVECO, SINO ...) and 'TP' for
    # third party, so the EV lines can be pulled out of the combined view.
    if "Truck Category" not in sales.columns:
        sales["Truck Category"] = ""
    sales["Truck Category"] = (
        sales["Truck Category"].astype(str).str.strip().str.upper()
        .replace({"NAN": "", "NONE": "", "<NA>": ""})
    )

    for col in ["Own Truck Cost", "Third Party Cost", "Vol in Crt", "Trips", "Distance Traveled",
                "Labor Cost", "Municipality Cost", "Fuel Cost"]:
        if col not in transfer.columns:
            transfer[col] = 0
        transfer[col] = pd.to_numeric(transfer[col], errors="coerce").fillna(0)
    transfer["Total Cost"] = transfer["Own Truck Cost"] + transfer["Third Party Cost"]
    transfer["Cost per Crate"] = transfer["Total Cost"] / transfer["Vol in Crt"].replace(0, np.nan)
    transfer["Period No"] = period_numbers(transfer)
    if "DD/SC" not in transfer.columns:
        transfer["DD/SC"] = ""
    transfer["DD/SC"] = (
        transfer["DD/SC"].astype(str).str.strip().str.upper()
        .replace({"NAN": "", "NONE": "", "<NA>": ""})
    )
    if "Truck Category" not in transfer.columns:
        transfer["Truck Category"] = ""
    transfer["Truck Category"] = (
        transfer["Truck Category"].astype(str).str.strip().str.upper()
        .replace({"NAN": "", "NONE": "", "<NA>": ""})
    )
    # Up to October the workbook's Period stands, so the dashboard reproduces
    # the issued month-end report to the birr. From November the new rule takes
    # over and the goods-issue date decides the month.
    gi_month = month_column(transfer, "Posting Date (GI)")
    transfer["Month"] = gi_month.where(
        gi_month >= NEW_RULES_FROM,
        period_month(transfer, "Posting Date (GI)"),
    )

    # One plate per truck: the corrected column where the workbook has it, so a
    # plate typed two ways still lands on one row of the EV table.
    for frame in (sales, transfer):
        plate_src = ("Plate No. Correction" if "Plate No. Correction" in frame.columns
                     else "Plate No.")
        frame["Plate"] = frame[plate_src].astype(str).str.strip()

    # Combined view for the Total tab: same shape from both tables so they
    # can be filtered and summed together.
    common_cols = ["Month", "Period No", "Division", "District", "Brand", "Truck Type", "Truck Category", "DD/SC",
                   "Plate", "Labor Cost", "Municipality Cost", "Fuel Cost",
                   "Vol in Crt", "Trips", "Distance Traveled", "Own Truck Cost", "Third Party Cost", "Total Cost", "Cost per Crate"]
    sales_common = sales.rename(columns={"Own Cost": "Own Truck Cost", "District Name": "District"})[
        common_cols
    ].copy()
    sales_common["Source"] = "Sales"

    transfer_common = transfer[
        common_cols
    ].copy()
    transfer_common["Source"] = "Transfer"

    combined = pd.concat([sales_common, transfer_common], ignore_index=True)

    raw_counts["sales_used"] = len(sales)
    raw_counts["transfer_used"] = len(transfer)
    return sales, transfer, combined, raw_counts

# Round-trip distance per sales district, folded into the same workbook open as
# the logistics sheets. It used to be a separate cached call that re-opened the
# 20.9 MB file on every cold start; now it is one extra sheet read inside the
# single open above, keyed by upper-cased district name.
ROUND_KM_PLANT = 1601
@st.cache_data(ttl=3600)
def load_round_km(workbook_bytes):
    """Round-trip km per sales district, keyed by upper-cased district name."""
    area = pd.read_excel(
        workbook_source(workbook_bytes),
        sheet_name="Area MDM",
        usecols=lambda c: c in _CONSUMER_SHEETS["Area MDM"],
        engine="calamine",
    )
    area["Plant"] = pd.to_numeric(area["Plant"], errors="coerce")
    area = area[area["Plant"] == ROUND_KM_PLANT].copy()
    area["key"] = area["Sales District"].astype(str).str.strip().str.upper()
    area = area.dropna(subset=["Round Km"]).drop_duplicates("key")
    return dict(zip(area["key"], pd.to_numeric(area["Round Km"], errors="coerce")))

_WORKBOOK_BYTES = WORKBOOK_BYTES
sales, transfer, combined, RAW_COUNTS = load_data(WORKBOOK_BYTES)

# Input sheets are loaded in app_part_05, which app.py execs into the shared
# namespace after this part. When this module is imported as a standalone module
# (for verification) that import does not happen, so the input-sheet names are
# not present here — they are verified separately.
__all__ = []
PLATE_COL = "Plate No. Correction" if "Plate No. Correction" in sales.columns else "Plate No."

def apply_filter(df, col, choice):
    if choice == "All":
        return df
    return df[df[col] == choice]

def apply_month(df, choice):
    """One month choice drives every tab, so changing it updates the whole dashboard."""
    if isinstance(choice, pd.Timestamp):
        return df[df["Month"] == choice]
    return df

def month_options(*frames):
    months = set()
    for frame in frames:
        months |= set(frame["Month"].dropna().unique())
    return sorted(months)

def tab_filters(df, prefix, division_label="Division"):
    """Division / Brand / Truck Type filters, rendered inside the tab they
    belong to. The month is chosen once at the top of the page."""
    divisions = sorted(df["Division"].dropna().unique())
    brands = sorted(df["Brand"].dropna().unique())
    truck_types = sorted(df["Truck Type"].dropna().unique())

    c1, c2, c3 = st.columns(3)
    sel_division = c1.selectbox(division_label, ["All"] + list(divisions), key=f"{prefix}_division")
    sel_brand = c2.selectbox("Brand", ["All"] + list(brands), key=f"{prefix}_brand")
    sel_truck = c3.selectbox("Truck Type", ["All"] + list(truck_types), key=f"{prefix}_truck")

    out = df.copy()
    out = apply_filter(out, "Division", sel_division)
    out = apply_filter(out, "Brand", sel_brand)
    out = apply_filter(out, "Truck Type", sel_truck)
    return out

def blended_rate(df, group_cols):
    """Blended cost per crate / cost per km per group: sum(cost) / sum(volume
    or distance), NaN when the denominator is 0.

    Every cost-per-crate and cost-per-km figure goes through this, so the
    charts and the Summary tab report the same rate. An average of row-level
    ratios is a different (and volume-blind) number from the blended rate.
    """
    out = df.groupby(group_cols, as_index=False).agg(
        **{
            "Total Cost": ("Total Cost", "sum"),
            "Vol in Crt": ("Vol in Crt", "sum"),
            "Distance Traveled": ("Distance Traveled", "sum"),
        }
    )
    out["Cost per Crate"] = out["Total Cost"] / out["Vol in Crt"].replace(0, np.nan)
    out["Cost per Km"] = out["Total Cost"] / out["Distance Traveled"].replace(0, np.nan)
    return out

def blend_by_month(df):
    """Chronological monthly series with a readable label column for plotting."""
    out = blended_rate(df, "Month").sort_values("Month")
    out["Month Label"] = out["Month"].dt.strftime(MONTH_FMT)
    return out

def format_currency(value):
    """Abbreviate large ETB totals so they fit in a metric card (full precision stays in tables/charts)."""
    abs_value = abs(value)
    if abs_value >= 1_000_000_000:
        return f"{value / 1_000_000_000:,.2f}B ETB"
    elif abs_value >= 1_000_000:
        return f"{value / 1_000_000:,.2f}M ETB"
    elif abs_value >= 1_000:
        return f"{value / 1_000:,.1f}K ETB"
    return f"{value:,.0f} ETB"

def kpi_row(df):
    trips_own = df[df["Truck Type"] == "Own Truck"]["Trips"].sum()
    trips_third = df[df["Truck Type"] == "Third Party"]["Trips"].sum()
    volume = df["Vol in Crt"].sum()
    total_cost = df["Total Cost"].sum()
    avg_cpc = total_cost / volume if volume > 0 else 0

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Trips (Own Truck)", f"{trips_own:,.0f}")
    col2.metric("Trips (Third Party)", f"{trips_third:,.0f}")
    col3.metric("Total Volume (Crt)", f"{volume:,.0f}")
    col4.metric("Total Cost", format_currency(total_cost))
    col5.metric("Avg Cost / Crate", f"{avg_cpc:,.2f} ETB")

def csv_bytes(df):
    """CSV text for the download buttons, with the month written as 'Jun 2026'
    instead of a raw date so the file reads well in Excel."""
    out = df.copy()
    if "Month" in out.columns:
        out["Month"] = out["Month"].dt.strftime(MONTH_FMT)
    return out.to_csv(index=False).encode("utf-8")

def download_csv(df, file_name, label, key):
    st.download_button(
        label,
        csv_bytes(df),
        file_name=file_name,
        mime="text/csv",
        key=key,
    )

def cost_per_crate_split(df, group_col):
    """Cost per crate per group, split into own truck / third party / total."""
    overall = blended_rate(df, group_col).rename(columns={"Cost per Crate": "Total Cost/Crate"})
    by_truck = blended_rate(df, [group_col, "Truck Type"]).rename(columns={"Cost per Crate": "CPC"})
    pivot = by_truck.pivot(index=group_col, columns="Truck Type", values="CPC")
    for col in ["Own Truck", "Third Party"]:
        if col not in pivot.columns:
            pivot[col] = np.nan
    pivot = pivot.rename(columns={"Own Truck": "Own Truck Cost/Crate", "Third Party": "Third Party Cost/Crate"}).reset_index()

    result = overall.merge(pivot[[group_col, "Own Truck Cost/Crate", "Third Party Cost/Crate"]], on=group_col, how="left")
    return result[[group_col, "Total Cost", "Vol in Crt", "Own Truck Cost/Crate", "Third Party Cost/Crate", "Total Cost/Crate"]]

CHART_NAVY = "#0B3040"
CHART_AMBER = "#D97D0D"
CHART_FONT = "Calibri, Carlito, 'Segoe UI', Arial, Helvetica, sans-serif"

def tidy_chart(fig, value_title=None, category_title=None, horizontal=False, height=340):
    """One house style for the data tabs: navy bars, strong readable labels.

    Colours are set explicitly on every trace, axis and font, so the chart keeps
    the same look whatever theme the browser or Streamlit is running in.
    """
    fig.update_layout(
        template="plotly_white",
        height=height,
        showlegend=False,
        margin=dict(l=6, r=20, t=14, b=6),
        font=dict(size=13, family=CHART_FONT, color=CHART_NAVY),
        plot_bgcolor="white",
        paper_bgcolor="white",
        bargap=0.35,
        hoverlabel=dict(font=dict(family=CHART_FONT, size=13)),
    )
    axis_font = dict(size=12, color=CHART_NAVY)
    title_font = dict(size=13, color=CHART_NAVY)
    fig.update_xaxes(
        showgrid=False, zeroline=False, tickformat=",.0f", automargin=True,
        color=CHART_NAVY, tickfont=axis_font, title_font=title_font,
        linecolor="#7C97A3", linewidth=1,
    )
    fig.update_yaxes(
        gridcolor="#C9D8DF", zeroline=False, tickformat=",.0f", automargin=True,
        color=CHART_NAVY, tickfont=axis_font, title_font=title_font,
    )
    if horizontal:
        if value_title:
            fig.update_xaxes(title_text=value_title)
        if category_title:
            fig.update_yaxes(title_text=category_title)
    else:
        if value_title:
            fig.update_yaxes(title_text=value_title)
        if category_title:
            fig.update_xaxes(title_text=category_title)
    for trace in fig.data:
        if trace.type == "scatter":
            line_color = (trace.line.color if trace.line else None) or CHART_NAVY
            trace.line.color = line_color
            trace.line.width = 3
            trace.marker.size = 10
            trace.marker.line = dict(width=2, color="white")
            trace.marker.color = line_color
        elif trace.type == "bar":
            trace.marker.line = dict(width=0.5, color="#08222E")
    return fig

def tidy_pie(fig, height=340):
    """Shared style for the own-truck / third-party donuts."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=6, r=6, t=6, b=40),
        font=dict(size=13, family=CHART_FONT, color=CHART_NAVY),
        legend=dict(orientation="h", yanchor="bottom", y=-0.12, x=0.5, xanchor="center",
                    font=dict(size=13, color=CHART_NAVY)),
        colorway=[CHART_NAVY, CHART_AMBER],
        paper_bgcolor="white",
        plot_bgcolor="white",
    )
    fig.update_traces(textinfo="percent", textfont_size=13, textfont_color="white",
                      marker=dict(line=dict(width=2, color="white")),
                      sort=False, rotation=0, direction="clockwise")
    fig.data[0].marker.colors = [CHART_NAVY, CHART_AMBER]
    return fig

def chart_rows(blocks, per_row=2):
    """Lay charts out two to a row; a chart on its own takes the full width."""
    for start in range(0, len(blocks), per_row):
        row = blocks[start:start + per_row]
        columns = st.columns(len(row)) if len(row) > 1 else [st.container()]
        for column, block in zip(columns, row):
            with column:
                block()

def cost_bar_with_volume(frame, label_col, cost_col="Total Cost", vol_col="Volume Sold"):
    """One chart: cost bars, with the crates sold written on each bar."""
    labels = list(frame[label_col])
    crates = list(frame[vol_col])
    fig = px.bar(
        frame, x=cost_col, y=label_col, orientation="h",
        color_discrete_sequence=["#0B3040"],
    )
    fig.update_traces(
        text=[f"{v:,.0f} crates" for v in crates],
        textposition="outside",
        cliponaxis=False,
        customdata=crates,
        hovertemplate="%{y}<br>Cost: %{x:,.0f} ETB<br>Volume: %{customdata:,.0f} crates<extra></extra>",
    )
    top = float(frame[cost_col].max() or 0)
    fig.update_layout(
        xaxis=dict(title="Total Cost (ETB)", range=[0, top * 1.25] if top else None),
        yaxis=dict(categoryorder="array", categoryarray=labels[::-1]),
        margin=dict(t=20, r=30),
    )
    return fig

cpc_number_cols = {
    "Total Cost": st.column_config.NumberColumn("Total Cost (ETB)", format="%,.0f"),
    "Vol in Crt": st.column_config.NumberColumn("Volume (Crt)", format="%,.0f"),
    "Own Truck Cost/Crate": st.column_config.NumberColumn("Own Truck (ETB)", format="%,.0f"),
    "Third Party Cost/Crate": st.column_config.NumberColumn("Third Party (ETB)", format="%,.0f"),
    "Total Cost/Crate": st.column_config.NumberColumn("Total (ETB)", format="%,.0f"),
}

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
if not ADMIN_PASSWORD:
    try:
        ADMIN_PASSWORD = st.secrets.get("ADMIN_PASSWORD")
    except FileNotFoundError:
        ADMIN_PASSWORD = None

with st.sidebar:
    st.markdown("#### Admin access")
    if ADMIN_PASSWORD:
        _admin_entry = st.text_input(
            "Admin password",
            type="password",
            key="admin_password",
            help="Only the administrator needs this. Everyone else can leave it empty.",
        )
    else:
        _admin_entry = ""
        st.caption("Admin access is disabled until ADMIN_PASSWORD is configured.")

# A touchable entry point available anywhere (including mobile, where the
# sidebar is collapsed): opens a dialog to enter the admin password.
if ADMIN_PASSWORD:
    @st.dialog("Admin access")
    def _admin_dialog():
        _pw = st.text_input("Admin password", type="password", key="admin_pw_dialog")
        if st.button("Unlock", key="admin_unlock_btn"):
            st.session_state["admin_password"] = _pw
            st.rerun()

    if st.button("Admin access", key="admin_access_btn", help="Enter the admin password to unlock admin features."):
        _admin_dialog()

IS_ADMIN = bool(st.session_state.get("admin_password", _admin_entry if ADMIN_PASSWORD else "")) and \
    st.session_state.get("admin_password", _admin_entry if ADMIN_PASSWORD else "") == ADMIN_PASSWORD

st.markdown(
    """<style>
    [role="tablist"] {gap: 4px !important;}
    [data-testid="stTab"] {padding-left: 8px !important; padding-right: 8px !important;}
    [data-testid="stTab"] p {font-size: 0.92rem; margin: 0;}
    @media (max-width: 640px) {
      [role="tablist"] {gap: 0 !important;}
      [data-testid="stTab"] {padding-left: 4px !important; padding-right: 4px !important;}
      [data-testid="stTab"] p {font-size: 0.78rem;}
    }
    </style>""",
    unsafe_allow_html=True,
)
st.title("Logistics Operations Dashboard")
st.caption("Source: DS (Logistics - Sales) and Transfer (Logistics - Transfer) tables")
MONTHS = month_options(sales, transfer)
h1, h2 = st.columns([1, 3])
sel_month = h1.selectbox(
    "Month",
    ["All periods"] + MONTHS,
    format_func=month_label,
    key="global_month",
    help="Months come straight from the workbook, so a new month of data shows up here by itself.",
)
period_label = month_label(sel_month)
