import Image from "next/image";
import { cn } from "@/lib/utils";

/**
 * Satark brand marks (vector SVGs traced from the supplied logo pack; see docs/BRAND.md).
 *   Logo    - the eye-in-R emblem only (square-ish)
 *   Lockup  - emblem + wordmark side by side (wide)
 *   Stacked - emblem above the wordmark (tall)
 * Size them with a height class such as `h-8`; the width follows from the intrinsic ratio.
 * Source files are already tiny SVGs, so Next.js image optimisation is skipped.
 */
type BrandProps = { className?: string; priority?: boolean; white?: boolean };

export function Logo({ className, priority, white }: BrandProps) {
  return (
    <Image
      src={white ? "/brand/mark-white.svg" : "/brand/mark.svg"}
      alt="Satark"
      width={1099}
      height={955}
      unoptimized
      priority={priority}
      className={cn("h-9 w-auto shrink-0", className)}
    />
  );
}

export function Lockup({ className, priority }: BrandProps) {
  return (
    <Image
      src="/brand/lockup.svg"
      alt="Satark Forensics"
      width={3779}
      height={955}
      unoptimized
      priority={priority}
      className={cn("h-9 w-auto shrink-0", className)}
    />
  );
}

export function Stacked({ className, priority }: BrandProps) {
  return (
    <Image
      src="/brand/stacked.svg"
      alt="Satark Forensics"
      width={2173}
      height={1471}
      unoptimized
      priority={priority}
      className={cn("h-28 w-auto", className)}
    />
  );
}
