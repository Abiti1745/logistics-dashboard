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
WORKBOOK_BYTES = None
if WORKBOOK_PATH is None and WORKBOOK_URL:
    try:
        from urllib.request import urlopen

        with urlopen(WORKBOOK_URL, timeout=120) as _resp:
            WORKBOOK_BYTES = _resp.read()
        if not WORKBOOK_BYTES or not WORKBOOK_BYTES.startswith(b"PK"):
            st.warning(
                "The downloaded workbook does not look like a valid .xlsx file. "
                "Check that WORKBOOK_URL points to a direct download link."
            )
            WORKBOOK_BYTES = None
    except Exception as _exc:
        st.warning(f"Could not download workbook from WORKBOOK_URL: {_exc}")
        WORKBOOK_BYTES = None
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
