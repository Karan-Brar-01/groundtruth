import {ArrowLeft, Database, Layers3, Scale, ShieldCheck} from "lucide-react";
import type {Metadata} from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Methodology & limitations",
  description: "How GROUNDTRUTH constructs evidence views, Reality Gap Scores, and review limitations.",
  alternates: {canonical: "/methodology"},
};

const components = [
  ["Procurement", "Tender timing, bidder participation, concentration, amendments, delays, and versioned statistical baselines."],
  ["Network", "Observed bids, awards, agencies, repeated co-bidding, concentration, PageRank, and recurring groups."],
  ["Temporal", "The offset between administrative milestones and the first quality-qualified physical-change signal."],
  ["Physical", "Aggregate Sentinel-2-derived feature changes, magnitude, duration, and unlabeled development signatures."],
  ["Spatial", "Reviewed overlap, near-duplicate footprints, repeated corridors, and proximity among qualified geometries."],
] as const;

export default function MethodologyPage() {
  return <main className="methodology-shell">
    <nav className="methodology-nav"><Link href="/"><ArrowLeft size={15} /> Portfolio</Link><span>GROUNDTRUTH / Methodology</span></nav>
    <header className="methodology-hero"><p className="eyebrow">Transparent by design</p><h1>Evidence for review,<br />not a verdict.</h1><p>GROUNDTRUTH compares public administrative records with independent relational, spatial, and physical evidence. Its outputs help prioritize limited review capacity. They do not establish misconduct.</p></header>
    <section className="methodology-warning"><ShieldCheck size={22} /><div><strong>Anomalies are investigative signals, not findings of wrongdoing.</strong><p>High scores can have ordinary explanations, including incomplete records, legitimate procurement structures, seasonal land change, imprecise geometry, or missing observations. Every signal requires source-level human review.</p></div></section>
    <section className="methodology-section"><div className="methodology-title"><Layers3 size={18} /><p className="eyebrow">Five evidence views</p><h2>Kept separate before fusion</h2></div><div className="methodology-components">{components.map(([title, description], index) => <article key={title}><span>{String(index + 1).padStart(2, "0")}</span><h3>{title}</h3><p>{description}</p></article>)}</div></section>
    <section className="methodology-split"><article><Scale size={18} /><p className="eyebrow">Reality Gap Score</p><h2>A configurable weighted ensemble</h2><p>RGS combines normalized component scores using versioned weights. Missing views are not treated as adverse evidence; observed weights are renormalized, and fewer than three views produce no total. RGS is not a probability of fraud.</p><code>RGS = Σ(component score × effective weight)</code></article><article><Database size={18} /><p className="eyebrow">Provenance</p><h2>Precomputed, versioned, reproducible</h2><p>The public website reads curated PostgreSQL views. Procurement ingestion, entity resolution, graph mining, spatial analysis, satellite aggregation, and scoring run offline. Raw records remain internal, while published evidence retains source and pipeline versions.</p></article></section>
    <section className="methodology-limitations"><p className="eyebrow">Known limitations</p><h2>What the interface cannot tell you</h2><ul><li>Scores are relative to the analyzed cohort and model version; they are not comparable across every run.</li><li>Optical satellite evidence is affected by cloud, shadow, vegetation, water, seasonality, sensor coverage, and AOI quality.</li><li>Repeated bidding and concentrated supplier–agency relationships can occur for legitimate market reasons.</li><li>Administrative-region text is not converted into invented exact coordinates; low-confidence geometry is excluded from automatic spatial mining.</li><li>Public records may be incomplete, delayed, amended, duplicated, or inconsistent across providers.</li><li>Thresholds and weights are engineering baselines until calibrated against independently reviewed outcomes.</li></ul></section>
  </main>;
}
