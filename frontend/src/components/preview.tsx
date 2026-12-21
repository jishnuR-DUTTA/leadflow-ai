"use client"

import { useId } from "react"
import { Table2 } from "lucide-react"
import { Bar, BarChart, CartesianGrid, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { stages, grades, latency, quality } from "@/lib/preview"
import { ChartCard } from "./chart-card"
import { Button } from "./ui/button"
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "./ui/dialog"
import { Table, TableBody, TableRow, TableHead, TableCell, TableHeader } from "./ui/table"

const series = { V1: "#413336", V2: "#d43125" }
const tooltip = {
  contentStyle: { background: "#222326", border: "1px solid #414247", borderRadius: 8, color: "#f4f4f5" },
  itemStyle: { color: "#f4f4f5" },
  isAnimationActive: false,
}
const axis = { tickLine: false, axisLine: false, stroke: "#706965", fontSize: 11 }

function Legend() {
  return <div className="mb-4 flex justify-center gap-5">
    {Object.entries(series).map(([label, color]) => <span className="flex items-center gap-1.5" key={label}>
      <i className="h-0.5 w-4 rounded" style={{ background: color }} />Prompt {label}
    </span>)}
  </div>
}

// Each stage has a flat center where the full ribbon thickness encodes the count.
export function Funnel({ rows: stages }: {rows:{name:string;count:number}[]}) {
  const heat = useId()
  function ribbon(scale: number) {
    const y = (i: number, sign: number) => 100 + sign * scale * 50 * stages[i].count / stages[0].count
    function edge(sign: number, start: number, step: number) {
      let result = ""
      for (let i = start; i + step >= 0 && i + step < stages.length; i += step) {
        const x = i * 100 + 50
        const mid = x + step * 50
        result += ` L${x + step * 16} ${y(i, sign)}`
        result += ` C${mid} ${y(i, sign)} ${mid} ${y(i + step, sign)} ${x + step * 84} ${y(i + step, sign)}`
      }
      return result
    }
    return "M0 " + y(0, -1) + edge(-1, 0, 1) + " H400 V" + y(3, 1) + edge(1, 3, -1) + " H0 Z"
  }
  return <>
    <ol className="mb-2 grid grid-cols-4 text-center">
      {stages.map(s => <li key={s.name}>{s.name}
        <div className="mx-auto mt-1 w-fit rounded-md border border-input bg-accent px-2 py-0.5 font-medium text-foreground">{s.count}</div>
      </li>)}
    </ol>
    <div className="relative min-h-0 flex-1">
      <svg aria-hidden viewBox="0 0 400 200" preserveAspectRatio="none" className="absolute size-full">
        <defs>
          <linearGradient id={heat}>
            <stop stopColor="#ffce91"/>
            <stop offset=".45" stopColor="#ff822c"/>
            <stop offset=".76" stopColor="#f23814"/>
            <stop offset="1" stopColor="#cc0b0b"/>
          </linearGradient>
        </defs>
        <path fill="#ffe8d4" d={ribbon(1.92)} />
        <path fill="#ffc19b" d={ribbon(1.81)} />
        <path fill={"url(#"+heat+")"} d={ribbon(1.7)} />
        {[100, 200, 300].map(x => <path key={x} stroke="#ffffff" strokeOpacity=".72" vectorEffect="non-scaling-stroke" d={"M" + x + " 0v200"} />)}
      </svg>
    </div>
    <div className="mt-3 grid grid-cols-4 text-center tabular-nums">
      {stages.map(s => <span key={s.name}>{Number((s.count / stages[0].count * 100).toFixed(1))}%</span>)}
    </div>
  </>
}

export function DataDialog() {
  return <Dialog>
    <DialogTrigger asChild><Button size="sm"><Table2 />View data</Button></DialogTrigger>
    <DialogContent className="max-h-[85dvh] overflow-y-auto">
      <DialogTitle>Benchmark data</DialogTitle>
      <DialogDescription>17 December 2026 · 50 synthetic scenarios per prompt. Only 31 had a target grade. A provider failure left one V2 grade missing.</DialogDescription>
      <Table>
        <TableHeader><TableRow><TableHead>Measure</TableHead><TableHead>V1</TableHead><TableHead>V2</TableHead></TableRow></TableHeader>
        <TableBody>
          {quality.map(q => <TableRow key={q.name}><TableCell>{q.name}</TableCell><TableCell>{q.V1}%</TableCell><TableCell>{q.V2}%</TableCell></TableRow>)}
          {latency.map(q => <TableRow key={q.name}><TableCell>{q.name} latency</TableCell><TableCell>{q.V1} s</TableCell><TableCell>{q.V2} s</TableCell></TableRow>)}
        </TableBody>
      </Table>
      <p className="text-sm text-muted-foreground">Latency includes request handling and worker processing. The comparison reflects one run and includes provider retries.</p>
    </DialogContent>
  </Dialog>
}

export function Preview() {
  return <div className="grid gap-4 lg:grid-cols-2">
    <ChartCard title="Qualification funnel"><Funnel rows={stages} /></ChartCard>
    <ChartCard title="End-to-end latency" comparison>
      <Legend />
      <div className="min-h-0 flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={latency} margin={{ top: 8, right: 14, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="#ded7d2" strokeDasharray="4 6" />
            <XAxis {...axis} dataKey="name" tickMargin={9} minTickGap={12} />
            <YAxis {...axis} width={36} unit="s" />
            <Tooltip {...tooltip} cursor={{ stroke: "#52545b" }} />
            {Object.entries(series).map(([key, color]) => <Line key={key} dataKey={key} unit=" s" stroke={color} strokeWidth={2.5} dot={false} isAnimationActive={false} />)}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
    <ChartCard title="Prompt performance" comparison>
      <Legend />
      <div className="min-h-0 flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={quality} margin={{ top: 8, right: 8 }}>
            <CartesianGrid vertical={false} stroke="#ded7d2" strokeDasharray="4 6" />
            <XAxis {...axis} dataKey="name" tickMargin={9} />
            <YAxis {...axis} width={43} domain={[0, 100]} unit="%" />
            <Tooltip {...tooltip} cursor={{ fill: "#f5e9e4" }} />
            {Object.entries(series).map(([key, color]) => <Bar key={key} dataKey={key} unit="%" fill={color} maxBarSize={36} radius={[4,4,0,0]} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
    <ChartCard title="Grade distribution">
      <div className="flex flex-wrap justify-center gap-x-4 gap-y-1">
        {grades.map(g => <span className="flex items-center gap-1.5" key={g.name}>
          <i className="size-2 rounded-sm" style={{ background: g.fill }} />{g.name} {g.count}
        </span>)}
      </div>
      <div className="relative min-h-0 flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={grades} dataKey="count" nameKey="name" startAngle={90} endAngle={-270}
              innerRadius="58%" outerRadius="91%" stroke="#fffefd" strokeWidth={2} isAnimationActive={false} />
            <Tooltip {...tooltip} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
          <span className="text-2xl font-semibold text-foreground">{stages[1].count}</span>Eligible
        </div>
      </div>
    </ChartCard>
  </div>
}
