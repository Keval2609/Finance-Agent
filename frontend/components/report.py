from html import escape

import streamlit as st
from markdown_it import MarkdownIt

from frontend.components.evidence import evidence
from frontend.state import Entry

# Only the renderer creates markup. Disable embedded images and external links.
MARKDOWN = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable("table")
MARKDOWN.disable(["image", "link", "autolink"])


def show_report(entry: Entry):
    report = entry.report
    symbols = dict.fromkeys(row.ticker for row in report.data_timestamps)
    st.html(f'<h2 class="query">{escape(entry.question)}</h2>')
    requested = f"Requested ticker: {entry.ticker}    " if entry.ticker else ""
    st.text(requested + "Tickers in sources: " + (", ".join(symbols) or "None"))
    if report.status == "insufficient_data":
        st.warning("Available market data is incomplete.")
    for warning in report.warnings:
        st.html(f'<p class="notice">{escape(warning)}</p>')

    st.html(f'<article class="research">{MARKDOWN.render(report.answer)}</article>')
    st.divider()
    evidence(report)
    with st.expander("Request details"):
        st.text(f"Status: {report.status}")
        st.text(f"Request ID: {entry.request_id or 'Unavailable'}")
