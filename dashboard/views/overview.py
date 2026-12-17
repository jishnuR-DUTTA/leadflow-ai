import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.formatting import COLORS, cohort, counts, stamp, title
from dashboard.ui import plot, table


def cards(metrics):
    icons = [
        "group",
        "local_fire_department",
        "sunny",
        "ac_unit",
        "support_agent",
        "calendar_month",
        "schedule",
        "error",
    ]
    colors = [
        "#087763",
        COLORS["Hot"],
        COLORS["Warm"],
        COLORS["Cold"],
        COLORS["Review"],
        "#087763",
        "#495E85",
        COLORS["Hot"],
    ]
    parts = []
    for (label, value), color, icon in zip(metrics.items(), colors, icons, strict=True):
        parts.append(
            f'<div class="kpi" style="--ink:{color}"><i><span style="font:21px Material Symbols Rounded;color:{color}">{icon}</span></i><span>{label}</span><strong>{value:,}</strong></div>'
        )
    st.html('<div class="kpis">' + "".join(parts) + "</div>")


def run(api):
    rows = api.rows("/crm/overview", 200)
    left, right = st.columns([2, 1])
    left.caption("Current outcomes for leads created in the selected period · UTC")
    dates = right.date_input(
        "Created between",
        value=(),
        format="DD/MM/YYYY",
        label_visibility="collapsed",
        key="period",
    )
    selected = cohort(rows, dates)
    if len(dates) == 1:
        st.info("Choose an end date.")
        return
    totals = counts(selected)
    cards(totals)
    if not selected:
        st.info(
            "No leads in this period. Try another date range or open the simulator."
        )
        return
    frame = pd.DataFrame(selected)
    frame["day"] = pd.to_datetime(frame.created_at, utc=True, format="mixed").dt.floor(
        "D"
    )
    first, second = st.columns([1.55, 1])
    with first.container(border=True, key="trend"):
        st.subheader("Leads received")
        daily = frame.groupby("day").size().asfreq("D", fill_value=0)
        fig = go.Figure(
            go.Scatter(
                x=daily.index,
                y=daily.values,
                mode="lines+markers",
                line={"width": 3, "color": "#07866D"},
                fill="tozeroy",
                fillcolor="rgba(8,153,123,.10)",
                marker={"size": 8},
                hovertemplate="%{x|%d %b %Y} · %{y} leads<extra></extra>",
            )
        )
        fig.update_yaxes(rangemode="tozero")
        fig.update_xaxes(
            tickformat="%d %b",
            tickvals=daily.index if len(daily) <= 7 else None,
            nticks=7,
            showgrid=False,
        )
        plot(fig, "timeline")
    with second.container(border=True, key="grades_panel"):
        st.subheader("Lead classification")
        dist = frame.classification.fillna("Unclassified").value_counts()
        fig = go.Figure(
            go.Pie(
                labels=dist.index,
                values=dist.values,
                hole=0.72,
                sort=False,
                textinfo="none",
                marker={
                    "colors": [COLORS[k] for k in dist.index],
                    "line": {"color": "white", "width": 3},
                },
                hovertemplate="%{label} · %{value}<extra></extra>",
            )
        )
        fig.update_layout(
            annotations=[
                {
                    "text": f"<b>{len(frame)}</b><br>Leads",
                    "x": 0.28,
                    "xanchor": "center",
                    "xref": "paper",
                    "yref": "paper",
                    "y": 0.5,
                    "showarrow": False,
                    "font_size": 17,
                }
            ]
        )
        fig.update_traces(domain={"x": [0, 0.56]})
        for i, (name, count) in enumerate(dist.items()):
            fig.add_annotation(
                text=f"<b>{name}</b>   {count}",
                x=0.62,
                xref="paper",
                yref="paper",
                xanchor="left",
                y=0.78 - i * 0.18,
                showarrow=False,
                font_color=COLORS[name],
            )
        plot(fig, "grades")
    with st.container(border=True, key="distribution_panel"):
        tab = (
            st.segmented_control(
                "Explore",
                ["Source", "Score", "Workflow status", "Booking funnel"],
                default="Source",
                label_visibility="collapsed",
            )
            or "Source"
        )
        if tab == "Score":
            fig = go.Figure(
                go.Histogram(
                    x=frame.score.dropna(),
                    xbins={"start": 0, "end": 110, "size": 10},
                    marker_color="#2563AC",
                )
            )
        elif tab == "Booking funnel":
            invited = [
                r
                for r in api.rows("/actions", 200, state="sent")
                if r["kind"] == "invite" and r.get("delivery_id")
            ]
            ids = set(frame.id) & {r["lead_id"] for r in invited}
            booked = sum(r["id"] in ids and bool(r["bookings"]) for r in selected)
            fig = go.Figure(
                go.Funnel(
                    y=["Leads", "Invited", "Currently booked"],
                    x=[len(frame), len(ids), booked],
                    marker_color=["#4A69B2", "#188B83", "#087763"],
                )
            )
        else:
            data = frame["source" if tab == "Source" else "status"].value_counts()
            fig = go.Figure(
                go.Bar(
                    x=[name.title() for name in data.index],
                    y=data.values,
                    marker_color="#5072B7",
                    text=data.values,
                )
            )
        plot(fig, "distribution", 185)
    a, b = st.columns(2)
    with a:
        st.subheader("Recent leads")
        table(
            [
                {
                    "Lead": r["id"][:8],
                    "Source": r["source"],
                    "Grade": r["classification"],
                    "Score": r["score"],
                    "Created": stamp(r["created_at"]),
                }
                for r in selected[:8]
            ]
        )
    with b:
        st.subheader("Latest activity per lead")
        table(
            [
                {
                    "Lead": r["id"][:8],
                    "Activity": title(r["activity"]),
                    "Time": stamp(r["activity_at"]),
                }
                for r in sorted(
                    selected, key=lambda x: x["activity_at"] or "", reverse=True
                )[:8]
                if r["activity"]
            ]
        )
    with st.expander("How these metrics are calculated"):
        st.write(
            "Each lead counts once, by initial source and creation date. Grades and scores are current CRM values. Unscored leads stay in the total. Review counts distinct leads with open reviews. Booked counts active simulated reservations. Jobs count pending and failed outbox rows, including timers. The funnel counts distinct invited leads and their active bookings. Webhook events are not lead counts."
        )
