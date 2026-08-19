"use client";

import {Activity, ArrowRight, Database, Filter, MapPinned, Search, ShieldCheck, X} from "lucide-react";
import Link from "next/link";
import {useCallback, useEffect, useRef, useState} from "react";

import {ParaguayRiskMap} from "@/components/paraguay-risk-map";
import {
  evidenceKeys,
  formatEvidenceLabel,
  type EvidenceKey,
} from "@/lib/investigation-data";
import type {PortfolioProject} from "@/lib/portfolio-project";

type RiskFilter = "all" | "high" | "moderate" | "low";

const money = new Intl.NumberFormat("en-US", {style: "currency", currency: "USD", maximumFractionDigits: 0});
const formatMoney = (value: number | null) => value === null ? "Not available" : money.format(value);

const PAGE_SIZE = 12;

export function DashboardShell({initialProjects, initialTotal, demoMode}: {initialProjects: PortfolioProject[]; initialTotal: number; demoMode: boolean}) {
  const [projects, setProjects] = useState(initialProjects);
  const [total, setTotal] = useState(initialTotal);
  const [query, setQuery] = useState("");
  const [risk, setRisk] = useState<RiskFilter>("all");
  const [evidence, setEvidence] = useState<"all" | EvidenceKey>("all");
  const [selectedId, setSelectedId] = useState<string | null>(initialProjects[0]?.id ?? null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [retryNonce, setRetryNonce] = useState(0);
  const searchRef = useRef<HTMLInputElement>(null);
  const firstQuery = useRef(true);

  const selected = projects.find((project) => project.id === selectedId) ?? projects[0] ?? null;
  const highCount = projects.filter((project) => project.status === "high").length;
  const averageScore = Math.round(projects.reduce((total, project) => total + project.rgs, 0) / Math.max(1, projects.length));
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const selectProject = useCallback((id: string) => {
    setSelectedId(id);
    window.requestAnimationFrame(() => document.getElementById(`queue-${id}`)?.scrollIntoView({block: "nearest", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"}));
  }, []);

  useEffect(() => {
    if (firstQuery.current) {
      firstQuery.current = false;
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setLoadError(null);
      const params = new URLSearchParams({page: String(page), pageSize: String(PAGE_SIZE)});
      if (query.trim()) params.set("search", query.trim());
      if (risk !== "all") params.set("risk", risk);
      if (evidence !== "all") params.set("evidence", evidence);
      try {
        const response = await fetch(`/api/projects?${params}`, {signal: controller.signal});
        if (!response.ok) throw new Error("The curated project query is temporarily unavailable.");
        const result = await response.json() as {items: PortfolioProject[]; total: number};
        setProjects(result.items);
        setTotal(result.total);
        setSelectedId((current) => result.items.some((item) => item.id === current) ? current : result.items[0]?.id ?? null);
      } catch (error) {
        if (!controller.signal.aborted) setLoadError(error instanceof Error ? error.message : "Unable to load projects.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 220);
    return () => {window.clearTimeout(timer); controller.abort();};
  }, [evidence, page, query, retryNonce, risk]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
      if (event.key === "Escape" && document.activeElement === searchRef.current) {
        setQuery("");
        searchRef.current?.blur();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <main className="app-shell">
      <header className="app-header">
        <Link className="wordmark" href="/" aria-label="GROUNDTRUTH dashboard">
          <span className="wordmark-symbol" aria-hidden="true"><span /></span>
          <span>GROUNDTRUTH</span>
          <small>Evidence intelligence</small>
        </Link>
        <div className="header-meta">
          <span className="live-badge"><i />{demoMode ? "Synthetic demo" : "Published data"}</span>
          <Link href="/methodology">Methodology</Link>
          <Link href="/api/health">System status</Link>
        </div>
      </header>

      <section className="dashboard-intro">
        <div>
          <p className="eyebrow">Paraguay · public works review</p>
          <h1>Where the record and reality diverge.</h1>
          <p>Five independent evidence views, fused transparently into a queue for human review.</p>
        </div>
        <div className="intro-stamp" aria-label="Analysis metadata">
          <span>Scoring model</span>
          <strong>RGS v1</strong>
          <small>{demoMode ? "Computed 01 Jan 2025" : "Current published run"}</small>
        </div>
      </section>

      <aside className="public-disclaimer"><ShieldCheck size={15} /><strong>Investigative signals, not findings.</strong><span>GROUNDTRUTH identifies patterns for human review and does not determine fraud, collusion, intent, or wrongdoing.</span><Link href="/methodology">Read methodology <ArrowRight size={13} /></Link></aside>

      <section className="control-bar" aria-label="Project filters">
        <label className="dashboard-search">
          <Search size={17} aria-hidden="true" />
          <span className="sr-only">Search projects, contractors, or departments</span>
          <input ref={searchRef} value={query} onChange={(event) => {setQuery(event.target.value); setPage(1);}} type="search" placeholder="Search project, contractor, department…" />
          {query ? <button onClick={() => {setQuery(""); setPage(1);}} aria-label="Clear search" type="button"><X size={15} /></button> : <kbd>⌘ K</kbd>}
        </label>
        <div className="filter-group" aria-label="Risk level">
          <Filter size={15} aria-hidden="true" />
          {(["all", "high", "moderate", "low"] as RiskFilter[]).map((value) => (
            <button key={value} type="button" aria-pressed={risk === value} onClick={() => {setRisk(value); setPage(1);}}>{value === "all" ? "All risk" : value}</button>
          ))}
        </div>
        <label className="evidence-filter">
          <span>Lead evidence</span>
          <select value={evidence} onChange={(event) => {setEvidence(event.target.value as "all" | EvidenceKey); setPage(1);}}>
            <option value="all">All views</option>
            {evidenceKeys.map((key) => <option key={key} value={key}>{formatEvidenceLabel(key)}</option>)}
          </select>
        </label>
      </section>

      <section className="dashboard-grid">
        <article className="map-card surface-card">
          <div className="card-heading map-card-heading">
            <div><p className="eyebrow"><MapPinned size={13} /> Investigation surface</p><h2>Reality Gap project layer</h2></div>
            <span>{projects.length} of {total} visible</span>
          </div>
          <ParaguayRiskMap projects={projects} selectedId={selected?.id ?? null} onSelect={selectProject} />
        </article>

        <aside className="selected-card surface-card" aria-live="polite">
          {selected ? (
            <>
              <div className="selected-topline"><span className={`risk-label risk-${selected.status}`}>{selected.status === "high" ? "High-priority review" : `${selected.status} priority`}</span><span>{selected.department}</span></div>
              <p className="project-id">{selected.id.toUpperCase()}</p>
              <h2>{selected.name}</h2>
              <p className="selected-reason">{selected.reason}</p>
              <div className="score-lockup">
                <div className={`score-ring score-ring-${selected.status}`} style={{"--score": `${selected.rgs * 3.6}deg`} as React.CSSProperties}><strong>{selected.rgs}</strong><span>RGS</span></div>
                <div><span>Primary evidence</span><strong>{formatEvidenceLabel(selected.primaryEvidence)}</strong><small>{selected.contractor}</small></div>
              </div>
              <div className="mini-components">
                {evidenceKeys.map((key) => <div key={key}><span>{formatEvidenceLabel(key)}</span><i><b style={{width: `${selected.components[key]}%`}} /></i><strong>{selected.components[key]}</strong></div>)}
              </div>
              <div className="selected-facts"><span><small>Contract</small><strong>{formatMoney(selected.contractValueUsd)}</strong></span><span><small>Location</small><strong>{selected.location.confidence} confidence</strong></span></div>
              <Link className="primary-action" href={`/projects/${selected.id}`}>Open investigation <ArrowRight size={16} /></Link>
            </>
          ) : <div className="empty-state"><Search size={24} /><h2>No matching projects</h2><p>Clear or broaden the filters to restore the investigation layer.</p><button type="button" onClick={() => {setQuery(""); setRisk("all"); setEvidence("all"); setPage(1);}}>Clear filters</button></div>}
        </aside>
      </section>

      <section className="metric-strip" aria-label="Analytical summary">
        <div><Database size={17} /><span><small>Portfolio</small><strong>{total} projects</strong></span></div>
        <div><ShieldCheck size={17} /><span><small>High-priority review</small><strong>{highCount} {highCount === 1 ? "project" : "projects"}</strong></span></div>
        <div><Activity size={17} /><span><small>Mean RGS</small><strong>{averageScore} / 100</strong></span></div>
        <div><span className="evidence-pips" aria-hidden="true">{evidenceKeys.map((key) => <i key={key} />)}</span><span><small>Independent evidence</small><strong>5 views</strong></span></div>
        <p>Anomalies are investigative signals, not findings of wrongdoing.</p>
      </section>

      <section className="queue-card surface-card" aria-busy={loading}>
        <div className="card-heading queue-heading"><div><p className="eyebrow">Ranked investigation queue</p><h2>Projects requiring context</h2></div><p>Select any row to synchronize the map and project brief.</p></div>
        {loadError ? <div className="query-error" role="alert">{loadError} <button type="button" onClick={() => setRetryNonce((value) => value + 1)}>Retry</button></div> : null}
        {loading ? <div className="query-loading" role="status"><span className="spinner" />Refreshing precomputed results…</div> : null}
        {projects.length ? <div className="investigation-table-wrap"><table className="investigation-table">
          <thead><tr><th>Rank</th><th>Project</th><th>Lead signal</th><th>Contract</th><th>Evidence profile</th><th>RGS</th><th><span className="sr-only">Open</span></th></tr></thead>
          <tbody>{projects.map((project, index) => {
            const rank = (page - 1) * PAGE_SIZE + index + 1;
            return <tr id={`queue-${project.id}`} key={project.id} className={selected?.id === project.id ? "is-selected" : undefined}>
              <td><button className="row-select" type="button" onClick={() => selectProject(project.id)} aria-label={`Select ${project.name}`}>{String(rank).padStart(2, "0")}</button></td>
              <td><button className="project-cell" type="button" onClick={() => selectProject(project.id)}><strong>{project.name}</strong><span>{project.contractor} · {project.department}</span></button></td>
              <td><span className={`signal-tag signal-${project.primaryEvidence}`}>{formatEvidenceLabel(project.primaryEvidence)}</span></td>
              <td>{formatMoney(project.contractValueUsd)}</td>
              <td><span className="evidence-profile" aria-label={`Procurement ${project.components.procurement}, network ${project.components.network}, temporal ${project.components.temporal}, physical ${project.components.physical}, spatial ${project.components.spatial}`}>{evidenceKeys.map((key) => <i key={key} style={{height: `${Math.max(4, project.components[key] * 0.28)}px`}} />)}</span></td>
              <td><strong className={`table-score score-${project.status}`}>{project.rgs}</strong></td>
              <td><Link className="row-link" href={`/projects/${project.id}`} aria-label={`Open investigation for ${project.name}`}><ArrowRight size={16} /></Link></td>
            </tr>;
          })}</tbody>
        </table></div> : <div className="empty-state queue-empty"><Search size={24} /><h3>No projects match</h3><p>Try a different search term or risk band.</p></div>}
        <nav className="pagination" aria-label="Investigation queue pages"><span>Page {page} of {totalPages}</span><div><button type="button" disabled={page <= 1 || loading} onClick={() => setPage((value) => Math.max(1, value - 1))}>Previous</button><button type="button" disabled={page >= totalPages || loading} onClick={() => setPage((value) => Math.min(totalPages, value + 1))}>Next</button></div></nav>
      </section>
    </main>
  );
}
