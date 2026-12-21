"use client"

import { useState, type FormEvent } from "react"
import { LockKeyhole } from "lucide-react"
import { Button } from "./ui/button"
import { Input } from "./ui/input"
import { Label } from "./ui/label"
import { Card } from "./ui/card"
import { Wordmark } from "./wordmark"
import { ApiError } from "@/lib/errors"

export function Login() {
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError("")
    const form = event.currentTarget
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST", cache: "no-store", redirect: "error",
        headers: { "Content-Type": "application/json", "X-LeadFlow-Request": "1" },
        body: JSON.stringify({ password: new FormData(form).get("password") }),
      })
      if (!response.ok) throw new ApiError(response.status)
      const channel = new BroadcastChannel("leadflow-auth")
      channel.postMessage("changed")
      channel.close()
      window.location.replace("/")
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not reach the workspace.")
      setBusy(false)
    } finally { form.reset() }
  }

  return <main className="sign-in grid min-h-dvh place-items-center p-5">
    <Card className="w-full max-w-sm gap-6 p-7">
      <Wordmark />
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Operator sign in</h1>
        <p className="mt-1 text-muted-foreground">Enter your shared workspace passphrase.</p>
      </div>
      <form method="post" onSubmit={login} className="grid gap-3">
        <Label htmlFor="password">Passphrase</Label>
        <Input id="password" type="password" name="password" required maxLength={512}
          autoComplete="current-password" aria-describedby={error ? "error" : undefined} />
        {error && <p role="alert" id="error" className="text-destructive">{error}</p>}
        <Button className="mt-2" disabled={busy}><LockKeyhole />{busy ? "Verifying…" : "Open workspace"}</Button>
      </form>
    </Card>
  </main>
}
