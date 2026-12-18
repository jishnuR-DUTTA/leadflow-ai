"use client"

import {useState} from "react"
import Link from "next/link"
import { Users,Flame,Sun,Snowflake,UserRoundCheck,CalendarDays,Clock,TriangleAlert } from "lucide-react"
import {Bar,BarChart,LineChart,Line,Pie,PieChart,ResponsiveContainer,CartesianGrid,XAxis,YAxis,Tooltip} from "recharts"
import { useRows } from "./workspace"
import { Data, Header, Panel, Fields, Grid, Blank, Tabs } from "./shared"
import { ChartCard } from "./chart-card"
import { Funnel } from "./preview"
import { percent, totals, utc } from "@/lib/records"
import type { Output } from "@/lib/contracts"

type Metrics={accuracy:number|null;hot:number|null;routing:number|null;size:number;eligible:number}
const colors=["#3378fa","#06b6d4","#54d79e","#9c9da6"]
const tip={contentStyle:{background:"#222326",border:"1px solid #414247",borderRadius:8,color:"white"},itemStyle:{color:"white"}}
const axis={axisLine:false,tickLine:false,stroke:"#a1a1aa",fontSize:11}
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
  const grouped=tab==="Score" ? group(rows.filter(r=>r.score!=null).map(r=>String(Math.min(90,Math.floor(r.score!/10)*10)))).sort((a,b)=>Number(a.name)-Number(b.name)).map(g=>({...g,name:g.name+"–"+(g.name==="90"?100:Number(g.name)+9)})) :
    group(rows.map(r=>tab==="Source"?r.source:r.status))
  const recent=(activity:boolean)=>[...rows].filter(r=>!activity || r.activity_at)
    .sort((a,b)=>Date.parse(activity?b.activity_at!:b.created_at)-Date.parse(activity?a.activity_at!:a.created_at)).slice(0,8)
    .map(r=>[<Link key={r.id} href={"/leads?id="+r.id} className="jump">{r.id.slice(0,8)}</Link>,activity?r.activity:r.source,r.classification??"Unclassified",r.score,utc(activity?r.activity_at:r.created_at)])
  return <>
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 2xl:grid-cols-8">
      {Object.entries(counts).map(([label,total],i)=>{
        const Icon=icons[i]
        return <Panel key={label}><div className="flex items-center gap-2 text-xs text-muted-foreground">
          <Icon className="size-4" style={{color:["#75abff","#fa787c","#f8bf60","#06b6d4","#bd9aff","#54d79e","#75abff","#fa787c"][i]}}/>{label}
        </div><strong className="text-2xl tabular-nums">{total}</strong></Panel>
      })}
    </div>
    <div className="grid gap-4 lg:grid-cols-2">
      <ChartCard title="Qualification pipeline" badge="Cohort">
        <Funnel rows={[{name:"Leads",count:rows.length},{name:"Scored",count:rows.filter(r=>r.score!=null).length},
          {name:"Graded",count:rows.filter(r=>r.score!=null && r.classification).length},
          {name:"Hot",count:rows.filter(r=>r.score!=null&&r.classification==="Hot").length}]}/>
      </ChartCard>
      <ChartCard title="Received and last active" badge="Daily · UTC">
        <ResponsiveContainer width="100%" height="100%"><LineChart data={trend} margin={{top:12,right:24}}>
          <CartesianGrid vertical={false} stroke="#34353a" strokeDasharray="4 6"/>
          <XAxis {...axis} dataKey="name" minTickGap={18} tickMargin={8}/><YAxis {...axis} width={32} allowDecimals={false}/>
          <Tooltip {...tip}/><Line name="Last active" dataKey="active" stroke="#06b6d4" strokeDasharray="4 4" dot={{r:3}} isAnimationActive={false}/><Line name="Received" dataKey="count" stroke="#3378fa" strokeWidth={2.5} dot={{r:4}} isAnimationActive={false}/>
        </LineChart></ResponsiveContainer>
      </ChartCard>
      <Panel title="Lead distribution">
        <Tabs items={["Source","Status","Score","Booking funnel"]} value={tab} change={set}/>
        {tab==="Booking funnel"? <BookingFunnel rows={rows}/> : grouped.length ?
          <div className="h-60 text-xs"><ResponsiveContainer width="100%" height="100%"><BarChart data={grouped} margin={{top:16}}>
            <CartesianGrid vertical={false} stroke="#34353a" strokeDasharray="4 6"/>
            <XAxis {...axis} dataKey="name" tickMargin={7}/><YAxis {...axis} width={32} allowDecimals={false}/>
            <Tooltip {...tip} cursor={{fill:"#26272b"}}/><Bar dataKey="count" name="Leads" maxBarSize={68} radius={[5,5,0,0]} fill="#06b6d4" isAnimationActive={false} label={{position:"top",fill:"#ccc"}}/>
          </BarChart></ResponsiveContainer></div>:<p>No scored leads</p>}
        <p className="muted">{tab==="Score"?"Scored leads only · ten-point bands, 100 included in the last band.":tab==="Source"?"Each lead counts once by initial source.":tab==="Status"?"Current lifecycle state.":"Invitations require simulated delivery. Active bookings only."}</p>
      </Panel>
      <ChartCard title="Classification" badge="Current">
        <div className="flex flex-wrap justify-center gap-3">{grades.map(g=><span className="flex items-center gap-1.5" key={g.name}>
          <i className="size-2 rounded-sm" style={{background:g.fill}}/>{g.name} {g.count}
        </span>)}</div>
        <div className="relative min-h-0 flex-1"><ResponsiveContainer width="100%" height="100%"><PieChart>
          <Pie data={grades} dataKey="count" nameKey="name" startAngle={90} endAngle={-270} innerRadius="58%" outerRadius="92%" stroke="#1c1d20" isAnimationActive={false}/><Tooltip {...tip}/>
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
  return <><Header title="Overview" description="Current outcomes for leads by creation date · UTC"/>
    <div className="stack">
      <div className="toolbar">
        <label className="field">Created from<input type="date" value={from} onChange={x=>start(x.target.value)}/></label>
        <label className="field">Through<input type="date" value={to} onChange={x=>end(x.target.value)}/></label>
        <label className="field">Initial source<select value={source} onChange={x=>setSource(x.target.value)}><option value="">All sources</option><option>instagram</option><option>website</option></select></label>
        <button className="jump py-2" onClick={()=>{start("");end("");setSource("")}}>Reset</button>
      </div>
      <Data query={query} stamp>{data=>{
        if(from && to && from>to)return <p role="alert">Choose a valid date range.</p>
        const rows=data.filter(row=>{
          const day=utc(row.created_at).slice(0,10)
          return (!from || day>=from)&&(!to||day<=to)&&(!source||row.source===source)
        })
        return rows.length?<Charts rows={rows}/>:<Blank>Try another period or source.</Blank>
      }}</Data>
      <Panel title="Evaluation · saved synthetic benchmark">
        {e?<Fields values={{"V2 accuracy":percent(e.accuracy),"V2 Hot recall":percent(e.hot),"V2 routing":percent(e.routing),"Eligible / scenarios":e.eligible+" / "+e.size}}/>:"Results unavailable"}
        <Link className="jump" href="/evaluation">Compare prompts →</Link>
      </Panel>
      <p className="muted">Pipeline shares use all selected leads. Needs review counts distinct leads with open reviews. Booked counts active simulated reservations. Pending and failed jobs include timers. Blue shows creation dates. Dashed cyan counts each lead once on its latest recorded activity date. The activity list shows one latest event per lead.</p>
    </div></>
}
