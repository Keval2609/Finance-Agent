import streamlit as st

from frontend import state


def sidebar():
    session = st.session_state
    with st.sidebar:
        st.subheader("Finance Agent", anchor=False)
        st.button("New research", width="stretch", on_click=state.select, disabled=session.pending)
        st.space("small")
        st.markdown("**Recent research**")
        if not session.history:
            st.caption("Reports appear here for this session.")
            return

        with st.container(key="history"):
            for i, entry in enumerate(session.history):
                title = " ".join(entry.question.split())
                title = title.replace("[", "(").replace("]", ")")
                if entry.ticker:
                    title = f"{entry.ticker} / {title}"
                st.button(
                    title[:65] + ("…" if len(title) > 65 else ""),
                    key=f"history_{i}", width="stretch", type="tertiary",
                    on_click=state.select, args=(entry.question, entry.ticker, entry),
                    disabled=session.pending,
                )
        st.divider()
        if session.confirm_clear:
            st.write("Remove all reports from this session?")
            yes, no = st.columns(2)
            yes.button("Remove all", on_click=state.clear)
            no.button("Cancel", on_click=_confirm, args=(False,))
        else:
            st.button("Clear history", type="tertiary", on_click=_confirm,
                      args=(True,), disabled=session.pending)


def _confirm(value):
    st.session_state.confirm_clear = value
