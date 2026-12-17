import streamlit as st

from dashboard.formatting import cohort, filter_leads, summary
from dashboard.ui import action_table, assessment, choose, process, table


def run(api):
    leads = api.rows("/leads")
    reviews = api.rows("/reviews", 200)
    open_ids = {r["lead_id"] for r in reviews}
    leads = [dict(r, reviews=r["id"] in open_ids) for r in leads]
    query = st.text_input(
        "Search customer, company, phone, email, sender or lead ID",
        icon=":material/search:",
    )
    with st.expander("Filter leads"):
        a, b, c = st.columns(3)
        grades = a.multiselect(
            "Classification", ["Hot", "Warm", "Cold", "Unclassified"]
        )
        sources = b.multiselect("Source", ["website", "instagram"])
        statuses = c.multiselect("CRM status", sorted({r["status"] for r in leads}))
        score = a.slider("Score", 0, 100, (0, 100))
        confidence = b.slider("Confidence (%)", 0, 100, (0, 100))
        dates = c.date_input("Created between (UTC)", value=())
        options = {"Any": None, "Yes": True, "No": False}
        reviews_filter = options[a.selectbox("Open review", list(options))]
        opt = options[b.selectbox("Opted out", list(options))]
    filtered = filter_leads(
        cohort(leads, dates),
        query,
        grades,
        sources,
        statuses,
        score,
        confidence,
        reviews_filter,
        opt,
    )
    st.caption(f"{len(filtered)} of {len(leads)} leads · Summary contacts are masked")
    if filtered:
        table([summary(r) for r in filtered])
    selected = choose(filtered, "crm_lead", "Inspect lead")
    key = selected["id"]
    path = f"/leads/{key}"
    lead = api.request(path)
    st.code(key, language=None)
    section = (
        st.segmented_control(
            "Lead detail",
            ["Qualification", "Customer", "History", "Actions", "Bookings", "Reviews"],
            default="Qualification",
        )
        or "Qualification"
    )
    if section == "Qualification":
        assessment(lead)
    elif section == "Customer":
        st.json(
            {
                field: lead.get(field)
                for field in (
                    "name",
                    "email",
                    "phone",
                    "company",
                    "location",
                    "owner",
                    "source_history",
                    "source_ids",
                    "opted_out",
                    "automation",
                    "created_at",
                    "updated_at",
                )
            }
        )
    elif section == "History":
        for item in reversed(api.request(path + "/activities", expected=list)):
            with st.expander(f"{item['created_at']} · {item['kind']}"):
                st.json(item)
        st.caption("Open Conversations for a threaded view with outbound messages.")
    elif section == "Actions":
        action_table(api.request(path + "/actions", expected=list))
        process(api, key)
    elif section == "Bookings":
        st.json(api.request(path + "/booking"))
    else:
        linked = [
            r
            for r in reviews + api.rows("/reviews", 200, resolved=True)
            if r["lead_id"] == key
        ]
        if linked:
            st.json(linked)
        else:
            st.info("No reviews for this lead.")
