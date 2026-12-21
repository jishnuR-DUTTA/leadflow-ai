"use client"

import {useState} from "react"
import Link from "next/link"
import { SlidersHorizontal,ArrowUpRight,Users,Flame,Sun,Snowflake,UserRoundCheck,CalendarDays,Clock,TriangleAlert } from "lucide-react"
import {Bar,BarChart,LineChart,Line,Pie,PieChart,ResponsiveContainer,CartesianGrid,XAxis,YAxis,Tooltip} from "recharts"
import { useRows } from "./workspace"
import { Button } from "./ui/button"
import { Dialog, DialogTrigger, DialogTitle, DialogContent, DialogDescription, DialogClose } from "./ui/dialog"
import { Data, Header, Panel, Grid, Blank, Tabs } from "./shared"
import { ChartCard } from "./chart-card"
import { ScoreScale } from "./lead"
import { Funnel } from "./preview"
import { percent, totals, utc } from "@/lib/records"
import type { Output } from "@/lib/contracts"

type Metrics={accuracy:number|null;hot:number|null;routing:number|null;size:number;eligible:number}
const colors=["#d51613","#fa7027","#ffbd77","#aca4a0"]
const bandColors=["#ffce91","#ffbc73","#ffa554","#ff9039","#ff7c25","#ff6820","#fa501a","#ed3415","#df2011","#cc0b0b"]
const tip={contentStyle:{background:"#222326",border:"1px solid #414247",borderRadius:8,color:"white"},itemStyle:{color:"white"}}
const axis={axisLine:false,tickLine:false,stroke:"#706965",fontSize:11}
const icons=[Users,Flame,Sun,Snowflake,UserRoundCheck,CalendarDays,Clock,TriangleAlert]

function group(values:string[]){
  const grouped=new Map<string,number>()
  for(const v of values) grouped.set(v,(grouped.get(v)??0)+1)
  return Array.from(grouped,([name,count])=>({name,count}))
}

function BookingFunnel({rows}:{rows:Output<"overview">}){
  const sent=useRows("actions",{state:"sent"})
  return <Data query={sent}>{actions=>{
    const invited=new Set(actions.filter(a=>a.kind==="invite" && a.delivery_id).map(a=>a.lead_id))
    const slice=rows.filter(r=>invited.has(r.id))
    return <Grid headers={["Stage","Leads","Of cohort"]} rows={[["Leads",rows.length],["Invited",slice.length],["Currently booked after invite",slice.filter(r=>r.bookings).length]].map(([k,n])=>[k,n,percent(Number(n)/rows.length)])}/>
  }}</Data>
}

function Charts({rows}:{rows:Output<"overview">}) {
  const [tab,set]=useState("Source")
  const counts=totals(rows)
  const daily=group(rows.map(r=>utc(r.created_at).slice(0,10))).sort((a,b)=>a.name.localeCompare(b.name))
  const received=new Map(daily.map(d=>[d.name,d.count]))
  const latest=new Map(group(rows.flatMap(r=>r.activity_at?[utc(r.activity_at).slice(0,10)]:[])).map(d=>[d.name,d.count]))
  const trend=[]
  for(let date=Date.parse(daily[0].name);date<=Date.parse([daily.at(-1)!.name,...latest.keys()].sort().at(-1)!);date+=86400000){
    const name=new Date(date).toISOString().slice(0,10)
    trend.push({name,count:received.get(name)??0,active:latest.get(name)??0})
  }
  const grades=["Hot","Warm","Cold","Unclassified"].map((name,i)=>({name,fill:colors[i],count:rows.filter(r=>(r.classification??"Unclassified")===name).length}))
  const grouped=tab==="Score" ? group(rows.filter(r=>r.score!=null).map(r=>String(Math.min(90,Math.floor(r.score!/10)*10)))).sort((a,b)=>Number(a.name)-Number(b.name)).map(g=>({...g,fill:bandColors[Number(g.name)/10],name:g.name+"–"+(g.name==="90"?100:Number(g.name)+9)})) :
    group(rows.map(r=>tab==="Source"?r.source:r.status))
  const recent=(activity:boolean)=>[...rows].filter(r=>!activity || r.activity_at)
    .sort((a,b)=>Date.parse(activity?b.activity_at!:b.created_at)-Date.parse(activity?a.activity_at!:a.created_at)).slice(0,8)
    .map(r=>[<Link key={r.id} href={"/leads?id="+r.id} className="jump">{r.id.slice(0,8)}</Link>,activity?r.activity:r.source,r.classification??"Unclassified",r.score,utc(activity?r.activity_at:r.created_at)])
  return <>
    <div className="metrics">
      {Object.entries(counts).map(([label,total],i)=>{
        const Icon=icons[i]
        return <Panel key={label}><div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Icon className="size-4"/>{label}
        </div><strong className="tabular-nums">{total}</strong></Panel>
      })}
    </div>
    <div className="grid gap-4 lg:grid-cols-2">
      <ChartCard title="Qualification pipeline" badge="Cohort">
        <Funnel rows={[{name:"Leads",count:rows.length},{name:"Scored",count:rows.filter(r=>r.score!=null).length},
          {name:"Graded",count:rows.filter(r=>r.score!=null && r.classification).length},
          {name:"Hot",count:rows.filter(r=>r.score!=null&&r.classification==="Hot").length}]}/>
      </ChartCard>
      <ChartCard title="Received and last active" badge="Daily · UTC">
        <div className="mb-2 flex justify-center gap-5">
          <span className="flex items-center gap-2"><i className="w-5 border-t-2 border-[#d43125]"/>Received</span>
          <span className="flex items-center gap-2"><i className="w-5 border-t-2 border-dashed border-[#413336]"/>Last active</span>
        </div>
        <div className="min-h-0 flex-1"><ResponsiveContainer width="100%" height="100%"><LineChart data={trend} margin={{top:12,right:24}}>
          <CartesianGrid vertical={false} stroke="#ded7d2" strokeDasharray="4 6"/>
          <XAxis {...axis} dataKey="name" minTickGap={18} tickMargin={8}/><YAxis {...axis} width={32} allowDecimals={false}/>
          <Tooltip {...tip}/><Line name="Last active" dataKey="active" stroke="#413336" strokeDasharray="4 4" dot={{r:6}} isAnimationActive={false}/><Line name="Received" dataKey="count" stroke="#d43125" strokeWidth={2.5} dot={{r:3}} isAnimationActive={false}/>
        </LineChart></ResponsiveContainer></div>
      </ChartCard>
      <Panel title="Lead distribution">
        <Tabs items={["Source","Status","Score","Booking funnel"]} value={tab} change={set}/>
        {tab==="Booking funnel"? <BookingFunnel rows={rows}/> : grouped.length ?
          <div className="h-60 text-xs"><ResponsiveContainer width="100%" height="100%"><BarChart data={grouped} margin={{top:16}}>
            <CartesianGrid vertical={false} stroke="#ded7d2" strokeDasharray="4 6"/>
            <XAxis {...axis} dataKey="name" tickMargin={7}/><YAxis {...axis} width={32} allowDecimals={false}/>
            <Tooltip {...tip} cursor={{fill:"#f5e9e4"}}/><Bar dataKey="count" name="Leads" maxBarSize={68} radius={[5,5,0,0]} fill="#413336" isAnimationActive={false} label={{position:"top",fill:"#544d49"}}/>
          </BarChart></ResponsiveContainer></div>:<p>No scored leads</p>}
        {tab==="Score" && <ScoreScale/>}
        <p className="muted">{tab==="Score"?"Scored leads only · ten-point bands, 100 included in the last band.":tab==="Source"?"Each lead counts once by initial source.":tab==="Status"?"Current lifecycle state.":"Invitations require simulated delivery. Active bookings only."}</p>
      </Panel>
      <ChartCard title="Classification" badge="Current">
        <div className="flex flex-wrap justify-center gap-3">{grades.map(g=><span className="flex items-center gap-1.5" key={g.name}>
          <i className="size-2 rounded-sm" style={{background:g.fill}}/>{g.name} {g.count}
        </span>)}</div>
        <div className="relative min-h-0 flex-1"><ResponsiveContainer width="100%" height="100%"><PieChart>
          <Pie data={grades} dataKey="count" nameKey="name" startAngle={90} endAngle={-270} innerRadius="58%" outerRadius="92%" stroke="#fffefd" isAnimationActive={false}/><Tooltip {...tip}/>
        </PieChart></ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-content-center text-center"><span className="text-2xl font-semibold text-foreground">{rows.length}</span>Leads</div></div>
      </ChartCard>
    </div>
    <div className="pair">{[false,true].map(activity=><Panel key={String(activity)} title={activity?"Latest activity per lead":"Recent leads"}>
      <Grid headers={["Lead",activity?"Activity":"Source","Grade","Score","UTC"]} rows={recent(activity)}/>
    </Panel>)}</div>
  </>
}

export function Overview({evaluation:e}:{evaluation:Metrics|null}) {
  const query=useRows("overview")
  const [from,start]=useState(""),[to,end]=useState(""),[source,setSource]=useState("")
  const filters=[from,to,source].filter(Boolean).length
  return <><Header title="Pipeline overview" description="Lead qualification, bookings and follow-ups." aside={
    <Link href="/evaluation" className="benchmark">
      <span className="flex items-center justify-between">V2 · Synthetic benchmark <ArrowUpRight size={18}/></span>
      {e ? <>
        <strong>{percent(e.accuracy)}</strong>
        <span>Accuracy · {e.eligible} of {e.size} cases eligible</span>
        <div className="flex gap-5 border-t border-white/25 pt-2">
          <div>Hot recall<b>{percent(e.hot)}</b></div><div>Routing<b>{percent(e.routing)}</b></div>
        </div>
      </> : <span>Results unavailable</span>}
    </Link>
  }>
      <Dialog>
        <DialogTrigger asChild><Button size="sm"><SlidersHorizontal/>Filters{filters?" · "+filters:""}</Button></DialogTrigger>
        <DialogContent className="max-h-[90dvh] overflow-y-auto">
          <DialogTitle>Filter overview</DialogTitle>
          <DialogDescription>Limit the dashboard to leads by creation date (UTC) and initial source.</DialogDescription>
        <label className="field">Created from<input type="date" value={from} onChange={x=>start(x.target.value)}/></label>
        <label className="field">Through<input type="date" value={to} onChange={x=>end(x.target.value)}/></label>
        <label className="field">Initial source<select value={source} onChange={x=>setSource(x.target.value)}><option value="">All sources</option><option>instagram</option><option>website</option></select></label>
        <button className="jump py-2" onClick={()=>{start("");end("");setSource("")}}>Reset</button>
          <DialogClose asChild><Button>Done</Button></DialogClose>
        </DialogContent>
      </Dialog>
    </Header>
    <div className="stack overview-stack">
      {filters>0 && <div className="active-filters">{[from&&"From "+from,to&&"Through "+to,source].filter(Boolean).join(" · ")} <button className="jump ml-3" onClick={()=>{start("");end("");setSource("")}}>Reset</button></div>}
      <Data query={query} stamp>{data=>{
        if(from && to && from>to)return <p role="alert">Choose a valid date range.</p>
        const rows=data.filter(row=>{
          const day=utc(row.created_at).slice(0,10)
          return (!from || day>=from)&&(!to||day<=to)&&(!source||row.source===source)
        })
        return rows.length?<Charts rows={rows}/>:<Blank>Try another period or source.</Blank>
      }}</Data>

      <p className="muted">Pipeline shares use all selected leads. Needs review counts distinct leads with open reviews. Booked counts active simulated reservations. Pending and failed jobs include timers. The red line shows creation dates. The dashed line counts each lead once on its latest recorded activity date. The activity list shows one latest event per lead.</p>
    </div></>
}
