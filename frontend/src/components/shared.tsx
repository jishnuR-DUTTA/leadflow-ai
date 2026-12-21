"use client"

import { useState, type ReactNode } from "react"
import { useIsFetching, useIsMutating, useQueryClient, type UseQueryResult } from "@tanstack/react-query"
import { useRouter } from "next/navigation"
import { RefreshCw } from "lucide-react"
import { toast } from "sonner"
import { Button } from "./ui/button"
import { Card } from "./ui/card"
import { Dialog, DialogContent, DialogTitle, DialogDescription, DialogTrigger, DialogClose } from "./ui/dialog"
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "./ui/table"
import { EmptyState, PageHeader } from "./states"
import Loading from "./loading"
import { ApiError } from "@/lib/errors"
import { utc } from "@/lib/records"
import { useWrite } from "./workspace"
import type { Write, Input, Params } from "@/lib/contracts"

export function Header({title, description, children, aside}: {title:string; description:string; children?:ReactNode; aside?:ReactNode}) {
  const router = useRouter()
  const client = useQueryClient()
  const busy = useIsFetching() + useIsMutating()
  return <PageHeader title={title} description={description} aside={aside}>
    {children}
    <Button size="sm" variant="outline" disabled={!!busy} onClick={()=>{void client.invalidateQueries();router.refresh()}}>
      <RefreshCw />{busy ? "Updating…" : "Refresh"}
    </Button>
  </PageHeader>
}

export function Panel({title, children}: {title?:string; children:ReactNode}) {
  return <Card className="min-w-0 gap-4 p-4 shadow-none">
    {title && <h2 className="text-[15px] font-medium">{title}</h2>}
    {children}
  </Card>
}

export function Data<T>({query:q, children, stamp=false}: {
  query: UseQueryResult<T>; children:(value:T)=>ReactNode; stamp?:boolean
}) {
  if (q.isError) return <div className="notice" role="alert">
    {q.error instanceof ApiError ? q.error.message : "Could not load a consistent view."}
    <Button variant="outline" className="ml-2" size="sm" onClick={()=>q.refetch()}>Try again</Button>
  </div>
  if (q.isPending) return <Loading />
  return <>
    {(stamp || q.isStale || q.isFetching) && <div className="text-xs text-muted-foreground" role="status">
      {q.isFetching ? "Refreshing snapshot…" : q.isStale ? "Snapshot may be stale · refresh for current data" : "Snapshot"} · {utc(new Date(q.dataUpdatedAt).toISOString())} UTC
    </div>}
    {children(q.data)}
  </>
}

export function Blank({children}: {children:ReactNode}) {
  return <EmptyState title="No matching records">{children}</EmptyState>
}

export function Grid({headers, rows, size=10}: {headers:string[]; rows:ReactNode[][]; size?:number}) {
  const [selected, setPage] = useState(0)
  if (!rows.length) return <p className="muted">No records in this view.</p>
  const last = Math.ceil(rows.length / size)-1
  const page = Math.min(last,selected)
  return <div className="min-w-0">
    <Table><TableHeader><TableRow>{headers.map((h,i)=><TableHead key={i}>{h}</TableHead>)}</TableRow></TableHeader>
      <TableBody>{rows.slice(page*size,(page+1)*size).map((cells,i)=><TableRow key={page*size+i}>
        {cells.map((cell,j)=><TableCell className="min-w-24 max-w-80 whitespace-normal wrap-anywhere" key={j}>{cell ?? "—"}</TableCell>)}
      </TableRow>)}</TableBody>
    </Table>
    {last>0 && <div className="flex flex-wrap items-center justify-end gap-2 pt-3 text-xs">
      <span className="mr-auto text-muted-foreground">{rows.length} records · {page+1} / {last+1}</span>
      <Button size="sm" variant="outline" disabled={!page} onClick={()=>setPage(page-1)}>Previous</Button>
      <Button size="sm" variant="outline" disabled={page===last} onClick={()=>setPage(page+1)}>Next</Button>
    </div>}
  </div>
}

export function Tags({items}: {items:(string|null|undefined|false)[]}) {
  return <div className="flex flex-wrap gap-2">{items.map((item,i)=>item && <span className="tag" data-grade={item} key={i}>{item.replaceAll("_"," ")}</span>)}</div>
}

export function Fields({values}: {values:Record<string,unknown>}) {
  return <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,175px),1fr))] gap-x-4 gap-y-3">
    {Object.entries(values).map(([k,v])=><div key={k} className="min-w-0">
      <dt className="mb-1 text-xs text-muted-foreground first-letter:uppercase">{k.replaceAll("_"," ")}</dt>
      <dd className="wrap-anywhere">{v==null || v==="" ? "—" : typeof v==="boolean" ? v?"Yes":"No" :
        Array.isArray(v) ? v.join(", ") || "—" : String(v)}</dd>
    </div>)}
  </dl>
}

export function Tabs({items, value, change}: {items:string[]; value:string; change:(v:string)=>void}) {
  return <div className="flex flex-wrap gap-1">{items.map(t=><Button size="sm" key={t}
    aria-pressed={t===value} variant={t===value?"default":"ghost"} onClick={()=>change(t)}>{t}</Button>)}</div>
}

export function Confirm({label, detail, run, disabled, pending}: {
  label:string; detail:string; run:()=>Promise<unknown>; disabled?:boolean; pending:boolean
}) {
  const [open,setOpen]=useState(false)
  const busy = useIsMutating()>0
  return <Dialog open={open} onOpenChange={v=>{if(!pending)setOpen(v)}}>
    <DialogTrigger asChild><Button size="sm" disabled={disabled || busy}>{pending?"Processing…":label}</Button></DialogTrigger>
    <DialogContent className="max-h-[90dvh] overflow-y-auto">
      <DialogTitle>{label}?</DialogTitle>
      <DialogDescription className="wrap-anywhere">{detail}</DialogDescription>
      <div className="flex justify-end gap-2">
        <DialogClose asChild><Button variant="outline" disabled={pending}>Back</Button></DialogClose>
        <Button disabled={disabled || busy} onClick={async()=>{
          try { await run() } catch { /* Global mutation handler provides sanitized feedback. */ }
          finally { setOpen(false) }
        }}>{pending?"Processing…":"Confirm"}</Button>
      </div>
    </DialogContent>
  </Dialog>
}

export function Operation<K extends Write>({name, params, body, label, detail, disabled}: {
  name:K; params:Params<K>; body:Input<K>; label:string; detail:string; disabled?:boolean
}) {
  const write=useWrite(name)
  return <Confirm label={label} detail={detail} disabled={disabled} pending={write.isPending} run={async()=>{
    const result = await write.mutateAsync({params,body})
    toast.success("processed" in result ? "Due jobs processed · "+result.processed : label+" · completed")
  }} />
}

export function Process({id}:{id:string}) {
  return <Operation name="processDue" label="Process due simulations" detail={"Check due jobs for lead "+id+". Consent, takeover, timing and message limits still apply."} params={{lead_id:id}} body={null} />
}
