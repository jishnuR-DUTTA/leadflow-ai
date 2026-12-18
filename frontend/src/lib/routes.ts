export const routes = [
  { path: "/", title: "Overview", group: "Workspace", detail: "Track qualification and follow-up activity." },
  { path: "/leads", title: "CRM / Leads", group: "Workspace", detail: "Inspect lead profiles, scores and activity history." },
  { path: "/conversations", title: "Conversations", group: "Workspace", detail: "Review messages and follow clarification threads." },
  { path: "/bookings", title: "Bookings", group: "Workspace", detail: "Track simulated consultations and slot selections." },
  { path: "/human-review", title: "Human Review", group: "Workspace", detail: "Investigate flagged enquiries and manage human takeover." },
  { path: "/simulator", title: "Lead Simulator", group: "Tools", detail: "Test synthetic website forms and Instagram enquiries." },
  { path: "/monitoring", title: "Monitoring", group: "Tools", detail: "Inspect audit events and recover queued operations." },
  { path: "/evaluation", title: "Evaluation", group: "Tools", detail: "Compare prompt performance and inspect benchmark failures." },
] as const

export function routeFor(path: string) {
  return routes.find(route => route.path === path)
}
