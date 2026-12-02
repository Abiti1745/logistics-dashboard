import streamlit as st
# Tables are read like a spreadsheet: the header row and the first column stay
# put while the rest of the table scrolls, so a wide brand grid or a long list
# of divisions no longer takes its labels off screen. Injected after every other
# part so these rules win over the ones app_part_02.py writes.
TABLE_LOCK_STYLE = """
<style>
/* Tables taller or wider than the screen scroll inside their own box instead
   of squeezing or pushing the page. */
.sum-scroll {width: 100%; max-height: 70vh; overflow: auto;
             -webkit-overflow-scrolling: touch;}
/* Locked rows: the whole header block, including both levels of a grouped
   header, stays at the top while the body scrolls underneath it. */
.sum-table thead {position: sticky; top: 0; z-index: 3;}
/* Locked column: the first column (Division, Sales Division or Metric) stays
   at the left while the numbers scroll sideways. */
.sum-table td:first-child, .sum-table th:first-child {position: sticky; left: 0;
                                                     z-index: 2;}
.sum-table thead th:first-child {z-index: 4;}
.sum-table td:first-child {box-shadow: 1px 0 0 #c9d6dc;}
</style>
"""
st.markdown(TABLE_LOCK_STYLE, unsafe_allow_html=True)
