"""Tab-local reports and callbacks for Streamlit widgets."""

from dataclasses import dataclass

import streamlit as st

from frontend.api_client import Report


@dataclass(frozen=True)
class Entry:
    question: str
    ticker: str
    report: Report
    request_id: str


def initialize():
    for key, default in {
        "history": [], "active": None, "failure": None, "pending": False,
        "confirm_clear": False, "question": "", "ticker": "",
    }.items():
        st.session_state.setdefault(key, default)


def select(question="", ticker="", entry=None):
    st.session_state.update(
        question=question, ticker=ticker, active=entry, failure=None, confirm_clear=False
    )


def clear():
    st.session_state.history = []
    select()


def submit():
    state = st.session_state
    if state.pending:
        return
    select(state.question.strip(), state.ticker.strip().upper())
    if not state.question:
        state.failure = ("Enter a research question.", "")
    else:
        state.pending = True


def save(entry: Entry):
    st.session_state.history = [entry, *st.session_state.history[:19]]
    st.session_state.active = entry
