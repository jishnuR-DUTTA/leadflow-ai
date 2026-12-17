"""Version-controlled deterministic simulator copy. Never interpolate customer free text."""

from datetime import datetime
from zoneinfo import ZoneInfo

VERSION = "demo-v1"
PACK = {
    "invite": "Would you like a simulated Google Meet consultation? Reply with a slot number. {slots}",
    "selection": "Please choose one slot by number. {slots}",
    "confirmation": "Your simulated consultation is booked for {time}. No calendar invite was sent.",
    "conflict": "That slot is unavailable. Please choose one of these demo slots. {slots}",
    "warm": "Thanks for your {service} enquiry{timing}. Would you like to discuss the next step?",
    "clarify": "{questions}",
    "cold": "Thank you for your enquiry. You can contact us again when ready.",
    "handover": "Your request has been flagged for a team member.",
    "cancel": "Your simulated appointment has been cancelled.",
}


def display(slot: datetime, zone: str):
    return slot.astimezone(ZoneInfo(zone)).strftime("%Y-%m-%d %H:%M %Z (%z)")


def render(kind: str, **values):
    return "[Simulation] " + PACK[kind].format(**values)


def personal(lead):
    q = lead.qualification
    dims = q.workflow.score.dimensions
    fit = dims["fit"]
    service = fit.evidence if fit.points else "project"
    timing = {20: " within 30 days", 15: " in 31 to 90 days", 5: " beyond 90 days"}.get(
        dims["timeline"].points, ""
    )
    return render("warm", service=service, timing=timing)
