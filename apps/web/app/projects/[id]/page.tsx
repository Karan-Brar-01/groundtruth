import {ArrowLeft, CalendarDays, Database, ExternalLink, FileSearch, MapPin, ShieldAlert} from "lucide-react";
import type {Metadata} from "next";
import Link from "next/link";
import {notFound} from "next/navigation";

import {PhysicalChangeChart, RelationshipGraph, SatelliteEvidencePanel} from "@/components/project-evidence-panels";
import {RealityGapTimeline} from "@/components/reality-gap-timeline";
import {evidenceKeys, formatEvidenceLabel} from "@/lib/investigation-data";
import {getPortfolioProject} from "@/lib/portfolio-service";

const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD", maximumFractionDigits: 0});
const date = new Intl.DateTimeFormat("en-US", {day: "2-digit", month: "short", year: "numeric", timeZone: "UTC"});

type PageProps = {params: Promise<{id: string}>};

export const dynamic = "force-dynamic";

export async function generateMetadata({params}: PageProps): Promise<Metadata> {
  const {id} = await params;
  const project = await getPortfolioProject(id);
  return project ? {title: project.name, description: `Evidence-based review brief with Reality Gap Score ${project.rgs}.`} : {title: "Project not found"};
}

export default async function ProjectPage({params}: PageProps) {
  const {id} = await params;
  const project = await getPortfolioProject(id);
  if (!project) notFound();

  return (
    <main className="project-shell">
      <header className="project-nav">
        <Link href="/" className="back-link"><ArrowLeft size={16} /> Portfolio</Link>
        <Link className="wordmark compact-wordmark" href="/"><span className="wordmark-symbol" aria-hidden="true"><span /></span><span>GROUNDTRUTH</span></Link>
        <span className="project-nav-id"><Link href="/methodology">Methodology</Link> · {project.id.toUpperCase()}</span>
      </header>

      <section className="project-hero">
        <div className="project-hero-copy">
          <div className="hero-kicker"><span className={`risk-label risk-${project.status}`}>{project.status === "high" ? "High-priority review" : `${project.status} priority`}</span><span><MapPin size={13} /> {project.department}, Punjab, India</span></div>
          <h1>{project.name}</h1>
          <p>{project.reason}</p>
          <dl className="hero-facts"><div><dt>Contractor</dt><dd>{project.contractor}</dd></div><div><dt>Contract value</dt><dd>{money.format(project.contractValueUsd)}</dd></div><div><dt>Analysis ID</dt><dd>{project.analysisId}</dd></div></dl>
        </div>
        <div className="hero-score-panel">
          <div className={`hero-score score-${project.status}`}><span>Reality Gap Score</span><strong>{project.rgs}</strong><small>/ 100</small></div>
          <p><ShieldAlert size={15} /> Review-prioritization score — not a fraud probability.</p>
        </div>
      </section>

      <section className="component-breakdown" aria-label="RGS component breakdown">
        <div><p className="eyebrow">Independent evidence views</p><h2>What contributes to this score</h2></div>
        <div className="component-cards">{evidenceKeys.map((key) => <article key={key} className={key === project.primaryEvidence ? "is-primary" : undefined}><span>{formatEvidenceLabel(key)}</span><strong>{project.components[key]}</strong><i><b style={{width: `${project.components[key]}%`}} /></i>{key === project.primaryEvidence ? <small>Lead signal</small> : null}</article>)}</div>
      </section>

      <RealityGapTimeline project={project} />

      <section className="evidence-layout">
        <SatelliteEvidencePanel project={project} />
        <PhysicalChangeChart project={project} />
        <RelationshipGraph project={project} />
        <section className="evidence-card overlap-panel">
          <div className="section-heading"><div><p className="eyebrow"><MapPin size={13} /> Spatial evidence</p><h2>Overlap context</h2></div><span className={`confidence-chip confidence-${project.location.confidence.toLowerCase()}`}>{project.location.confidence} confidence</span></div>
          {project.overlapEvidence.length ? <div className="overlap-list">{project.overlapEvidence.map((item) => <article key={item.relatedProjectId}><span className="overlap-icon"><MapPin size={17} /></span><div><strong>{item.types.join(" + ")}</strong><p>{item.relatedProjectName}</p><small>{item.metric}</small></div><Link href={`/projects/${item.relatedProjectId}`} aria-label={`Review ${item.relatedProjectName}`}><ExternalLink size={15} /></Link></article>)}</div> : <div className="empty-state compact-empty"><MapPin size={22} /><h3>No elevated overlap relation</h3><p>No high-overlap, duplicate-footprint, repeated-corridor, or nearby-project rule was retained for this geometry.</p></div>}
          <dl className="location-evidence"><div><dt>Method</dt><dd>{project.location.method.replaceAll("_", " ")}</dd></div><div><dt>Review status</dt><dd>{project.location.reviewStatus.replaceAll("_", " ")}</dd></div><div><dt>Source text</dt><dd>{project.location.originalText}</dd></div></dl>
        </section>
      </section>

      <section className="why-flagged surface-card">
        <div className="section-heading"><div><p className="eyebrow"><FileSearch size={13} /> Structured explanation</p><h2>Why this project is prioritized</h2></div><span>{project.explanations.length} explanation {project.explanations.length === 1 ? "code" : "codes"}</span></div>
        <div className="explanation-grid">{project.explanations.map((explanation, index) => <article key={explanation.code}><span className="explanation-number">{String(index + 1).padStart(2, "0")}</span><div><p>{explanation.code.replaceAll("_", " ")}</p><h3>{explanation.message}</h3><span>{formatEvidenceLabel((evidenceKeys.includes(explanation.component as (typeof evidenceKeys)[number]) ? explanation.component : "procurement") as (typeof evidenceKeys)[number])} evidence · severity {Math.round(explanation.severity * 100)}%</span></div></article>)}</div>
      </section>

      <section className="provenance-grid">
        <article><div className="section-heading"><div><p className="eyebrow"><Database size={13} /> Traceability</p><h2>Source & provenance</h2></div></div><dl><div><dt>Project fixture</dt><dd>fixtures/demo/projects.json</dd></div><div><dt>Physical observations</dt><dd>fixtures/demo/dma-physical-profiles.json</dd></div><div><dt>Score artifact</dt><dd>db_reality_gap_scores.json</dd></div><div><dt>Scoring version</dt><dd>{project.scoringVersion}</dd></div><div><dt>Calculated</dt><dd>{date.format(new Date(project.calculatedAt))}</dd></div><div><dt>Geometry source</dt><dd>{project.location.source}</dd></div></dl></article>
        <article><div className="section-heading"><div><p className="eyebrow"><CalendarDays size={13} /> Interpretation boundary</p><h2>Limitations</h2></div></div><ul><li>All records on this page are deterministic synthetic fixtures.</li><li>RGS ranks items for contextual review; it is not a probability or legal conclusion.</li><li>Optical signals can be affected by cloud, seasonality, vegetation, water, and AOI quality.</li><li>Network recurrence and spatial proximity have ordinary explanations and require source review.</li><li>Thresholds and ensemble weights are engineering baselines, not calibrated outcomes.</li></ul></article>
      </section>
    </main>
  );
}
