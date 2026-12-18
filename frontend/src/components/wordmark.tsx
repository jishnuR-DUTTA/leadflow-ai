export function Wordmark() {
  return <div className="flex items-center gap-2.5 text-[17px] font-semibold tracking-tight">
    <svg aria-hidden="true" viewBox="0 0 32 32" className="size-7">
      <rect width="32" height="32" rx="9" fill="#2563eb" />
      <path fill="white" d="M7 7h19l-4 5H7zm0 7h14l-4 5H7z" />
      <path fill="#8eeafa" d="M7 21h9l-4 5H7z" />
    </svg>
    <span>LeadFlow <span className="text-ring">AI</span></span>
  </div>
}
