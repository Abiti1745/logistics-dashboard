h2.caption(f"Showing **{period_label}**. Changing the month updates every tab below.")
SHOW_MONTH_TRENDS = sel_month == "All periods"
sales_m = apply_month(sales, sel_month)
transfer_m = apply_month(transfer, sel_month)
combined_m = apply_month(combined, sel_month)
_TAB_LABELS = [
    "Summary",
    "Cost per Crate Analysis",
    "Sales",
    "Transfers",
    "Total",
]
if IS_ADMIN:
    _TAB_LABELS.append("Validation")
_tabs = st.tabs(_TAB_LABELS)
tab_summary, tab_cpc, tab_sales, tab_transfer, tab_total = _tabs[:5]
tab_validation = _tabs[5] if IS_ADMIN and len(_tabs) > 5 else None
with tab_sales:
    f_sales = tab_filters(sales_m, "ds", "Sales Division")
    kpi_row(f_sales)
    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("Total Cost by Sales Division")
        cost_by_div = f_sales.groupby("Division", as_index=False)["Total Cost"].sum().sort_values("Total Cost", ascending=False)
        fig_cost_div = px.bar(cost_by_div, x="Division", y="Total Cost", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_cost_div, value_title="Total Cost (ETB)"), use_container_width=True)

    with right:
        st.subheader("Own Truck vs Third Party Cost")
        cost_split = pd.DataFrame({
            "Cost Type": ["Own Truck", "Third Party"],
            "Amount": [f_sales["Own Cost"].sum(), f_sales["Third Party Cost"].sum()]
        })
        st.plotly_chart(
            tidy_pie(px.pie(cost_split, names="Cost Type", values="Amount", hole=0.45)),
            use_container_width=True,
        )

    def _sales_volume_by_month():
        st.subheader("Volume (Crt) by Month")
        vol_by_month = f_sales.groupby("Month", as_index=False)["Vol in Crt"].sum().sort_values("Month")
        vol_by_month["Month Label"] = vol_by_month["Month"].dt.strftime(MONTH_FMT)
        fig_vol = px.line(vol_by_month, x="Month Label", y="Vol in Crt", markers=True,
                          color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_vol, value_title="Crates"), use_container_width=True)

    def _sales_cpc_by_truck():
        st.subheader("Avg Cost per Crate by Truck Type")
        cpc_by_truck = blended_rate(f_sales, "Truck Type")
        fig_cpc_truck = px.bar(cpc_by_truck, x="Truck Type", y="Cost per Crate",
                               color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_cpc_truck, value_title="ETB per Crate"), use_container_width=True)

    def _sales_cpc_by_month():
        st.subheader("Cost per Crate by Month")
        cpc_trend = blend_by_month(f_sales)
        fig_cpc_trend = px.line(cpc_trend, x="Month Label", y="Cost per Crate", markers=True,
                                color_discrete_sequence=[CHART_AMBER])
        st.plotly_chart(tidy_chart(fig_cpc_trend, value_title="ETB per Crate"), use_container_width=True)

    def _sales_km_by_division():
        st.subheader("Cost per Km by Division")
        per_km = blended_rate(f_sales, "Division").sort_values("Cost per Km", ascending=False)
        fig_km = px.bar(per_km, x="Division", y="Cost per Km", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_km, value_title="ETB per Km"), use_container_width=True)

    if SHOW_MONTH_TRENDS:
        chart_rows([_sales_volume_by_month, _sales_cpc_by_truck])
        chart_rows([_sales_cpc_by_month, _sales_km_by_division])
    else:
        chart_rows([_sales_cpc_by_truck])
        chart_rows([_sales_km_by_division])

    st.subheader("Top 10 Districts by Total Cost")
    top_districts = (
        f_sales.groupby("District Name", as_index=False)["Total Cost"]
        .sum().sort_values("Total Cost", ascending=False).head(10)
    )
    fig5 = px.bar(top_districts, x="Total Cost", y="District Name", orientation="h",
                  color_discrete_sequence=[CHART_NAVY])
    fig5.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(tidy_chart(fig5, value_title="Total Cost (ETB)", horizontal=True), use_container_width=True)

    st.download_button(
        "Download delivery-level data (CSV)",
        csv_bytes(f_sales[[
            "Delivery Date", "Month", "Period No", "Division", "District Name", "Brand", "Truck Type",
            "Vol in Crt", "Distance Traveled", "Own Cost", "Third Party Cost",
            "Total Cost", "Cost per Crate"
        ]]),
        file_name=f"sales_deliveries_{period_label.replace(' ', '_')}.csv",
        mime="text/csv",
        key="dl_sales_records",
    )
with tab_transfer:
    f_transfer = tab_filters(transfer_m, "tr")
    kpi_row(f_transfer)
    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("Total Cost by Division")
        t_cost_by_div = f_transfer.groupby("Division", as_index=False)["Total Cost"].sum().sort_values("Total Cost", ascending=False)
        fig_t_cost_div = px.bar(t_cost_by_div, x="Division", y="Total Cost", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_t_cost_div, value_title="Total Cost (ETB)"), use_container_width=True)

    with right:
        st.subheader("Own Truck vs Third Party Cost")
        t_cost_split = pd.DataFrame({
            "Cost Type": ["Own Truck", "Third Party"],
            "Amount": [f_transfer["Own Truck Cost"].sum(), f_transfer["Third Party Cost"].sum()]
        })
        st.plotly_chart(
            tidy_pie(px.pie(t_cost_split, names="Cost Type", values="Amount", hole=0.45)),
            use_container_width=True,
        )

    def _transfer_volume_by_month():
        st.subheader("Volume (Crt) by Month")
        t_vol_by_month = f_transfer.groupby("Month", as_index=False)["Vol in Crt"].sum().sort_values("Month")
        t_vol_by_month["Month Label"] = t_vol_by_month["Month"].dt.strftime(MONTH_FMT)
        fig_t_vol = px.line(t_vol_by_month, x="Month Label", y="Vol in Crt", markers=True,
                            color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_t_vol, value_title="Crates"), use_container_width=True)

    def _transfer_cpc_by_truck():
        st.subheader("Avg Cost per Crate by Truck Type")
        t_cpc_by_truck = blended_rate(f_transfer, "Truck Type")
        fig_t_cpc_truck = px.bar(t_cpc_by_truck, x="Truck Type", y="Cost per Crate",
                                 color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_t_cpc_truck, value_title="ETB per Crate"), use_container_width=True)

    def _transfer_cpc_by_month():
        st.subheader("Cost per Crate by Month")
        t_cpc_trend = blend_by_month(f_transfer)
        fig_t_cpc_trend = px.line(t_cpc_trend, x="Month Label", y="Cost per Crate", markers=True,
                                  color_discrete_sequence=[CHART_AMBER])
        st.plotly_chart(tidy_chart(fig_t_cpc_trend, value_title="ETB per Crate"), use_container_width=True)

    def _transfer_km_by_division():
        st.subheader("Cost per Km by Division")
        t_per_km = blended_rate(f_transfer, "Division").sort_values("Cost per Km", ascending=False)
        fig_t_km = px.bar(t_per_km, x="Division", y="Cost per Km", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_t_km, value_title="ETB per Km"), use_container_width=True)

    if SHOW_MONTH_TRENDS:
        chart_rows([_transfer_volume_by_month, _transfer_cpc_by_truck])
        chart_rows([_transfer_cpc_by_month, _transfer_km_by_division])
    else:
        chart_rows([_transfer_cpc_by_truck])
        chart_rows([_transfer_km_by_division])

    st.subheader("Cost by Issuing -> Receiving Plant")
    plant_flow = (
        f_transfer.groupby(["Issuing Plant", "Receiving Plant"], as_index=False)["Total Cost"]
        .sum().sort_values("Total Cost", ascending=False).head(10)
    )
    plant_flow["Route"] = plant_flow["Issuing Plant"] + " -> " + plant_flow["Receiving Plant"]
    fig_route = px.bar(plant_flow, x="Total Cost", y="Route", orientation="h",
                       color_discrete_sequence=[CHART_NAVY])
    fig_route.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(tidy_chart(fig_route, value_title="Total Cost (ETB)", horizontal=True), use_container_width=True)

    st.download_button(
        "Download transfer-level data (CSV)",
        csv_bytes(f_transfer[[
            "Posting Date (GI)", "Month", "Period No", "Division", "District", "Brand", "Truck Type",
            "Vol in Crt", "Distance Traveled", "Own Truck Cost", "Third Party Cost",
            "Total Cost", "Cost per Crate"
        ]]),
        file_name=f"plant_transfers_{period_label.replace(' ', '_')}.csv",
        mime="text/csv",
        key="dl_transfer_records",
    )
with tab_total:
    f_combined = tab_filters(combined_m, "tot")
    kpi_row(f_combined)
    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("Total Cost by Division (Sales + Transfer)")
        c_cost_by_div = f_combined.groupby("Division", as_index=False)["Total Cost"].sum().sort_values("Total Cost", ascending=False)
        fig_c_cost_div = px.bar(c_cost_by_div, x="Division", y="Total Cost", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_c_cost_div, value_title="Total Cost (ETB)"), use_container_width=True)

    with right:
        st.subheader("Own Truck vs Third Party Cost")
        c_cost_split = pd.DataFrame({
            "Cost Type": ["Own Truck", "Third Party"],
            "Amount": [f_combined["Own Truck Cost"].sum(), f_combined["Third Party Cost"].sum()]
        })
        st.plotly_chart(
            tidy_pie(px.pie(c_cost_split, names="Cost Type", values="Amount", hole=0.45)),
            use_container_width=True,
        )

    def _total_cpc_by_month():
        st.subheader("Cost per Crate by Month")
        c_cpc_trend = blend_by_month(f_combined)
        fig_c_cpc_trend = px.line(c_cpc_trend, x="Month Label", y="Cost per Crate", markers=True,
                                  color_discrete_sequence=[CHART_AMBER])
        st.plotly_chart(tidy_chart(fig_c_cpc_trend, value_title="ETB per Crate"), use_container_width=True)

    def _total_km_by_division():
        st.subheader("Cost per Km by Division")
        c_per_km = blended_rate(f_combined, "Division").sort_values("Cost per Km", ascending=False)
        fig_c_km = px.bar(c_per_km, x="Division", y="Cost per Km", color_discrete_sequence=[CHART_NAVY])
        st.plotly_chart(tidy_chart(fig_c_km, value_title="ETB per Km"), use_container_width=True)

    if SHOW_MONTH_TRENDS:
        chart_rows([_total_cpc_by_month, _total_km_by_division])
    else:
        chart_rows([_total_km_by_division])

    c_cost_by_brand = (
        f_combined.groupby("Brand", as_index=False)
        .agg(**{"Total Cost": ("Total Cost", "sum"), "Volume Sold": ("Vol in Crt", "sum")})
        .sort_values("Total Cost", ascending=False)
    )
    st.subheader("Total Cost by Brand")
    st.plotly_chart(
        tidy_chart(cost_bar_with_volume(c_cost_by_brand, "Brand"), value_title="Total Cost (ETB)", horizontal=True),
        use_container_width=True,
    )

    st.divider()

    district_divisions = sorted(f_combined["Division"].dropna().unique())
    if district_divisions:
        sel_district_division = st.selectbox("Select Division", district_divisions, key="tot_district_division")
        district_costs = (
            f_combined[f_combined["Division"] == sel_district_division]
            .groupby("District", as_index=False)
            .agg(**{"Total Cost": ("Total Cost", "sum"), "Volume Sold": ("Vol in Crt", "sum")})
            .sort_values("Total Cost", ascending=False)
        )
        st.subheader("Districts by Total Cost")
        st.plotly_chart(
            tidy_chart(cost_bar_with_volume(district_costs, "District"), value_title="Total Cost (ETB)", horizontal=True),
            use_container_width=True,
        )
    else:
        st.info("No data available for the current filter selection.")

    st.download_button(
        "Download combined data (CSV)",
        csv_bytes(f_combined[f_combined["Total Cost"] > 0][[
            "Source", "Month", "Period No", "Division", "District", "Brand", "Truck Type",
            "Vol in Crt", "Distance Traveled", "Own Truck Cost", "Third Party Cost",
            "Total Cost", "Cost per Crate"
        ]]),
        file_name=f"combined_logistics_{period_label.replace(' ', '_')}.csv",
        mime="text/csv",
        key="dl_combined_records",
    )
