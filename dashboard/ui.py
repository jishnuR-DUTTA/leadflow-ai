from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.formatting import COLORS, label, pct, title

CSS = """<style>
[data-testid=stMainBlockContainer]{max-width:1510px;padding:2.6rem 3.2rem 4rem}
[data-testid=stHeader]{background:transparent;height:2rem}
[data-testid=stSidebar]{border-right:1px solid #dfe6ef;min-width:245px;max-width:258px}
[data-testid=stSidebarUserContent]{padding:0 .3rem}
[data-testid=stSidebar] button{justify-content:flex-start;border:0;padding:.68rem .9rem;font-weight:550}
[data-testid=stSidebar] button[kind=primary]{background:#e1f4ed;color:#056553}
[data-testid=stSidebar] button:hover{background:#f0f7f6;color:#086658}
[data-testid=stSidebar] [data-testid=stVerticalBlock]{gap:.35rem}
[data-testid=stVerticalBlockBorderWrapper], [data-testid=stVerticalBlock][style*="border:"]{background:white}
[data-testid=stVerticalBlockBorderWrapper]{box-shadow:0 2px 5px #14264104}
h1,h2,h3{letter-spacing:-.035em}
h1{font-size:2rem!important;padding:0!important}
h3{font-size:1.06rem!important}
.brand{display:flex;align-items:center;gap:11px;font-size:21px;font-weight:780;letter-spacing:-.8px;margin:0 6px 15px;white-space:nowrap}
[data-testid=stSidebar] button div{justify-content:flex-start!important}[data-testid=stSidebar] button p{text-align:left} [data-testid=stSidebarHeader]{height:3.4rem} .st-key-trend,.st-key-distribution_panel,.st-key-grades_panel,.st-key-details,[data-testid=stForm]{background:#fff;border-radius:14px} .brand b{color:#087763}
.mark{display:flex;align-items:end;gap:3px;background:#087763;border-radius:11px;padding:10px;width:38px;height:38px;transform:rotate(-3deg)}
.mark i{background:white;width:4px;border-radius:3px;height:9px}.mark i+i{height:15px}.mark i+i+i{height:20px}
.eyebrow{font-size:11px;color:#627289;letter-spacing:1.4px;font-weight:750;margin:18px 14px 8px}
.kpis{display:grid;gap:13px;grid-template-columns:repeat(4,minmax(0,1fr));margin-bottom:5px}
.kpi{border:1px solid #dfe6ef;border-radius:15px;padding:16px 19px;background:#fff;box-shadow:0 2px 5px #14264104}
.kpi span{font-size:14px;font-weight:550;color:#53637b}.kpi strong{font-size:30px;line-height:1.1;display:block;margin-top:9px;letter-spacing:-1px}
.kpi i{float:right;color:var(--ink);background:color-mix(in srgb,var(--ink) 10%, white);border-radius:10px;padding:7px;display:grid;place-items:center}
.badge{border-radius:20px;font-size:13px;font-weight:650;background:#edf2f7;padding:5px 12px;margin:3px 5px 3px 0;display:inline-block}
.chat{padding:13px 18px;border:1px solid #e1e7ed;background:white;border-radius:14px;width:80%;overflow-wrap:anywhere;white-space:pre-wrap}
.chat.out{margin-left:auto;background:#e5f7f0;border-color:#c7e8da}
.chat small{color:#415770;display:block;margin-bottom:6px}
@media(max-width:850px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}[data-testid=stMainBlockContainer]{padding:3.4rem 1rem}.kpi{padding:12px}.kpi i{display:none}}
</style>"""


def badges(*labels):
    html = ""
    for text in filter(None, labels):
        color = COLORS.get(
            text,
            {
                "Handed Over": "#6B459F",
                "Opted-out": "#B6334B",
                "Follow-up Sent": "#087763",
            }.get(text, "#465973"),
        )
        html += f'<span class="badge" style="color:{color};background:color-mix(in srgb,{color} 8%, white)">{escape(str(text))}</span>'
    if html:
        st.html(html)


def table(rows, columns=None, empty="No records in this view."):
    if not rows:
        st.info(empty)
        return
    frame = pd.DataFrame(rows)
    if columns:
        frame = frame.reindex(columns=columns)
    frame.columns = [
        str(c).replace("_", " ").capitalize() if "_" in str(c) else c
        for c in frame.columns
    ]
    st.dataframe(
        frame, hide_index=True, width="stretch", height=min(410, 39 + 35 * len(rows))
    )


def choose(items, key, heading="Customer"):
    lookup = {r["id"]: r for r in items}
    if not lookup:
        st.info("No matching leads. Adjust the filters or submit a synthetic enquiry.")
        st.stop()
    values = list(lookup)
    active = st.session_state.get("active")
    picked = st.selectbox(
        heading,
        values,
        index=values.index(active) if active in values else 0,
        format_func=lambda k: label(lookup[k]),
        key=key,
    )
    st.session_state.active = picked
    return lookup[picked]


def plot(fig, key, height=235):
    fig.update_layout(
        height=height,
        margin={
            "l": 4 if key == "grades" else 105 if key.startswith("score-") else 46,
            "r": 22,
            "t": 12,
            "b": 10 if key == "grades" else 35,
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#4d6178", "size": 12},
        showlegend=False,
    )
    fig.update_yaxes(gridcolor="#ebeff5", zeroline=False)
    st.plotly_chart(
        fig, key=key, width="stretch", theme=None, config={"displayModeBar": False}
    )


def assessment(lead):
    q = lead.get("qualification") or {}
    w = q.get("workflow") or {}
    route = q.get("effective_route") or w.get("route") or {}
    auto = lead.get("automation") or {}
    badges(
        lead.get("classification"),
        lead.get("status"),
        "Opted out" if lead.get("opted_out") else None,
        "Human control · automation paused" if auto.get("takeover") else None,
    )
    cols = st.columns(4)
    for col, name, value in zip(
        cols,
        ["Score", "Confidence", "Qualification", "Route"],
        [
            lead.get("score"),
            pct(lead.get("confidence")),
            q.get("state"),
            route.get("intent"),
        ],
        strict=True,
    ):
        col.metric(name, "—" if value is None else str(value).replace("_", " "))
    if not q:
        st.info("Qualification is unavailable. Refresh after processing.")
        return
    st.text(route.get("reason") or "No route recorded")
    flags = set(q.get("flags", [])) | set(w.get("flags", []))
    st.caption("Safety flags · " + (", ".join(sorted(flags)) or "None recorded"))
    if lead.get("scoring_reason"):
        st.text(lead["scoring_reason"])
    dims = (w.get("score") or {}).get("dimensions", {})
    if dims:
        with st.container(border=True, key="details"):
            st.subheader("Score breakdown")
            names = list(reversed(dims))
            points = [dims[n]["points"] for n in names]
            fig = go.Figure(
                go.Bar(
                    x=points,
                    y=[title(n) for n in names],
                    orientation="h",
                    text=points,
                    textposition="outside",
                    marker_color="#087763",
                    hovertemplate="%{y} · %{x} points<extra></extra>",
                )
            )
            fig.update_xaxes(range=[0, max(25, *points) + 4], visible=False)
            plot(fig, "score-" + lead["id"])
            table(
                [
                    {
                        "Signal": title(k),
                        "Points": v["points"],
                        "Reason": v["reason"],
                        "Evidence": v["evidence"],
                    }
                    for k, v in dims.items()
                ]
            )
    st.subheader("Qualification facts")
    table(
        [
            {"Field": title(k), "Value": str(v) if v is not None else "Unknown"}
            for k, v in (q.get("facts") or {}).items()
        ]
    )
    st.text("Missing · " + (", ".join(q.get("missing", [])) or "None recorded"))
    for question in q.get("questions", []):
        st.text(question)
    st.caption(
        f"Model · {q.get('model')}   /   Prompt · {q.get('prompt_version')}   /   Rubric · {w.get('version', '—')}   /   Trace · {w.get('trace_id', '—')}"
    )
    with st.expander("Confidence evidence and safety decision"):
        st.json(
            {
                "confidence": w.get("confidence"),
                "routing": route,
                "deadline": q.get("deadline"),
                "proposed": w.get("proposed"),
            }
        )


def action_table(rows):
    table(
        rows,
        [
            "kind",
            "status",
            "source",
            "due_at",
            "attempts",
            "max_attempts",
            "last_error",
            "completed_at",
            "conversation_id",
            "message",
            "action_id",
            "lead_id",
        ],
    )


def process(api, key):
    if st.button(
        "Process due simulations for this lead",
        icon=":material/play_arrow:",
        key="process_" + key,
    ):
        with st.spinner("Checking policy and scheduled work…"):
            receipt = api.post("/actions/process", lead_id=key)
        st.session_state.notice = (
            f"Processed {receipt['processed']} due jobs for this lead."
        )
        st.rerun()
