import { AlertCircle, Inbox } from "lucide-react"
import { Card } from "./ui/card"
import { Button } from "./ui/button"
import { cn } from "@/lib/utils"

const tones = { success: "text-success", warning: "text-warning", error: "text-destructive", neutral: "text-muted-foreground" }

export function Status({ children, tone = "neutral" }: {
  children: React.ReactNode; tone?: keyof typeof tones
}) {
  return <span className="inline-flex items-center gap-2 text-xs text-muted-foreground">
    <span className={cn("size-1.5 rounded-full bg-current", tones[tone])} />{children}
  </span>
}

export function PageHeader({ title, description, children }: {
  title: string; description: string; children?: React.ReactNode
}) {
  return <header className="mb-5 flex flex-wrap items-start justify-between gap-3">
    <div>
      <h1 className="text-[24px] font-semibold tracking-tight">{title}</h1>
      <p className="mt-1 text-muted-foreground">{description}</p>
    </div>
    {children}
  </header>
}

export function EmptyState({ title, children }: { title: string; children: React.ReactNode }) {
  return <Card className="min-h-72 items-center justify-center gap-2 px-6 text-center shadow-none">
    <Inbox className="mb-2 size-6 text-muted-foreground" />
    <h2 className="font-medium">{title}</h2>
    <div className="max-w-sm text-muted-foreground">{children}</div>
  </Card>
}

export function ErrorState({ retry }: { retry: () => void }) {
  return <Card role="alert" className="items-center gap-3">
    <AlertCircle className="text-destructive" />
    This view could not load.
    <Button variant="outline" onClick={retry}>Try again</Button>
  </Card>
}
