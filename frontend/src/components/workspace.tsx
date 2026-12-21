"use client"

import { createContext, useContext, useEffect, useState } from "react"
import {
  QueryClient, QueryClientProvider, useQuery, useQueryClient, useMutation,
  QueryCache, MutationCache,
} from "@tanstack/react-query"
import { LogOut, RefreshCw } from "lucide-react"
import { toast, Toaster } from "sonner"
import type { Operation, Read, Write, Params, Input, Output } from "@/lib/contracts"
import { clearSession } from "@/lib/cache"
import { ApiError } from "@/lib/errors"
import { Status } from "./states"
import { Button } from "./ui/button"
import { Skeleton } from "./ui/skeleton"

import { allPages } from "@/lib/records"

type Collection = "leads" | "actions" | "overview" | "reviews" | "errors" | "bookings"
export function useRows<K extends Collection>(name:K, params?: Omit<Params<K>,"limit"|"offset">) {
  const scope = useContext(Scope)
  const size = name==="leads" || name==="errors" ? 100 : 200
  return useQuery({
    queryKey:[scope,"collection",name,params], enabled:!!scope,
    queryFn:({signal})=>allPages<Output<K>[number]>(async offset=>
      await call(scope,name,{...params,limit:size,offset} as Params<K>,"GET",undefined,signal) as Output<K>[number][],size),
  })
}

const Scope = createContext("")
const queryKey = (scope: string, name: Read, params: object) => [scope, name, params] as const

async function call<K extends Operation>(
  scope: string, name: K, params: Params<K>, method: "POST" | "GET", input?: Input<K>, signal?: AbortSignal,
) {
  if (!scope) throw new ApiError(401)
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value !== undefined) search.set(key, String(value))
  const response = await fetch("/api/backend/" + name + "?" + search, {
    method, signal, redirect: "error", cache: "no-store",
    headers: { "X-LeadFlow-Session": scope, "X-LeadFlow-Request": "1", "Content-Type": "application/json" },
    body: method === "POST" ? JSON.stringify(input) : undefined,
  })
  if (response.status === 409 && ["website","instagram","reply"].includes(name)) {
    const receipt = await response.json()
    if (receipt?.outcome === "conflict") return receipt as Output<K>
    throw new ApiError(409)
  }
  if (!response.ok) throw new ApiError(response.status)
  return await response.json() as Output<K>
}

export function useRead<K extends Read>(name: K, params: Params<K>) {
  const scope = useContext(Scope)
  return useQuery({
    queryKey: queryKey(scope, name, params), enabled: !!scope,
    queryFn: ({ signal }) => call(scope, name, params, "GET", undefined, signal),
  })
}

export function useWrite<K extends Write>(name: K) {
  const scope = useContext(Scope)
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ params, body }: { params: Params<K>; body: Input<K> }) => call(scope, name, params, "POST", body),
    onSuccess: () => client.invalidateQueries({ queryKey: [scope] }),
  })
}

function leave(client: QueryClient) {
  clearSession(client)
  window.location.replace("/login")
}

export function WorkspaceProvider({ scope, expires, children }: {
  scope: string; expires: number; children: React.ReactNode
}) {
  const [client] = useState(() => {
    function onError(error: unknown) {
      if (error instanceof ApiError && error.status === 401) leave(instance)
    }
    const instance = new QueryClient({
      queryCache: new QueryCache({ onError }),
      mutationCache: new MutationCache({
        onError(error) {
          onError(error)
          toast.error(error instanceof ApiError ? error.message : "Request failed. Check the record before retrying.")
        },
      }),
      defaultOptions: {
        queries: { staleTime: 30000, retry: false, refetchOnWindowFocus: false, refetchOnReconnect: false },
        mutations: { retry: false },
      },
    })
    return instance
  })
  useEffect(() => {
    const timer = setTimeout(() => leave(client), Math.max(0, expires - Date.now()))
    const channel = new BroadcastChannel("leadflow-auth")
    channel.onmessage = () => leave(client)
    const restore = (event: PageTransitionEvent) => { if (event.persisted) leave(client) }
    window.addEventListener("pageshow", restore)
    return () => {
      clearTimeout(timer)
      channel.close()
      window.removeEventListener("pageshow", restore)
      clearSession(client)
    }
  }, [client, expires])
  return <Scope.Provider value={scope}>
    <QueryClientProvider client={client}>{children}<Toaster theme="light" /></QueryClientProvider>
  </Scope.Provider>
}

export function Logout() {
  const scope = useContext(Scope)
  const client = useQueryClient()
  const [busy, setBusy] = useState(false)
  async function logout() {
    setBusy(true)
    try {
      const res = await fetch("/api/auth/logout", {
        method: "POST", cache: "no-store", redirect: "error",
        headers: { "X-LeadFlow-Session": scope, "X-LeadFlow-Request": "1", "Content-Type": "application/json" },
        body: "{}",
      })
      if (!res.ok && res.status !== 401) throw new ApiError(res.status)
      const channel = new BroadcastChannel("leadflow-auth")
      channel.postMessage("changed")
      channel.close()
      leave(client)
    } catch {
      toast.error("Sign out could not be confirmed. Try again.")
      setBusy(false)
    }
  }
  return <Button size="icon-sm" variant="ghost" title="Sign out" aria-label="Sign out"
    disabled={busy} onClick={logout}><LogOut /></Button>
}

export function Connection({ compact }: { compact: boolean }) {
  const { data, isFetching, refetch, error } = useRead("health", {})
  if (isFetching) return <Skeleton role="status" aria-label="Checking backend" className="h-4 w-2/5" />
  const online = !error && data?.status === "ok"
  const label = online ? "FastAPI online" : "Backend unavailable"
  return <button title={label + " · Recheck"} aria-label={label + ". Recheck connectivity"}
    onClick={() => refetch()} className="flex items-center gap-2 rounded p-1">
    <Status tone={online ? "success" : "error"}>{!compact && label}</Status>
    {!compact && <RefreshCw className="size-3.5" />}
  </button>
}
