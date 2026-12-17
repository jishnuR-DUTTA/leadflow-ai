from html import escape
from uuid import uuid4

import streamlit as st

from dashboard.formatting import now, stamp
from dashboard.ui import badges, choose, process


def run(api):
    lead = choose(api.rows("/leads"), "thread_customer")
    key = lead["id"]
    path = "/leads/" + key
    history = api.request(path + "/activities", expected=list)
    events = [r["event"] for r in history if r.get("event")]
    threads = list(
        dict.fromkeys((e["source"], e["conversation_id"]) for e in reversed(events))
    )
    if not threads:
        st.info("No captured conversations for this lead.")
        return
    channel, conversation = st.selectbox(
        "Conversation", threads, format_func=lambda x: " · ".join(x), key="thread" + key
    )
    actions = api.request(path + "/actions", expected=list)
    account = lead.get("automation") or {}
    badges(
        lead.get("classification"),
        lead.get("status"),
        "Automation paused" if account.get("takeover") else None,
    )
    st.caption(
        f"Score · {lead.get('score') if lead.get('score') is not None else '—'}   /   {channel}   /   Times in UTC"
    )
    bubbles = [
        (e["timestamp"], "Customer · received", e["message"], False)
        for e in events
        if (e["source"], e["conversation_id"]) == (channel, conversation)
    ]
    for r in actions:
        if (r["source"], r["conversation_id"]) == (channel, conversation) and r.get(
            "message"
        ):
            bubbles.append(
                (
                    r.get("completed_at") or r["created_at"],
                    "Simulation · " + r["status"],
                    r["message"],
                    True,
                )
            )
    for timestamp, who, text, out in sorted(bubbles):
        style = "chat out" if out else "chat"
        st.html(
            f'<div class="{style}"><small>{escape(who)} · {stamp(timestamp)}</small>{escape(text)}</div>'
        )
    st.caption(
        "Simulate an inbound reply only. It may use Gemini quota and will be saved to the CRM."
    )
    options = {
        "Custom": "",
        "Clarification": "Budget INR 80000. Launch in 20 days.",
        "Request a person": "Please connect me to a human.",
        "Opt out": "Please stop contacting me.",
    }
    if (account.get("channel"), account.get("conversation_id")) == (
        channel,
        conversation,
    ):
        if account.get("stage") == "awaiting_selection":
            for i, slot in enumerate(account["slots"], 1):
                options[f"Slot {i} · {stamp(slot)} UTC"] = f"Slot {i}"
        if account.get("stage") == "booked":
            options.update(
                {
                    "Cancel simulated booking": "cancel booking",
                    "Reschedule simulated booking": "reschedule",
                }
            )
    choice = st.selectbox("Reply example", list(options), key="sample" + conversation)
    with st.form("reply" + conversation + choice, clear_on_submit=True):
        text = st.text_area("Synthetic customer reply", options[choice], max_chars=4000)
        confirmed = st.checkbox("Confirm this simulated customer request")
        send = st.form_submit_button("Submit reply", type="primary")
    if send:
        if not text.strip() or not confirmed:
            st.warning("Enter a message and confirm the request.")
        else:
            body = {
                "source": channel,
                "conversation_id": conversation,
                "event_id": "p8-" + uuid4().hex,
                "message": text,
                "timestamp": now(),
            }
            result = api.post(path + "/reply", body)
            st.session_state.notice = "Reply outcome · " + result["outcome"]
            st.rerun()
    process(api, key)
