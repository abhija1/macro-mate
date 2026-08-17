import pandas as pd
import streamlit as st

from core import config, state
from core.schema import health_metrics, null_profile

st.set_page_config(page_title=config.APP_NAME, page_icon="⌨️", layout="wide")
state.init_state()

# ── sidebar ──────────────────────────────────────────────
with st.sidebar:
    st.title(f"⌨️ {config.APP_NAME}")
    st.caption(config.TAGLINE)

    api_key = config.get_api_key()
    if api_key:
        st.success("Gemini key loaded")
    else:
        st.error("GEMINI_API_KEY missing")

    st.divider()
    up = st.file_uploader("Spreadsheet", type=["csv", "xlsx"])

    if up is not None and st.session_state.file_name != up.name:
        df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        st.session_state.df = df
        st.session_state.df_original = df.copy()
        st.session_state.file_name = up.name
        st.session_state.undo_stack = []
        st.session_state.log = []
        st.rerun()

    if st.session_state.df is not None:
        st.divider()
        st.caption(f"**{st.session_state.file_name}**")
        st.button("⟲ Reset sheet", use_container_width=True, on_click=state.reset_all)

# ── landing ──────────────────────────────────────────────
if st.session_state.df is None:
    st.title("Speak the change. Ship the macro.")
    st.markdown(
        "Upload a spreadsheet, describe the change out loud, and MacroMate compiles it "
        "into audited pandas **and** an Excel VBA macro you can keep."
    )
    st.info("Upload a CSV or XLSX from the sidebar to begin. "
            "Try `assets/sample_sales.csv` from the repo.")
    st.stop()

df = st.session_state.df
m = health_metrics(df)
base = health_metrics(st.session_state.df_original)

# ── KPI strip ────────────────────────────────────────────
k1, k2, k3, k4 = st.columns(4)
k1.metric("Rows", f"{m['rows']:,}", delta=m["rows"] - base["rows"])
k2.metric("Columns", m["cols"], delta=m["cols"] - base["cols"])
k3.metric("Missing cells", f"{m['nulls']:,}",
          delta=m["nulls"] - base["nulls"], delta_color="inverse")
k4.metric("Steps applied", len(st.session_state.log))

tab_work, tab_health = st.tabs(["🎙 Workbench", "🩺 Data Health"])

with tab_work:
    st.info("Voice and AI compilation land tomorrow. Data layer is live.")
    st.caption("Current sheet")
    st.dataframe(df.head(config.PREVIEW_ROWS), use_container_width=True, height=420)

with tab_health:
    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader("Missing values by column")
        st.bar_chart(null_profile(df), height=280)
    with c2:
        st.subheader("Snapshot")
        st.metric("Duplicate rows", m["duplicates"])
        st.metric("Missing %", f"{m['null_pct']}%")
        st.metric("Memory", f"{m['memory_kb']} KB")

    st.subheader("Column types")
    st.dataframe(
        pd.DataFrame({
            "column": df.columns.astype(str),
            "dtype": [str(t) for t in df.dtypes],
            "nulls": df.isna().sum().values,
            "unique": [df[c].nunique() for c in df.columns],
        }),
        use_container_width=True, hide_index=True,
    )