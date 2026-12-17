"""Start from the repository root with python -m streamlit run dashboard/main.py."""

import streamlit as st
from pydantic import ValidationError

from dashboard.auth import authorize, lock
from dashboard.client import APIError, Client
from dashboard.config import Config
from dashboard.ui import CSS
from dashboard.views import (
    bookings,
    conversations,
    evaluation,
    leads,
    operations,
    overview,
    simulator,
)

PAGES = {
    "Overview": ("space_dashboard", overview.run),
    "Lead CRM": ("group", leads.run),
    "Conversations": ("forum", conversations.run),
    "Consultations": ("calendar_month", bookings.run),
    "Human review": ("support_agent", operations.reviews),
    "Simulator": ("science", simulator.run),
    "Monitoring": ("monitor_heart", operations.monitor),
    "Evaluation": ("query_stats", evaluation.run),
}


def main():
    st.set_page_config(
        page_title="LeadFlow AI · CRM", page_icon=":material/hub:", layout="wide"
    )
    st.html(CSS)
    state = st.session_state
    try:
        cfg = Config()
    except ValidationError:
        st.error("Check the dashboard server configuration and loopback API URL.")
        return
    api = Client(cfg, state.setdefault("reads", {}))
    try:
        authorize(api)
        state.setdefault("page", "Overview")
        with st.sidebar:
            st.html(
                '<div class="brand"><div class="mark"><i></i><i></i><i></i></div><div>LeadFlow <b>AI</b></div></div>'
            )
            for name, (icon, _) in PAGES.items():
                if name in ("Overview", "Simulator"):
                    st.html(
                        '<div class="eyebrow">'
                        + ("WORKSPACE" if name == "Overview" else "TOOLS")
                        + "</div>"
                    )
                if st.button(
                    name,
                    icon=f":material/{icon}:",
                    type="primary" if name == state.page else "tertiary",
                    width="stretch",
                ):
                    state.page = name
                    st.rerun()
            st.divider()
            st.caption("LOCAL WORKSPACE  /  UTC")
            st.caption("Simulated delivery & bookings")
            if st.button("Lock workspace", icon=":material/lock:"):
                lock()
                st.rerun()
        left, right = st.columns([5, 1], vertical_alignment="center")
        left.title(state.page)
        if right.button("Refresh", icon=":material/refresh:", width="stretch"):
            api.clear()
        if message := state.pop("notice", None):
            st.success(message)
        with st.spinner("Reading CRM…"):
            PAGES[state.page][1](api)
    except APIError as exc:
        if exc.status == 401:
            lock()
        st.error(str(exc))
    except (KeyError, TypeError, ValueError, AttributeError):
        st.error("Incomplete response. Refresh and check the API version.")


main()
