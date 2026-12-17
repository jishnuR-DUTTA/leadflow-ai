"""Local operator passphrase plus a real backend CRM authorization check."""

import hashlib
import secrets
import time

import streamlit as st


def lock():
    st.session_state.clear()


def authorize(api):
    cfg = api.cfg
    password = cfg.dashboard_password.get_secret_value()
    if len(password) < 12 or cfg.dashboard_password in (cfg.crm_key, cfg.webhook_key):
        st.warning(
            "Configure a separate LEADFLOW_DASHBOARD_PASSWORD of at least 12 characters on the server."
        )
        st.stop()
    signature = hashlib.sha256(
        repr(
            (
                cfg.api_url,
                password,
                cfg.crm_key.get_secret_value(),
                cfg.webhook_key.get_secret_value(),
            )
        ).encode()
    ).digest()
    state = st.session_state
    if (
        state.get("access") == signature
        and time.monotonic() - state.get("last_seen", 0) < 1800
    ):
        state.last_seen = time.monotonic()
        return
    if "access" in state:
        lock()
        st.rerun()
    with st.columns([1, 2, 1])[1]:
        st.write("")
        with st.container(border=True):
            st.subheader("LeadFlow AI")
            st.caption("Private operator workspace  /  Local access")
            with st.form("unlock", clear_on_submit=True):
                entry = st.text_input("Operator passphrase", type="password")
                go = st.form_submit_button(
                    "Open workspace", type="primary", width="stretch"
                )
            if go:
                if not secrets.compare_digest(entry.encode(), password.encode()):
                    time.sleep(0.5)
                    st.error("Access denied.")
                else:
                    api.clear()
                    api.request("/leads", params={"limit": 1}, expected=list)
                    state.access = signature
                    state.last_seen = time.monotonic()
                    st.rerun()
    st.stop()
