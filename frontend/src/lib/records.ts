import type { Lead } from "./generated"
import type { Output } from "./contracts"

export async function allPages<T extends { id?: string; error_id?: string; action_id?: string | null }>(
  read: (offset: number) => Promise<T[]>, size: number,
) {
  const rows: T[] = []
  const ids = new Set<string>()
  for (;;) {
    const page = await read(rows.length)
    for (const item of page) {
      const key = item.id ?? item.error_id ?? item.action_id
      if (!key || ids.has(key)) throw new Error("Inconsistent pagination")
      ids.add(key)
      rows.push(item)
    }
    if (page.length < size) return rows
  }
}

export function masked(lead: Lead) {
  return [lead.email && lead.email[0] + "•••@•••", lead.phone && "•••" + lead.phone.slice(-3)].filter(Boolean).join(" · ") || "—"
}

export function matches(lead: Lead, query: string) {
  return [lead.id, lead.name, lead.company, lead.phone, lead.email, ...Object.values(lead.source_ids)]
    .some(v => v?.toLowerCase().includes(query.toLowerCase().trim()))
}

export function utc(value?: string | null) {
  return value && Number.isFinite(Date.parse(value)) ? new Date(value).toISOString().slice(0,16).replace("T"," ") : "—"
}

export function percent(value?: number | null) {
  return value == null ? "—" : Number((value*100).toFixed(2)) + "%"
}

export function totals(rows: Output<"overview">) {
  const grade = (name: string) => rows.filter(row => row.classification === name).length
  const sum = (name: "bookings" | "pending" | "failed") => rows.reduce((total,row) => total + row[name],0)
  return { "Total leads": rows.length, Hot: grade("Hot"), Warm: grade("Warm"), Cold: grade("Cold"),
    "Needs review": rows.filter(r => r.reviews > 0).length, Booked: sum("bookings"),
    Pending: sum("pending"), Failed: sum("failed") }
}

export function bookingOptions(auto: Lead["automation"], source: string, conversation: string) {
  if (!auto || auto.channel !== source || auto.conversation_id !== conversation) return []
  if (auto.stage === "booked") return [["Cancel simulated booking","cancel booking"],["Reschedule simulated booking","reschedule"]]
  if (auto.stage !== "awaiting_selection") return []
  return (auto.slots ?? []).map((time,i) => ["Slot " + (i+1) + " · " + utc(time) + " UTC","Slot " + (i+1)])
}

export function canRetry(item: Output<"errors">[number], now: number) {
  return item.retryable && item.status === "pending" && item.attempts < item.max_attempts &&
    (!item.next_retry || Date.parse(item.next_retry) <= now)
}
