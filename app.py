import pandas as pd
import streamlit as st

from core import config, state, prompts, exporter
from core.schema import health_metrics, null_profile, schema_block
from core.llm import generate_plan
from core.executor import run_transform, diff_report, UnsafeCodeError

st.set_page_config(page_title=config.APP_NAME, page_icon="⌨️", layout="wide")
state.init_state()

RISK_COLOR = {"low": "🟢", "medium": "🟡", "high": "🔴"}

# ── sidebar ──────────────────────────────────────────────
with st.sidebar:
    st.title(f"⌨️ {config.APP_NAME}")
    st.caption(config.TAGLINE)

    api_key = config.get_api_key()
    if api_key:
        st.success("Gemini key loaded")
    else:
        st.error("GEMINI_API_KEY missing")

    model = st.selectbox("Model", config.MODEL_CHOICES, index=0)
    temp = st.slider("Determinism", 0.0, 1.0, 0.15, 0.05,
                     help="Lower = more repeatable code generation")

    st.divider()
    up = st.file_uploader("Spreadsheet", type=["csv", "xlsx"])

    if up is not None and st.session_state.file_name != up.name:
        _df = pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up)
        st.session_state.df = _df
        st.session_state.df_original = _df.copy()
        st.session_state.file_name = up.name
        st.session_state.undo_stack = []
        st.session_state.log = []
        st.session_state.pending = None
        st.session_state.pending_preview = None
        st.session_state.error = None
        st.rerun()

    if st.session_state.df is not None:
        st.divider()
        st.caption(f"**{st.session_state.file_name}**")

        c1, c2 = st.columns(2)
        c1.button("↩ Undo", use_container_width=True,
                  disabled=not st.session_state.undo_stack, on_click=state.undo)
        c2.button("⟲ Reset", use_container_width=True, on_click=state.reset_all)

        if st.session_state.log:
            st.caption("Macro steps")
            for i, s in enumerate(st.session_state.log, 1):
                st.write(f"{RISK_COLOR.get(s['risk'], '⚪')} `{i}` {s['label']}")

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

tab_work, tab_health, tab_vault = st.tabs(
    ["🎙 Workbench", "🩺 Data Health", "📦 Macro Vault"]
)

# ── workbench ────────────────────────────────────────────
with tab_work:
    with st.form("command_form"):
        st.subheader("Give the instruction")
        cmd = st.text_area(
            "Type it",
            placeholder="e.g. remove duplicate rows, normalise the status column to "
                        "title case, then add a margin column",
            height=90,
        )
        audio = st.audio_input("…or say it")
        go = st.form_submit_button("⚡ Compile", type="primary",
                                   use_container_width=True)

    if go:
        audio_bytes = audio.getvalue() if audio is not None else None
        if not api_key:
            st.error("No API key configured.")
        elif not cmd.strip() and audio_bytes is None:
            st.warning("Type an instruction or record one.")
        else:
            ctx = prompts.build_context(
                cmd, schema_block(df),
                [s["label"] for s in st.session_state.log],
                has_audio=audio_bytes is not None,
            )
            with st.spinner("Transcribing and compiling…" if audio_bytes
                            else "Compiling…"):
                try:
                    plan = generate_plan(api_key, model, prompts.SYSTEM_PROMPT,
                                         ctx, audio_bytes, temp)
                    st.session_state.pending = plan
                    st.session_state.error = None
                    st.session_state.pending_preview = None
                    st.session_state.pending_diff = None
                    if not plan.clarification_needed:
                        prev = run_transform(df, plan.pandas_code)
                        st.session_state.pending_preview = prev
                        st.session_state.pending_diff = diff_report(df, prev)
                except UnsafeCodeError as e:
                    st.session_state.error = f"Security gate blocked this code — {e}"
                except RuntimeError as e:
                    st.session_state.error = f"Execution failed — {e}"
                except Exception as e:
                    st.session_state.error = f"{type(e).__name__}: {e}"

    if st.session_state.error:
        st.error(st.session_state.error)

    plan = st.session_state.pending
    if plan is not None:
        st.divider()
        st.caption("Heard")
        st.markdown(f"> {plan.understood_command}")

        if plan.clarification_needed:
            st.warning(f"**Need one clarification:** {plan.clarification_question}")

        elif st.session_state.pending_preview is not None:
            d = st.session_state.pending_diff
            st.markdown(
                f"{RISK_COLOR.get(plan.risk, '⚪')} **{plan.operation_label}** "
                f"· risk `{plan.risk}` "
                f"· touches `{', '.join(plan.columns_touched) or '—'}`"
            )
            st.info(plan.explanation)

            a, b = st.columns(2)
            with a:
                st.caption(f"Before — {d['rows_before']:,} × {d['cols_before']}")
                st.dataframe(df.head(config.PREVIEW_ROWS),
                             use_container_width=True, height=320)
            with b:
                st.caption(f"After — {d['rows_after']:,} × {d['cols_after']} · editable")
                st.data_editor(
                    st.session_state.pending_preview.head(config.PREVIEW_ROWS),
                    use_container_width=True, height=320, num_rows="dynamic",
                    key="preview_editor",
                )

            e1, e2, e3 = st.columns(3)
            e1.metric("Row change", f"{d['row_delta']:+,}")
            e2.metric("Column change", f"{d['col_delta']:+d}")
            e3.metric("Cells rewritten",
                      "n/a" if d["cells_changed"] is None else f"{d['cells_changed']:,}")

            with st.expander("Generated pandas"):
                st.code(plan.pandas_code, language="python")
            with st.expander("Equivalent Excel VBA"):
                st.code(plan.vba_code or "' no VBA equivalent", language="vbnet")

            ap, dis = st.columns([2, 1])
            if ap.button("✅ Apply to sheet", type="primary",
                         use_container_width=True):
                state.commit(st.session_state.pending_preview, plan,
                             st.session_state.pending_diff)
                st.rerun()
            if dis.button("✕ Discard", use_container_width=True):
                st.session_state.pending = None
                st.session_state.pending_preview = None
                st.rerun()

    st.divider()
    st.caption("Current sheet")
    st.dataframe(df.head(config.PREVIEW_ROWS), use_container_width=True, height=320)

# ── data health ──────────────────────────────────────────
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

# ── macro vault ──────────────────────────────────────────
with tab_vault:
    if not st.session_state.log:
        st.info(
            "Apply a step and your reusable macro starts building here. "
            "Every command you approve becomes a line in a downloadable "
            "Python script and Excel VBA module."
        )
    else:
        st.subheader(f"{len(st.session_state.log)}-step macro")
        st.caption(
            "This session compiled into artifacts you can run again on next "
            "month's file — no app required."
        )

        for i, s in enumerate(st.session_state.log, 1):
            with st.expander(f"{i}. {s['label']}  ·  {s['risk']} risk"):
                st.caption(f"Command: {s['command']}")
                st.write(s["explanation"])
                st.code(s["pandas"], language="python")

        st.divider()
        d1, d2, d3 = st.columns(3)

        d1.download_button(
            "⬇ Python script",
            exporter.build_python_script(st.session_state.file_name,
                                         st.session_state.log),
            "macromate_pipeline.py",
            mime="text/x-python",
            use_container_width=True,
        )
        d2.download_button(
            "⬇ VBA module",
            exporter.build_vba_module(st.session_state.log),
            "MacroMate.bas",
            mime="text/plain",
            use_container_width=True,
        )
        d3.download_button(
            "⬇ Cleaned XLSX",
            exporter.to_excel_bytes(df),
            "macromate_cleaned.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )