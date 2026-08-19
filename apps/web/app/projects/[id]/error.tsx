"use client";

import {AlertTriangle, RotateCcw} from "lucide-react";
import Link from "next/link";

export default function ProjectError({reset}: {error: Error & {digest?: string}; reset: () => void}) {
  return <main className="route-state"><AlertTriangle size={30} /><p className="eyebrow">Investigation unavailable</p><h1>This project brief could not be rendered.</h1><p>The portfolio remains available. Retry the computed evidence view or return to the queue.</p><div><button type="button" onClick={reset}><RotateCcw size={15} /> Retry</button><Link href="/">Back to portfolio</Link></div></main>;
}
