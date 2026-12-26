from datetime import datetime, timezone

import streamlit as st

from frontend.api_client import Report


def format_time(value: datetime | None) -> str:
    if value is None:
        return "Observation time unavailable"
    if value.tzinfo is None:
        return value.strftime("%d %b %Y %H:%M:%S (zone unknown)")
    return value.astimezone(timezone.utc).strftime("%d %b %Y %H:%M:%S UTC")


def evidence(report: Report):
    st.subheader("Sources and data times", anchor=False)
    st.text(", ".join(report.sources) or "No supporting sources returned.")
    if report.data_timestamps:
        st.dataframe([
            {
                "Ticker": row.ticker,
                "Source": row.source,
                "Operation": row.tool.replace("_", " "),
                "Observed": format_time(row.observed_at),
                "Retrieved": format_time(row.retrieved_at),
            }
            for row in report.data_timestamps
        ], hide_index=True, width="stretch")
