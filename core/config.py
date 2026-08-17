import os
import streamlit as st

APP_NAME = "MacroMate"
TAGLINE = "speak the change, ship the macro"

DEFAULT_MODEL = "gemini-flash-latest"
MODEL_CHOICES = ["gemini-flash-latest", "gemini-3-flash-preview", "gemini-2.5-flash"]

MAX_UNDO = 15
PREVIEW_ROWS = 250
SAMPLE_VALUES_IN_PROMPT = 5


def get_api_key() -> str | None:
    """Secrets first (Streamlit Cloud), env var second (local)."""
    try:
        key = st.secrets.get("GEMINI_API_KEY")
        if key:
            return key
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY")