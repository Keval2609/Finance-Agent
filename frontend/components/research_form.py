import streamlit as st

from frontend import state

EXAMPLES = [
    ("What is the 52-week high and low of Infosys?", "INFY.NS"),
    ("Compare INFY.NS and TCS.NS by market capitalization.", ""),
    ("Summarize the latest company news for RELIANCE.NS.", "RELIANCE.NS"),
]


def research_form():
    busy = st.session_state.pending
    with st.form("research", border=False):
        question, symbol, action = st.columns([5, 1.65, 1.45], vertical_alignment="bottom")
        question.text_input("Research question", key="question", disabled=busy,
                            placeholder="Ask about a company or compare tickers")
        symbol.text_input("Ticker (optional)", key="ticker", disabled=busy,
                          placeholder="INFY.NS", max_chars=32)
        with action:
            st.form_submit_button("Run research", type="primary", width="stretch",
                                  disabled=busy, on_click=state.submit)
    st.caption("For comparisons, include all tickers in the question and leave the ticker field blank.")


def examples():
    st.subheader("Example questions", anchor=False)
    with st.container(key="examples"):
        for question, ticker in EXAMPLES:
            st.button(question, type="tertiary", width="stretch",
                      on_click=state.select, args=(question, ticker))
