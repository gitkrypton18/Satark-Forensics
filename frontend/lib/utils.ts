import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

/** ISO timestamp from the API -> the viewer's local date and time. */
export function formatTime(iso: string | null | undefined, dateOnly = false): string {
  if (!iso) return "—"
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return dateOnly ? date.toLocaleDateString() : date.toLocaleString()
}

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
