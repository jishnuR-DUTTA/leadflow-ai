import streamlit as st

from dashboard.scenarios import SCENARIOS, draft, send_once
from dashboard.ui import action_table, assessment, process


def run(api):
    st.warning(
        "Synthetic data only. Submissions may use Gemini quota and persist in Supabase. All outbound actions are simulated."
    )
    a, b, c = st.columns([2, 1.5, 1], vertical_alignment="bottom")
    scenario = a.selectbox("Scenario", list(SCENARIOS))
    source = b.radio("Channel", ["website", "instagram"], horizontal=True)
    state = st.session_state
    cross = scenario == "Cross-channel identity"
    if c.button("New draft", icon=":material/add:", width="stretch"):
        state.pop("draft", None)
        state.pop("pair", None)
    if cross:
        st.caption(
            "Submit on one channel, switch the channel and submit again. The two drafts share the same synthetic email."
        )
    if "draft" not in state or state.get("combo") != (scenario, source):
        state.combo = (scenario, source)
        state.draft = draft(scenario, source, state.get("pair") if cross else None)
        if cross:
            state.pair = state.draft["email"]
    data = state.draft
    key = data.get("submission_id") or data["event_id"]
    path = "/webhooks/" + source
    prior = state.get("last_request")
    used = bool(
        prior and key in [prior[1].get("submission_id"), prior[1].get("event_id")]
    )
    with st.form("input" + key, border=True):
        values = {}
        left, right = st.columns(2)
        fields = (
            [
                "submission_id",
                "name",
                "company",
                "location",
                "budget",
                "currency",
                "timeline",
            ]
            if source == "website"
            else ["event_id", "sender_id", "username"]
        )
        for i, field in enumerate(fields + ["email", "phone", "timestamp"]):
            value = (
                (left if i % 2 == 0 else right)
                .text_input(
                    field.replace("_", " ").title().replace(" Id", " ID"),
                    str(data.get(field) or ""),
                    key=f"{key}-{field}",
                )
                .strip()
            )
            if value:
                values[field] = value
        if source == "instagram":
            values["event_type"] = st.selectbox(
                "Event type", ["dm", "comment", "lead_form"]
            )
        consent = st.radio(
            "Consent", ["Unspecified", "Granted", "Withdrawn"], horizontal=True
        )
        if consent != "Unspecified":
            values["consent"] = consent == "Granted"
        values["message"] = st.text_area(
            "Customer message", data["message"], max_chars=4000, key="message" + key
        )
        submit = st.form_submit_button(
            "Submit enquiry",
            type="primary",
            disabled=used or state.get("submitted") == key,
        )
    if submit:
        state.submitted = key
        with st.spinner("Capturing and qualifying the enquiry…"):
            send_once(api, state, path, values)
        st.rerun()
    if state.get("last_request") and st.button(
        "Replay last exact webhook", icon=":material/replay:"
    ):
        send_once(api, state, None, None, True)
        st.rerun()
    if result := state.get("receipt"):
        st.subheader("Last webhook result")
        st.json(result, expanded=True)
        if result.get("replay"):
            st.info("Duplicate event recognized. No new enquiry was submitted.")
        lead_id = result.get("lead_id")
        if not lead_id:
            st.info("Review or recovery required. Inspect the backend outcome above.")
            return
        state.active = lead_id
        lead = api.request("/leads/" + lead_id)
        if len(lead.get("source_history", [])) > 1:
            st.success("Shared identity confirmed across channels.")
        if result.get("qualification_pending"):
            st.info(
                "The original response reported pending work. Refresh to inspect current CRM state."
            )
        assessment(lead)
        st.subheader("Persisted actions")
        action_table(api.request(f"/leads/{lead_id}/actions", expected=list))
        process(api, lead_id)
