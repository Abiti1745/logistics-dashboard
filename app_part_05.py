import numpy as np
import pandas as pd

# Columns actually referenced from each input sheet by the reconciliation code.
# Used as the usecols callable in load_inputs, so the cold start skips the
# spreadsheet's blank template columns on the input sheets too -- the same
# simplification as the logistics sheets.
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

def load_inputs(workbook_bytes, workbook_source):
    """The raw input sheets, used only for reconciliation here.

    Each sheet is read with only the columns the reconciliation code touches, so
    the cold start skips the spreadsheet's blank template columns on the input
    sheets too -- the same simplification as the logistics sheets.
    """
    _w = _INPUT_SHEET_COLS
    labor = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Labor",
        usecols=lambda c: c in _w["Labor"], engine="calamine",
    )
    labor["Amount"] = pd.to_numeric(labor["Amount"], errors="coerce")
    labor["Period"] = pd.to_numeric(labor["Period"], errors="coerce")

    maint = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Maintainance",
        usecols=lambda c: c in _w["Maintainance"], engine="calamine",
    )
    maint["Amount"] = pd.to_numeric(maint["Amount"], errors="coerce")
    maint["Period"] = pd.to_numeric(maint["Period"], errors="coerce")

    fuel = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Fuel",
        usecols=lambda c: c in _w["Fuel"], engine="calamine",
    )
    fuel["Cost"] = pd.to_numeric(fuel["Cost"], errors="coerce")
    fuel["Qty (Lt)"] = pd.to_numeric(fuel["Qty (Lt)"], errors="coerce")
    fuel["Avg. Price"] = pd.to_numeric(fuel["Avg. Price"], errors="coerce")
    fuel["Fuel Price"] = pd.to_numeric(fuel["Fuel Price"], errors="coerce")
    for col in ["Plant Price", "Plant Qty", "Market Price", "Market Qty", "Period"]:
        fuel[col] = pd.to_numeric(fuel[col], errors="coerce")
    fuel["Period.1"] = pd.to_numeric(fuel["Period.1"], errors="coerce")

    dep = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Depreciation and Financing",
        usecols=lambda c: c in _w["Depreciation and Financing"], engine="calamine",
    )
    for col in ["Monthly Depreciation", "Monthly Financing (Distributed)", "Monthly Insurance"]:
        dep[col] = pd.to_numeric(dep[col], errors="coerce")

    muni = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Municipality",
        usecols=lambda c: c in _w["Municipality"], engine="calamine",
    )
    muni["Amount"] = pd.to_numeric(muni["Amount"], errors="coerce")
    muni["Period"] = pd.to_numeric(muni["Period"], errors="coerce")

    trucks = pd.read_excel(
        workbook_source(workbook_bytes), sheet_name="Own Trucks",
        usecols=lambda c: c in _w["Own Trucks"], engine="calamine",
    )
    trucks["Period"] = pd.to_numeric(trucks["Period"], errors="coerce")
    trucks["Total Distance Traveled"] = pd.to_numeric(
        trucks["Total Distance Traveled"], errors="coerce"
    )
    return labor, maint, fuel, dep, muni, trucks

import html
# This module is exec'd by app.py into the shared namespace after app_part_01,
# so WORKBOOK_BYTES and workbook_source are available there. When this module
# is imported as a standalone module (for verification) those names are not in
# its own globals, so the load is skipped — the input sheets are verified
# separately.
try:
    _wb = WORKBOOK_BYTES
    _ws = workbook_source
except NameError:
    _wb = None
    _ws = None
if _wb is not None and _wb != b"":
    labor_in, maint_in, fuel_in, dep_in, muni_in, trucks_in = load_inputs(_wb, _ws)
else:
    labor_in = maint_in = fuel_in = dep_in = muni_in = trucks_in = None

def recon_rows(period):
    """Pool from the input sheet vs allocation in Sales + Transfer, for one period."""
    sales_p = sales[sales["Period No"] == period]
    transfer_p = transfer[transfer["Period No"] == period]

    def alloc(df, col):
        if col not in df.columns:
            return 0.0
        return float(pd.to_numeric(df[col], errors="coerce").fillna(0).sum())

    labor_pool = float(labor_in.loc[labor_in["Period"] == period, "Amount"].sum())
    maint_pool = float(maint_in.loc[maint_in["Period"] == period, "Amount"].sum())
    fuel_cost = float(fuel_in.loc[fuel_in["Period.1"] == period, "Cost"].sum())
    dep_pool = float(dep_in["Monthly Depreciation"].sum())
    fin_pool = float(dep_in["Monthly Financing (Distributed)"].sum() + dep_in["Monthly Insurance"].sum())
    muni_pool = float(muni_in.loc[muni_in["Period"] == period, "Amount"].sum())

    return [
        ("Labor", labor_pool,
         alloc(sales_p, "Labor Cost") + alloc(transfer_p, "Labor Cost"),
         "Idle trucks' labor to be prorated over own-truck distance"),
        ("Maintenance (truck + trailer)", maint_pool,
         alloc(sales_p, "Maintainance Cost") + alloc(sales_p, "Trailer Maintainance")
         + alloc(transfer_p, "Maintainance"),
         "Idle trucks' maintenance to be prorated over own-truck distance"),
        ("Depreciation", dep_pool,
         alloc(sales_p, "Depreciation") + alloc(transfer_p, "Depreciation"),
         "Charge to the plate every month, moving or not"),
        ("Financing + insurance", fin_pool,
         alloc(sales_p, "Financing and Insurance") + alloc(transfer_p, "Financing and Insurance"),
         "Charge to the plate every month, moving or not"),
        ("Municipality", muni_pool,
         alloc(sales_p, "Municipality Cost") + alloc(transfer_p, "Municipality Cost"),
         "Pool built from the detail rows, allocated by distance"),
    ]
def truck_km(period):
    """Distance per plate for one period, from both Own Trucks blocks.

    The sheet carries the diesel fleet in the first block and the electric
    trucks in a second block beside it, so a plate's real distance is the two
    added together. Missing the EV block makes every electric truck look idle.
    """
    km = truck_km_block(trucks_in, period, "Period", "Plates", "Total Distance Traveled")
    if "Plates.1" in trucks_in.columns:
        ev = truck_km_block(trucks_in, period, "Period.1", "Plates.1", "Total Distance Traveled.1")
        km = km.add(ev, fill_value=0)
    return km
def truck_km_block(frame, period, period_col, plate_col, km_col):
    block = frame.loc[frame[period_col] == period, [plate_col, km_col]].dropna(subset=[plate_col])
    return block.groupby(plate_col)[km_col].sum()
def idle_plates(periods):
    """Plates that carry labor, maintenance or depreciation but ran zero km."""
    rows = []
    for period in periods:
        labor_plate = labor_in.loc[labor_in["Period"] == period].groupby("Plate No.")["Amount"].sum()
        labor_plate.index = labor_plate.index.astype(str).str.strip()
        maint_plate = maint_in.loc[maint_in["Period"] == period].groupby("Plate No.")["Amount"].sum()
        maint_plate.index = maint_plate.index.astype(str).str.strip()
        km_plate = truck_km(period)
        km_plate.index = km_plate.index.astype(str).str.strip()
        dep_plate = dep_in.set_index("Plate No.")["Monthly Depreciation"]
        fin_plate = dep_in.set_index("Plate No.")[
            ["Monthly Financing (Distributed)", "Monthly Insurance"]
        ].sum(axis=1)

        for plate in sorted(set(labor_plate.index) | set(maint_plate.index)):
            km = km_plate.get(plate, 0)
            km = 0.0 if pd.isna(km) else float(km)
            if km > 0:
                continue
            rows.append({
                "Period": int(period),
                "Plate No.": plate,
                "Labor": float(labor_plate.get(plate, 0) or 0),
                "Maintenance": float(maint_plate.get(plate, 0) or 0),
                "Depreciation": float(dep_plate.get(plate, 0) or 0),
                "Financing + insurance": float(fin_plate.get(plate, 0) or 0),
                "KM Traveled": km,
            })
    return pd.DataFrame(rows)
# Cost-per-crate analysis tab (tab_cpc is created in app_part_02.py).
if 'tab_cpc' in globals():
    with tab_cpc:
        cpc_filters = st.columns(2)
        basis = cpc_filters[0].selectbox(
            "Truck basis",
            ["Total moved", "Own Truck", "Third Party"],
            key="cpc_basis",
            help="Same three blocks the Summary sheet keeps below the fold.",
        )
        # Divisions come from the data, so a new one appears here by itself.
        division_choice = cpc_filters[1].selectbox(
            "Division",
            ["All divisions"] + ordered_divisions(combined_m["Division"]),
            key="cpc_division",
            help="Pick one division to see only its sales offices, or keep all of them listed.",
        )

        basis_view = combined_m if basis == "Total moved" else combined_m[combined_m["Truck Type"] == basis]
        if division_choice != "All divisions":
            basis_view = basis_view[basis_view["Division"] == division_choice]

        if basis_view.empty:
            st.info("Nothing moved on that basis and division in this month.")
        else:
            cost_off, vol_off, cpc_off, dist_off, office_order = office_tables(basis_view)
            brand_cols = list(cost_off.columns)
            headers = ["Sales Division", "Sales Office"] + brand_cols
            headers_km = ["Sales Division", "Sales Office", "Distance"] + brand_cols

            def office_rows(frame, decimals=0, extra=None):
                out = []
                for key in office_order:
                    values = [fmt_num(frame.loc[key, b], decimals) for b in brand_cols]
                    if extra is not None:
                        values = [fmt_num(extra.loc[key])] + values
                    out.append([key[0], key[1]] + values)
                return out

            total_cost = cost_off.sum()
            total_vol = vol_off.sum()
            total_cpc = total_cost / total_vol.replace(0, np.nan)

            _cost_html = table_block(
                "Total Cost (ETB)",
                grid_html(
                    headers,
                    office_rows(cost_off),
                    ["Total", ""] + [fmt_num(v) for v in total_cost],
                ),
            )
            _vol_html = table_block(
                "Total Moved Crates",
                grid_html(
                    headers,
                    office_rows(vol_off),
                    ["Total", ""] + [fmt_num(v) for v in total_vol],
                ),
            )
            _cpc_html = table_block(
                "Cost per Crate (ETB)",
                grid_html(
                    headers_km,
                    office_rows(cpc_off, decimals=1, extra=dist_off),
                    ["Total", "", ""] + [fmt_num(v, 1) for v in total_cpc],
                ),
            )

            # Grouped into one card, the way "Month at a Glance" is, so the
            # section reads as a single block instead of loose gold bars.
            st.markdown(
                '<div class="sum-card">'
                f'<div class="sum-card-title">Cost per Crate Analysis — {html.escape(str(period_label))}</div>'
                f'<div class="sum-glance"><div>{_cost_html}</div><div>{_vol_html}</div></div>'
                f'{_cpc_html}'
                "</div>",
                unsafe_allow_html=True,
            )
