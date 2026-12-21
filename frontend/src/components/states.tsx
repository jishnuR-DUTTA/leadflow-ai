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

export function PageHeader({ title, description, children, aside }: {
  title: string; description: string; children?: React.ReactNode; aside?: React.ReactNode
}) {
  return <header className={aside ? "page-intro home-intro" : "page-intro"}>
    <div className="intro-copy">
      <h1>{title}</h1>
      <p>{description}</p>
      <div className="intro-tools">{children}</div>
    </div>
    {aside}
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
