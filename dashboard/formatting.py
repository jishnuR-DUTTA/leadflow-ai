import re
from datetime import UTC, datetime
from decimal import Decimal

COLORS = {
    "Hot": "#D23B50",
    "Warm": "#B96406",
    "Cold": "#2966C2",
    "Unclassified": "#8290A6",
    "Review": "#7453B9",
    "Success": "#087763",
}


def now():
    return datetime.now(UTC).isoformat()


def stamp(value):
    return (
        datetime.fromisoformat(value).astimezone(UTC).strftime("%d %b %Y · %H:%M")
        if value
        else "—"
    )


def contact(row):
    mail = row.get("email")
    phone = row.get("phone")
    return (
        " · ".join(
            x
            for x in (
                (mail[:1] + "•••@•••" if mail else ""),
                "•••" + phone[-3:] if phone else "",
            )
            if x
        )
        or "—"
    )


def pct(value):
    return f"{value:.0%}" if value is not None else "—"


def budget(row):
    facts = (row.get("qualification") or {}).get("facts") or {}
    amount = row.get("budget")
    low = amount if amount is not None else facts.get("budget_min")
    high = amount if amount is not None else facts.get("budget_max")
    if low is None and high is None:
        return "—"
    nums = " – ".join(
        dict.fromkeys(f"{Decimal(str(x)):,f}" for x in (low, high) if x is not None)
    )
    return " ".join(filter(None, [row.get("currency") or facts.get("currency"), nums]))


def cohort(rows, dates):
    if not dates:
        return rows
    if len(dates) != 2:
        return []
    return [
        r
        for r in rows
        if r.get("created_at")
        and dates[0]
        <= datetime.fromisoformat(r["created_at"]).astimezone(UTC).date()
        <= dates[1]
    ]


def counts(rows):
    return {
        "Total leads": len(rows),
        **{
            label: sum(r.get("classification") == label for r in rows)
            for label in ("Hot", "Warm", "Cold")
        },
        "Needs review": sum(bool(r.get("reviews")) for r in rows),
        "Booked": sum(r["bookings"] for r in rows),
        "Pending jobs": sum(r["pending"] for r in rows),
        "Failed jobs": sum(r["failed"] for r in rows),
    }


def filter_leads(
    rows,
    query="",
    grades=(),
    sources=(),
    statuses=(),
    score=(0, 100),
    confidence=(0, 100),
    reviews=None,
    opt=None,
):
    def match(r):
        text = " ".join(
            str(r.get(k) or "")
            for k in ("id", "name", "company", "phone", "email", "source_ids")
        ).casefold()
        return (
            query.strip().casefold() in text
            and (not grades or (r.get("classification") or "Unclassified") in grades)
            and (
                not sources
                or set(sources).intersection(
                    r.get("source_history") or [r.get("source")]
                )
            )
            and (not statuses or r.get("status") in statuses)
            and (
                score == (0, 100)
                or r.get("score") is not None
                and score[0] <= r["score"] <= score[1]
            )
            and (
                confidence == (0, 100)
                or r.get("confidence") is not None
                and confidence[0] <= 100 * r["confidence"] <= confidence[1]
            )
            and (reviews is None or bool(r.get("reviews")) == reviews)
            and (opt is None or bool(r.get("opted_out")) == opt)
        )

    return [r for r in rows if match(r)]


def summary(r):
    facts = (r.get("qualification") or {}).get("facts") or {}
    return {
        "Customer": r.get("name") or "Unnamed",
        "Grade": r.get("classification"),
        "Score": r.get("score"),
        "Confidence": pct(r.get("confidence")),
        "Status": r.get("status"),
        "Source": r.get("source"),
        "Company": r.get("company") or facts.get("company"),
        "Contact": contact(r),
        "Requirement": facts.get("requirement") or r.get("requirement"),
        "Budget": budget(r),
        "Timeline": r.get("timeline") or facts.get("timeline"),
        "Owner": r.get("owner"),
        "Updated UTC": stamp(r.get("updated_at")),
        "Lead ID": r.get("id"),
    }


def label(r):
    return f"{r.get('name') or 'Unnamed'} · {r['id'][:8]} · {r.get('classification') or r.get('status')}"


def title(s):
    return re.sub("_", " ", s).capitalize()
