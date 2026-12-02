# Tables: freeze the header row and the first (label) column when a summary
# table scrolls. The stylesheet is injected once, on the last-loaded part, so
# it applies to every .sum-table the dashboard renders. Locking happens
# entirely in CSS -- there is no Python-side scrolling or extra layout work.
SUMMARY_LOCK_STYLE = """
<style>
/* A table wider or taller than the screen scrolls inside its own box instead
   of being squeezed or pushing the page, so its labels stay in view. */
.sum-scroll {width: 100%; max-height: 70vh; overflow: auto;
             -webkit-overflow-scrolling: touch;}
.sum-scroll .sum-table {margin: 0;}

/* Locked rows: the header row, both levels of a grouped header, stays at the
   top of the table when it is scrolled down. */
.sum-table thead {position: sticky; top: 0; z-index: 3;}

/* Locked column: the first column (Division, Sales Division or Sales Office) stays
   at the left when the table is scrolled sideways. */
.sum-table td:first-child, .sum-table th:first-child {position: sticky; left: 0;
                                                    z-index: 2;}
.sum-table thead th:first-child {z-index: 4;}

/* Hairline so the pinned label reads on top of a scrolled body. */
.sum-table td:first-child {box-shadow: 1px 0 0 #c9d6dc;}
</style>
"""
st.markdown(SUMMARY_LOCK_STYLE, unsafe_allow_html=True)
