"""Pure, versioned scoring. Evidence labels deliberately omit message text and PII."""

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.decisions import Confidence, Grade, Route, Score, Signal
from app.schemas import Facts, Snapshot, amount_mentions


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str
    revision: str
    hot: int
    warm: int
    review_below: float = Field(ge=0, le=1)
    services: tuple[str, ...]
    possible: tuple[str, ...]
    minimum: dict[str, float]
    points: dict[str, tuple[int, ...]]

    @model_validator(mode="after")
    def check(self):
        if not 0 < self.warm < self.hot <= 100 or any(
            n <= 0 for n in self.minimum.values()
        ):
            raise ValueError("Invalid thresholds")
        for name, size, cap in (
            ("requirement", 4, 25),
            ("budget", 5, 25),
            ("timeline", 4, 20),
            ("authority", 4, 15),
            ("fit", 3, 10),
            ("contact", 2, 5),
        ):
            levels = self.points[name]
            if (
                len(levels) != size
                or levels[0] != 0
                or levels[-1] != cap
                or sorted(set(levels)) != list(levels)
            ):
                raise ValueError("Invalid rubric")
        return self


POLICY = Policy.model_validate_json(
    Path(__file__).with_name("scoring_v1.json").read_bytes()
)


def classify(total: int, policy: Policy = POLICY) -> Grade:
    if not 0 <= total <= 100:
        raise ValueError("Score outside rubric")
    return "Hot" if total >= policy.hot else "Warm" if total >= policy.warm else "Cold"


def duration(text: str | None) -> int | None:
    text = (text or "").casefold()
    if re.search(r"\b(not|unknown|unsure|maybe|after|more than|at least)\b", text):
        return None
    matches = re.findall(
        r"\b(\d+|one|two|three|a)\s*(days?|weeks?|months?|years?)\b", text
    )
    if matches:
        return max(
            int({"one": "1", "two": "2", "three": "3", "a": "1"}.get(n, n))
            * {"day": 1, "week": 7, "month": 30, "year": 365}[u.rstrip("s")]
            for n, u in matches
        )
    if re.search(r"\b(today|tomorrow|asap|immediately|urgent|next week)\b", text):
        return 1
    return None


NO_PURCHASE = re.compile(
    r"\b(?:no (?:purchase|buying) intent|not (?:buying|purchasing)|free only|no budget at all|"
    r"no intention (?:of buying|to buy)|not interested in buying)\b",
    re.IGNORECASE,
)
_NEGATED = re.compile(
    r"\b(?:not|never|no|cannot|without|unwilling|refuse|decline|neither|nor|hardly|[a-z]+n['’]t)\b"
)
_DISCUSSION = re.compile(
    r"\b(?:discuss (?:the |our |my )?budget|budget (?:is )?(?:flexible|negotiable|open))\b"
)
_SHARED = re.compile(
    r"\b(?:shared (?:authority|decision)|co-decide|decide together|jointly|influencer|joint decision|recommend to)\b"
)


def affirmative(pattern: re.Pattern[str], text: str) -> bool:
    """Use the latest relevant clause, keeping the words before the matched phrase."""
    for clause in reversed(re.split(r"[.!?;\n]|\b(?:but|however)\b", text.casefold())):
        if pattern.search(clause):
            return not _NEGATED.search(clause)
    return False


def single_amount_is_exact(context: str, amount: float) -> bool:
    """Resolve a lone prompt amount without borrowing qualifiers from other numbers."""
    found = False
    for value, match in amount_mentions(context):
        if value != amount:
            continue
        found = True
        before = match.string[: match.start()].rstrip()
        after = match.string[match.end() :].lstrip()
        if re.search(
            r"(?:\b(?:at least|minimum|min|starting (?:at|from)|more than|over|upwards of|"
            r"from|around|roughly|approximately|about|between)|[>≥])"
            r"\s*(?:(?:budget|of|is|:)\s*)*(?:[a-z]{3}|rs\.?|us\$|[$₹£€])?$",
            before,
        ) or re.match(
            r"(?:(?:usd|inr|rupees|dollars)\s*)?(?:\+|(?:or (?:more|above|higher)|and up|minimum|plus|onwards)\b|[-–]\s*\d)",
            after,
        ):
            return False
    # A bare minimum without a matching statement remains a lower bound.
    return found


def score(
    f: Facts,
    contact: bool = False,
    context: str = "",
    policy: Policy = POLICY,
    *,
    budget_context: str | None = None,
    authority_conflict: bool = False,
) -> Score:
    dims = {}

    def award(name, level, reason, evidence):
        dims[name] = Signal(
            points=policy.points[name][level], reason=reason, evidence=evidence
        )

    need = (f.requirement or "").casefold()

    def match(options):
        return next(
            (
                item
                for item in options
                if re.search(r"\b" + re.escape(item) + r"s?\b", need)
            ),
            None,
        )

    service = match(policy.services)
    possible = match(policy.possible)
    vague = bool(
        re.fullmatch(
            r"(?:(?:i|we) (?:need|want|would like|am looking for|are looking for)|"
            r"i['’]d like|we['’]d like|i am|i['’]m|we are|need|want)?\s*"
            r"(?:some )?(?:interested|curious|something|help|(?:more )?info(?:rmation)?|"
            r"just looking|interested in services|services|a project|not sure)(?: please)?[.?! ]*",
            " ".join(need.split()),
        )
    )
    scoped = (
        bool(
            re.search(
                r"\b(with|for|including|to handle|that supports|integrat\w*|booking|payments?|checkout|catalogue|inventory|ordering|tracking|\d+)\b",
                need,
            )
        )
        and len(need.split()) >= 3
    )
    level = 0 if not need else 1 if vague else 3 if scoped else 2
    award(
        "requirement",
        level,
        ["No requirement", "Vague interest", "Identifiable need", "Scoped deliverable"][
            level
        ],
        "facts.requirement" if need else "absent",
    )
    award(
        "fit",
        2 if service else 1 if possible else 0,
        "Supported service"
        if service
        else "Possible fit"
        if possible
        else "No supported match",
        service or possible or "no service keyword",
    )

    low, high = f.budget_min, f.budget_max
    floor = policy.minimum.get(f.currency)
    text = context.casefold()
    if NO_PURCHASE.search(text):
        award("budget", 0, "No purchasing intent", "explicit disclaimer")
    elif low is not None or high is not None:
        if floor and low is not None and low >= floor:
            award(
                "budget", 4, "Lower bound meets demo criterion", "budget_min + currency"
            )
        elif (
            floor
            and high is None
            and low is not None
            and single_amount_is_exact(
                text if budget_context is None else budget_context, low
            )
        ):
            award(
                "budget",
                1,
                "Exact amount below demo criterion",
                "single stated budget + currency",
            )
        elif floor and high is not None and high < floor:
            award(
                "budget", 1, "Upper bound below demo criterion", "budget_max + currency"
            )
        else:
            award(
                "budget",
                3,
                "Amount known, compatibility uncertain",
                "budget bound, currency or range unresolved",
            )
    elif re.search(
        r"\b(?:insufficient budget|cannot afford(?! to discuss)|budget is too low)\b",
        text,
    ):
        award("budget", 1, "Explicit shortfall", "budget statement")
    elif affirmative(_DISCUSSION, text):
        award("budget", 2, "Open to discussion", "budget statement")
    else:
        award("budget", 0, "No budget evidence", "absent")
    days = duration(f.timeline)
    level = 0 if days is None else 3 if days <= 30 else 2 if days <= 90 else 1
    award(
        "timeline",
        level,
        ["Unknown timing", "Beyond 90 days", "31 to 90 days", "Within 30 days"][level],
        "facts.timeline" if f.timeline else "absent",
    )
    if authority_conflict:
        award(
            "authority",
            0,
            "Conflicting authority statements",
            "decision_maker conflict",
        )
    else:
        shared = affirmative(_SHARED, text)
        level = (
            2
            if shared
            else 3
            if f.decision_maker
            else 1
            if f.decision_maker is False
            else 0
        )
        award(
            "authority",
            level,
            [
                "Unknown authority",
                "Not the approver",
                "Shared or influencing",
                "Confirmed approver",
            ][level],
            "shared authority statement"
            if shared
            else "facts.decision_maker"
            if level
            else "absent",
        )
    channel = bool(contact or f.email or f.phone)
    award(
        "contact",
        int(channel),
        "Reachable" if channel else "No channel",
        "email"
        if f.email
        else "phone"
        if f.phone
        else "reply channel"
        if contact
        else "absent",
    )
    total = sum(v.points for v in dims.values())
    return Score(
        total=total,
        classification=classify(total, policy),
        dimensions=dims,
        version=policy.version,
        revision=policy.revision,
        rationale="; ".join(f"{k} +{v.points}: {v.reason}" for k, v in dims.items()),
    )


def assess(q: Snapshot, evidence: float, conflicts: list[str]) -> Confidence:
    valid = q.confidence is not None and q.state != "failed"
    coverage = 1 - len(q.missing) / 5
    model = q.confidence or 0
    value = (
        0.40 * model
        + 0.20 * coverage
        + 0.25 * evidence
        + 0.15 * valid
        - 0.35 * bool(conflicts)
    )
    return Confidence(
        value=round(max(0, value), 4) if valid else 0,
        model=model,
        coverage=coverage,
        evidence=evidence,
        valid=valid,
        conflicts=conflicts,
    )


def route(
    flags: list[str],
    confidence: Confidence,
    result: Score | None,
    clarify: bool,
    policy: Policy = POLICY,
) -> Route:
    sensitive = bool(set(flags) - {"opt_out"})
    if "opt_out" in flags:
        return Route(
            intent="suppress",
            reason="Opt-out overrides all delivery",
            review=sensitive or bool(confidence.conflicts),
        )
    if sensitive:
        return Route(intent="human_review", reason="Safety or review hold", review=True)
    if (
        not confidence.valid
        or not result
        or confidence.conflicts
        or confidence.value < policy.review_below
    ):
        reason = (
            "Conflicting evidence"
            if confidence.conflicts
            else "Qualification failed"
            if not confidence.valid or not result
            else "Low confidence"
        )
        return Route(intent="human_review", reason=reason, review=True)
    if clarify:
        return Route(intent="clarify", reason="Missing critical facts")
    return Route(
        intent={"Hot": "consultation", "Warm": "follow_up", "Cold": "nurture"}[
            result.classification
        ],
        reason=f"{result.classification} score {result.total}",
    )
