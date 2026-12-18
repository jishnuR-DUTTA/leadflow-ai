# Prioritizing inbound enquiries

## Product brief

LeadFlow AI helps a small technology services business decide which enquiry needs attention next. A buyer may start on Instagram and send details by form. Manual copying splits the history, delays a reply and can trigger two follow-ups. A missed stop request is more serious than a missed sale.

## Who needs what

| User | Decision the product should support |
|---|---|
| Business owner | See whether urgent buyers receive attention and where the queue stalls. |
| Sales representative | Understand the score, inspect evidence and pick up a conversation without repeating questions. |
| CRM operator | Resolve conflicting identities, recover failures and keep a human in control of sensitive cases. |
| Potential customer | Supply details once, choose a consultation time, ask for a person or stop contact. |

## Minimum useful journey

Capture both simulated channels in one CRM. Keep the submitted facts and message history. Link only supported identifiers. Replaying a request must leave one outcome. Extract need, funds, timing and authority, preserve unknowns and ask at most two distinct questions. Reassess on reply.

Explain the score and show confidence separately. Offer eligible Hot leads a simulated slot, schedule a personalized Warm follow-up and park Cold leads. Keep decisions and delivery attempts visible after a restart.

## Who decides

Software handles repeatable decisions inside policy. It can suppress contact immediately. A person investigates conflicts, complaints, legal threats, abuse, explicit human requests and uncertain or failed qualifications. Operators verify consent, resolve failures and explicitly release takeover. A high score cannot grant permission to contact someone.

## Scope

The local dashboard uses a shared passphrase and backend keys. The CRM and configured model are real services. Channel capture, message delivery and meetings are simulations. No external calendar, individual operator identity or conversion measurement is included.

## Measuring success

The paired synthetic benchmark measures decision quality. V2 found 10 of 11 Hot cases, classified 30 of 31 eligible cases correctly, routed 51 of 53 applicable decisions correctly and passed all five duplicate scenarios. All 50 scenarios count toward the run. These are development observations.

The following are proposed weekly production measures. Establish baselines in a consented pilot before setting targets. Compare by channel and inspect missed Hot cases and every unsafe send individually.

| Indicator | Definition |
|---|---|
| Speed to lead | Median and P95 time from first accepted event to first useful response for contactable leads. Report unanswered share alongside it. |
| Hot recall | Correctly detected Hot buyers divided by all independently reviewed Hot buyers, including missed grades. |
| Qualification accuracy | Correct final grades divided by all independently gradeable leads. Track ungraded share separately. |
| Routing correctness | Policy-matching next decisions divided by all reviewed applicable turns, including suppression. |
| Follow-up completion | Eligible due follow-ups delivered on time divided by eligible due follow-ups. Count consent withdrawals separately. |
| Handover acceptance | Reviews claimed by a person within one business hour divided by all reviews opened. |
| Duplicate prevention | Replays or linked repeat enquiries without an extra lead or unintended action divided by reviewed repeats. |
| Cost per lead | Model, infrastructure and delivery spend including retries divided by unique captured leads. Flag incomplete telemetry. |

## Risks and safeguards

Hallucinated details and prompt injection can misdirect outreach. Require quoted evidence, validate output and keep scoring and actions in code. Review uncertain scores and missed buyers against independent labels.

Limit privacy exposure with synthetic fixtures, restricted CRM access and masked logs. Provider outages need bounded retries and escalation. Unique claims and a durable outbox reduce repeat messages. Caps, takeover and last-minute suppression protect against excessive automation.
