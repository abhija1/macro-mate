import streamlit as st
from core.config import MAX_UNDO

DEFAULTS = {
    "df": None,
    "df_original": None,
    "file_name": None,
    "undo_stack": [],
    "log": [],
    "pending": None,
    "pending_preview": None,
    "pending_diff": None,
    "error": None,
}


def init_state():
    for k, v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = list(v) if isinstance(v, list) else v


def commit(new_df, plan, diff):
    st.session_state.undo_stack.append((st.session_state.df.copy(), plan.operation_label))
    if len(st.session_state.undo_stack) > MAX_UNDO:
        st.session_state.undo_stack.pop(0)
    st.session_state.df = new_df
    st.session_state.log.append({
        "label": plan.operation_label,
        "command": plan.understood_command,
        "pandas": plan.pandas_code,
        "vba": plan.vba_code,
        "explanation": plan.explanation,
        "risk": plan.risk,
        "diff": diff,
    })
    st.session_state.pending = None
    st.session_state.pending_preview = None
    st.session_state.pending_diff = None


def undo():
    if st.session_state.undo_stack:
        df, _ = st.session_state.undo_stack.pop()
        st.session_state.df = df
        if st.session_state.log:
            st.session_state.log.pop()


def reset_all():
    if st.session_state.df_original is not None:
        st.session_state.df = st.session_state.df_original.copy()
    st.session_state.undo_stack = []
    st.session_state.log = []
    st.session_state.pending = None