"""Run with python -m streamlit run frontend/main.py from the project root."""

from pathlib import Path

import streamlit as st

from frontend import api_client, state
from frontend.components.report import show_report
from frontend.components.research_form import examples, research_form
from frontend.components.sidebar import sidebar

st.set_page_config(page_title="Equity research | Finance Agent", layout="wide")
st.html(Path(__file__).parent / "assets" / "styles.css")
state.initialize()
session = st.session_state
sidebar()
st.title("Equity research", anchor=False)
research_form()
st.divider()

if session.pending:
    with st.spinner("Running research…"):
        try:
            result, request_id = api_client.research(session.question, session.ticker)
            state.save(state.Entry(session.question, session.ticker, result, request_id))
        except api_client.ResearchFailure as error:
            session.failure = (str(error), error.request_id)
        finally:
            session.pending = False
    st.rerun()
elif session.failure:
    message, reference = session.failure
    st.error(message)
    if reference:
        st.text(f"Request ID  {reference}")
    if session.question:
        retry, check = st.columns([1, 5])
        retry.button("Retry", on_click=state.submit)
        if check.button("Check connection", type="tertiary"):
            st.text("API available" if api_client.available() else "API unavailable")
elif session.active:
    show_report(session.active)
else:
    examples()
