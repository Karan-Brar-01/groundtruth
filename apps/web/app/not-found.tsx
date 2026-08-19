import {MapPinned} from "lucide-react";
import Link from "next/link";

export default function NotFound() {
  return <main className="route-state"><MapPinned size={32} /><p className="eyebrow">404 · No evidence record</p><h1>That project is not in the review portfolio.</h1><p>Use the ranked portfolio to open one of the available investigations.</p><Link href="/">Return to portfolio</Link></main>;
}
