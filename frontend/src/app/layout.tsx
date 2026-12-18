import { GeistSans } from "geist/font/sans"
import "./globals.css"

export const metadata = {
  title: { default: "Overview · LeadFlow AI", template: "%s · LeadFlow AI" },
  description: "LeadFlow AI operator workspace.",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en" className={GeistSans.variable}>
    <body>{children}</body>
  </html>
}
