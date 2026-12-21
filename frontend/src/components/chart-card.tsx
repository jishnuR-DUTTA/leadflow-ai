import { Card } from "./ui/card"
import { ChartNoAxesColumn, FlaskConical } from "lucide-react"

export function ChartCard({ title, comparison, children, badge }: {
  title: string; comparison?: boolean; badge?: string; children: React.ReactNode
}) {
  const Icon = comparison ? FlaskConical : ChartNoAxesColumn
  return <Card className="min-w-0 gap-0 overflow-hidden p-4 shadow-none">
    <div className="flex flex-wrap items-center gap-2">
      <h2 className="text-[15px] font-medium tracking-tight">{title}</h2>
      <span className="flex items-center gap-1 rounded-md border border-input bg-muted px-1.5 py-0.5 text-xs text-muted-foreground">
        <Icon aria-hidden className={comparison ? "size-3.5 text-secondary" : "size-3.5 text-ring"} />
        {badge ?? (comparison ? "Comparison" : "V2")}
      </span>
    </div>
    <div className="mt-5 flex h-[clamp(230px,22vw,365px)] flex-col text-xs text-muted-foreground">
      {children}
    </div>
  </Card>
}
