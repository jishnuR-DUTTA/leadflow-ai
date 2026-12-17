import streamlit as st

from dashboard.formatting import stamp
from dashboard.ui import table


def run(api):
    st.info(
        "Simulated consultations only. Times are UTC. No external calendar invites or meeting links are created."
    )
    leads = {r["id"]: r for r in api.rows("/leads")}
    meetings = api.rows("/crm/bookings", 200)
    data = []
    for row in meetings:
        lead = leads.get(row["lead_id"], {})
        data.append(
            {
                "State": row["state"],
                "Customer": lead.get("name"),
                "Slot UTC": stamp(row["starts_at"]),
                "Booking ID": row["id"],
                "Provider": row["provider"],
                "Lead ID": row["lead_id"],
                "Conversation": row["conversation_id"],
                "Created UTC": stamp(row["created_at"]),
            }
        )
    for lead in leads.values():
        auto = lead.get("automation") or {}
        if auto.get("stage") not in (None, "not_started", "booked", "cancelled"):
            data.append(
                {
                    "State": auto["stage"],
                    "Customer": lead["name"],
                    "Lead ID": lead["id"],
                    "Conversation": auto.get("conversation_id"),
                    "Expiry UTC": stamp(auto.get("deadline")),
                }
            )
    states = st.multiselect("Booking state", sorted({r["State"] for r in data}))
    selected = [r for r in data if not states or r["State"] in states]
    table(selected)
    if selected:
        i = st.selectbox(
            "Inspect conversation",
            range(len(selected)),
            format_func=lambda i: (
                f"{selected[i]['State']} · {selected[i]['Lead ID'][:8]} · {selected[i].get('Conversation')}"
            ),
        )
        key = selected[i]["Lead ID"]
        st.session_state.active = key
        st.json(api.request("/leads/" + key + "/booking"))
        st.caption(
            "Use Conversations to simulate a cancellation or reschedule for a booked lead."
        )
