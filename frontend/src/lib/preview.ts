// Public aggregate snapshot only. See frontend/README.md for the frozen run and derivation.
export const stages = [
  { name: "Scenarios", count: 50 },
  { name: "Eligible", count: 31 },
  { name: "Graded", count: 30 },
  { name: "Hot", count: 10 },
]

export const latency = [
  { name: "P10", V1: 0.06, V2: 0.06 },
  { name: "P20", V1: 1.54, V2: 1.34 },
  { name: "P30", V1: 1.70, V2: 1.72 },
  { name: "P40", V1: 1.83, V2: 2.20 },
  { name: "P50", V1: 3.81, V2: 5.73 },
  { name: "P60", V1: 5.73, V2: 7.12 },
  { name: "P70", V1: 6.47, V2: 8.87 },
  { name: "P80", V1: 9.71, V2: 10.95 },
  { name: "P90", V1: 14.88, V2: 15.96 },
  { name: "P95", V1: 20.15, V2: 34.43 },
]

export const quality = [
  { name: "Accuracy", V1: 83.87, V2: 96.77 },
  { name: "Hot recall", V1: 81.82, V2: 90.91 },
  { name: "Extraction", V1: 78.86, V2: 89.85 },
  { name: "Routing", V1: 86.79, V2: 96.23 },
]

export const grades = [
  { name: "Hot", count: 10, fill: "#3378fa" },
  { name: "Warm", count: 11, fill: "#54d79e" },
  { name: "Cold", count: 9, fill: "#06b6d4" },
  { name: "Missing", count: 1, fill: "#858894" },
]
