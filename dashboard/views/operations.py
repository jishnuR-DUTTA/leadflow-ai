import streamlit as st

from dashboard.ui import action_table, badges, choose, table


def confirmed(api, label, path, body=None, *, eligible=True):
    with st.form("confirm" + path, clear_on_submit=True):
        ok = st.checkbox("I confirm · " + label, key="yes" + path)
        send = st.form_submit_button(label, disabled=not eligible)
    if send and not ok:
        st.warning("Confirm the operation before continuing.")
    if send and ok and eligible:
        receipt = api.post(path, body)
        st.session_state.notice = f"{label} · {receipt.get('status', 'accepted')}"
        st.rerun()


def reviews(api):
    area = st.radio("Queue", ["Open", "Resolved", "Lead controls"], horizontal=True)
    if area == "Lead controls":
        lead = choose(api.rows("/leads"), "control_lead")
    else:
        rows = api.rows("/reviews", 200, resolved=area == "Resolved")
        table(
            rows,
            [
                "priority",
                "reason",
                "classification",
                "confidence",
                "status",
                "owner",
                "created_at",
                "resolved_at",
                "lead_id",
                "id",
            ],
        )
        if not rows:
            return
        lookup = {r["id"]: r for r in rows}
        rid = st.selectbox(
            "Inspect review",
            list(lookup),
            format_func=lambda k: f"{lookup[k]['reason']} · {k[:8]}",
        )
        review = api.request("/reviews/" + rid)
        st.json(review)
        if area == "Open":
            owner = st.text_input("Assign to operator alias", "demo.operator")
            confirmed(
                api,
                "Assign review",
                f"/reviews/{rid}/assign",
                {"owner": owner},
                eligible=bool(owner.strip()),
            )
            notes = st.text_area("Resolution notes · omit sensitive data")
            st.caption(
                "Resolution keeps automation suspended. Release requires a separate permitted transition."
            )
            confirmed(
                api,
                "Resolve review",
                f"/reviews/{rid}/resolve",
                {"notes": notes},
                eligible=len(notes.strip()) >= 3,
            )
        if not review.get("lead_id"):
            st.info(
                "Identity conflict without a linked lead. Reconcile through the existing review procedure."
            )
            return
        lead = api.request("/leads/" + review["lead_id"])
    key = lead["id"]
    st.session_state.active = key
    auto = lead.get("automation") or {}
    st.subheader("Automation controls")
    st.code(key, language=None)
    paused = auto.get("takeover") or lead["status"] == "Handed Over"
    badges(
        lead["status"],
        "Human control · automation paused" if paused else None,
        "Opted out" if lead["opted_out"] else None,
    )
    actor = st.text_input("Operator alias", "demo.operator", key="actor" + key)
    if paused:
        st.caption(
            "Release requires no open review, no unfinished capture and permitted consent. It does not resend old work."
        )
        confirmed(
            api,
            "Release lead",
            f"/leads/{key}/release",
            {"owner": actor},
            eligible=not lead["opted_out"],
        )
    else:
        confirmed(api, "Take over lead", f"/leads/{key}/takeover", {"owner": actor})


def monitor(api):
    health = api.request("/health").get("status")
    a, b = st.columns(2)
    a.metric("API liveness", health or "Unknown")
    b.metric("Worker heartbeat", "Unknown")
    st.caption(
        "The backend exposes no heartbeat. Processing is transactional and has no independently observable count."
    )
    section = st.radio(
        "Inspect", ["Actions", "Errors", "Audit & traces"], horizontal=True
    )
    if section == "Actions":
        states = {
            "Pending": "pending",
            "Scheduled follow-ups": "pending",
            "Completed": "sent",
            "Failed": "failed",
            "Cancelled or suppressed": "cancelled",
        }
        kind = st.selectbox("Action state", list(states))
        rows = api.rows("/actions", 200, state=states[kind])
        if kind == "Scheduled follow-ups":
            rows = [r for r in rows if r["kind"] == "warm"]
        action_table(rows)
    elif section == "Errors":
        rows = api.rows("/errors")
        if not rows:
            st.success("No unresolved local recovery records.")
            return
        table(rows)
        head = rows[0]
        st.subheader("Oldest unresolved operation")
        st.json(head)
        key = head["error_id"]
        st.caption(
            "Retry uses the original encrypted command. The API enforces ordering, timing, attempt limits and communication rules."
        )
        confirmed(
            api,
            "Retry oldest operation",
            f"/errors/{key}/retry",
            eligible=head["retryable"],
        )
        st.caption(
            "Resolve checks the matching durable CRM fingerprint. It cannot discard an unmatched operation."
        )
        confirmed(api, "Verify durable completion", f"/errors/{key}/resolve")
    else:
        lead = st.text_input("Optional lead UUID").strip()
        page = st.number_input("Audit page", min_value=1, step=1)
        params = {"limit": 50, "offset": (page - 1) * 50}
        if lead:
            params["lead_id"] = lead
        rows = api.request("/crm/audit", expected=list, params=params)
        table(rows)
        trace = st.text_input("Filter this page by trace ID")
        if trace:
            st.json([r for r in rows if r.get("trace_id") == trace])
