from __future__ import annotations

import streamlit as st
from google import genai
from google.genai import types
from pydantic import BaseModel, Field


class MacroPlan(BaseModel):
    understood_command: str = Field(description="Transcript or restatement of the instruction")
    operation_label: str = Field(description="Under 6 words, for the history log")
    clarification_needed: bool
    clarification_question: str = ""
    pandas_code: str = ""
    vba_code: str = ""
    explanation: str = ""
    columns_touched: list[str] = []
    risk: str = "low"


@st.cache_resource(show_spinner=False)
def _client(api_key: str):
    return genai.Client(api_key=api_key)


def generate_plan(api_key: str, model: str, system_prompt: str, context: str,
                  audio_bytes: bytes | None = None,
                  temperature: float = 0.15) -> MacroPlan:
    client = _client(api_key)

    parts = [types.Part.from_text(text=context)]
    if audio_bytes:
        parts.append(types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"))

    resp = client.models.generate_content(
        model=model,
        contents=[types.Content(role="user", parts=parts)],
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=MacroPlan,
        ),
    )

    if getattr(resp, "parsed", None) is not None:
        return resp.parsed
    return MacroPlan.model_validate_json(resp.text)