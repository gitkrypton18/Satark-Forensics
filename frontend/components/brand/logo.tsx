import { cn } from "@/lib/utils";

/** Satark mark: a vigilant eye inside a shield. Inline SVG, no image request. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      role="img"
      aria-label="Satark"
      className={cn("size-10 rounded-xl border border-cyan-500/30 bg-black/60 p-1.5 shadow-lg shadow-cyan-950/40 ring-1 ring-cyan-500/20", className)}
    >
      <defs>
        <linearGradient id="satark-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#34d399" />
          <stop offset="1" stopColor="#22d3ee" />
        </linearGradient>
      </defs>
      <path d="M24 3 41 9v13c0 11-7 19-17 23C14 41 7 33 7 22V9z" fill="none" stroke="url(#satark-g)" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M12 24c3.5-5.5 8-8 12-8s8.5 2.500 12 8c-3.500 5.500-8 8-12 8s-8.500-2.500-12-8z" fill="none" stroke="url(#satark-g)" strokeWidth="2" strokeLinejoin="round" />
      <circle cx="24" cy="24" r="4.200" fill="url(#satark-g)" />
    </svg>
  );
}
