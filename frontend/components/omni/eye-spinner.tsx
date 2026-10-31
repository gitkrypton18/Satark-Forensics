"use client";

/**
 * Full-screen "analysing" loader (Trinetra radar-ring animation): expanding rings
 * and a rotating arc over a dimmed, blurred backdrop. The label follows the real
 * job stage instead of a timer.
 */
import { motion } from "framer-motion";
import { Logo } from "@/components/brand/logo";

export function EyeSpinner({ label, detail }: { label: string; detail?: string }) {
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.25 }}
      className="fixed inset-0 z-[75] grid place-items-center bg-black/60 backdrop-blur-md"
      role="status"
      aria-live="polite"
      aria-label={label}
    >
      <div className="relative grid size-52 place-items-center">
        {[0, 1, 2].map((i) => (
          <motion.span
            key={i}
            className="absolute inset-0 rounded-full border border-cyan-500/40"
            animate={{ scale: [1, 1.9], opacity: [0.5, 0] }}
            transition={{ duration: 1.8, repeat: Infinity, delay: i * 0.6, ease: "easeOut" }}
          />
        ))}
        <motion.span
          className="absolute inset-4 rounded-full border-2 border-transparent border-t-cyan-400 border-r-emerald-500/70"
          animate={{ rotate: 360 }}
          transition={{ duration: 1.4, repeat: Infinity, ease: "linear" }}
        />
        <motion.div animate={{ scale: [1, 1.08, 1], opacity: [0.85, 1, 0.85] }} transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}>
          <Logo className="h-16" />
        </motion.div>
        <div className="absolute top-full mt-6 w-max max-w-[80vw] text-center">
          <p className="font-mono text-xs uppercase tracking-[0.25em] text-cyan-300">{label}</p>
          {detail && <p className="mt-2 font-mono text-[11px] text-muted-foreground">{detail}</p>}
        </div>
      </div>
    </motion.div>
  );
}
