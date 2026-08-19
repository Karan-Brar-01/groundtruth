"use client";

import {CloudSun, ImageIcon, Network, Play, ScanSearch} from "lucide-react";
import {useState} from "react";

import {formatMonth, type InvestigationProject} from "@/lib/investigation-data";

const satelliteTiles = Array.from({length: 24}, (_, index) => index);

export function SatelliteEvidencePanel({project}: {project: InvestigationProject}) {
  const [frameIndex, setFrameIndex] = useState(Math.max(0, project.satelliteFrames.length - 1));
  const frame = project.satelliteFrames[frameIndex];
  if (!frame) return <div className="empty-state"><ImageIcon size={24} /><h3>No satellite composites</h3><p>No quality-qualified observations are available for this project.</p></div>;
  return (
    <section className="evidence-card satellite-panel">
      <div className="section-heading"><div><p className="eyebrow"><CloudSun size={13} /> Physical evidence</p><h2>Composite explorer</h2></div><span className="quality-badge">{Math.round(frame.quality * 100)}% quality</span></div>
      <div className="satellite-frame" aria-label={`Deterministic composite representation for ${formatMonth(frame.date)}`}>
        <div className="satellite-grid" style={{"--activity": frame.activity, "--vegetation": frame.vegetation} as React.CSSProperties}>
          {satelliteTiles.map((tile) => <span key={tile} style={{"--tile": tile} as React.CSSProperties} />)}
          <i className="corridor-trace" />
        </div>
        <span className="frame-date">S2 composite · {formatMonth(frame.date)}</span>
        <span className="frame-north">N ↑</span>
      </div>
      <div className="frame-controls">
        <button type="button" onClick={() => setFrameIndex((index) => (index + 1) % project.satelliteFrames.length)} aria-label="Advance to next composite"><Play size={15} /></button>
        <label><span><strong>{formatMonth(frame.date)}</strong><small>{frameIndex + 1} of {project.satelliteFrames.length}</small></span><input type="range" min="0" max={project.satelliteFrames.length - 1} value={frameIndex} onChange={(event) => setFrameIndex(Number(event.target.value))} aria-label="Satellite composite month" /></label>
      </div>
      <div className="snapshot-metrics"><span><small>Activity</small><strong>{frame.activity.toFixed(2)}</strong></span><span><small>Vegetation</small><strong>{frame.vegetation.toFixed(2)}</strong></span><span><small>Built surface</small><strong>{frame.builtSurface.toFixed(2)}</strong></span></div>
      <p className="panel-note">Visual treatment is a deterministic fixture preview of aggregate Sentinel-2 features, not stored raw imagery.</p>
    </section>
  );
}

export function PhysicalChangeChart({project}: {project: InvestigationProject}) {
  const points = project.satelliteFrames;
  const max = Math.max(...points.map((point) => point.activity), 0.01);
  const path = points.map((point, index) => {
    const x = 40 + (index / Math.max(1, points.length - 1)) * 520;
    const y = 170 - (point.activity / max) * 120;
    return `${index === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");
  const area = `${path} L 560 170 L 40 170 Z`;
  return (
    <section className="evidence-card change-panel">
      <div className="section-heading"><div><p className="eyebrow"><ScanSearch size={13} /> Derived time series</p><h2>Physical-change pulse</h2></div><strong>{project.temporal.activityMagnitude.toFixed(2)} <small>magnitude</small></strong></div>
      <svg viewBox="0 0 600 220" className="change-chart" role="img" aria-label="Physical activity magnitude over time">
        <defs><linearGradient id={`area-${project.id}`} x1="0" y1="0" x2="0" y2="1"><stop stopColor="#e1604a" stopOpacity=".34"/><stop offset="1" stopColor="#e1604a" stopOpacity="0"/></linearGradient></defs>
        {[50, 90, 130, 170].map((y) => <line key={y} x1="40" x2="560" y1={y} y2={y} className="chart-gridline" />)}
        <path d={area} fill={`url(#area-${project.id})`} />
        <path d={path} className="change-line" />
        {points.map((point, index) => <circle key={point.date} cx={40 + (index / Math.max(1, points.length - 1)) * 520} cy={170 - (point.activity / max) * 120} r={point.activity > max * .65 ? 5 : 3} className="change-dot"><title>{`${formatMonth(point.date)}: ${point.activity.toFixed(2)}`}</title></circle>)}
        <text x="40" y="202" className="chart-label">{formatMonth(points[0]?.date ?? "2024-01-01")}</text><text x="560" y="202" textAnchor="end" className="chart-label">{formatMonth(points.at(-1)?.date ?? "2024-12-01")}</text>
      </svg>
      <div className="chart-stats"><span><small>First change</small><strong>{project.temporal.firstMeaningfulChange ? formatMonth(project.temporal.firstMeaningfulChange) : "None"}</strong></span><span><small>Change points</small><strong>{project.temporal.changePoints.filter((point) => point.meaningful).length}</strong></span><span><small>Pre-start share</small><strong>{Math.round(project.temporal.preStartChange * 100)}%</strong></span></div>
    </section>
  );
}

export function RelationshipGraph({project}: {project: InvestigationProject}) {
  const recurring = project.components.network >= 70;
  const nodes = [
    {id: "agency", label: "Roads agency", x: 90, y: 130, kind: "agency"},
    {id: "project", label: "Selected project", x: 270, y: 70, kind: "project"},
    {id: "supplier", label: project.contractor, x: 450, y: 130, kind: "supplier"},
    {id: "peer", label: recurring ? "Recurring bidder group" : "Peer bidder", x: 270, y: 210, kind: "bidder"},
  ];
  return (
    <section className="evidence-card relationship-panel">
      <div className="section-heading"><div><p className="eyebrow"><Network size={13} /> Procurement relationships</p><h2>Project–organization graph</h2></div><span>{recurring ? "Recurring group observed" : "No recurring group signal"}</span></div>
      <svg viewBox="0 0 540 280" className="relationship-graph" role="img" aria-label={`Relationship graph for ${project.name}`}>
        <line x1="90" y1="130" x2="270" y2="70" className="graph-edge" /><line x1="270" y1="70" x2="450" y2="130" className="graph-edge graph-edge-award" /><line x1="270" y1="70" x2="270" y2="210" className="graph-edge" />
        {recurring ? <path d="M 450 130 Q 390 245 270 210" className="graph-edge graph-edge-repeat" /> : null}
        {nodes.map((node) => <g key={node.id} transform={`translate(${node.x} ${node.y})`}><circle r={node.kind === "project" ? 31 : 25} className={`graph-node graph-node-${node.kind}`} /><text y={node.kind === "project" ? 4 : 3} className="graph-node-code">{node.kind === "project" ? "P" : node.kind.charAt(0).toUpperCase()}</text><text y={node.kind === "project" ? 51 : 45} className="graph-node-label" textAnchor="middle">{node.label.length > 24 ? `${node.label.slice(0, 22)}…` : node.label}</text></g>)}
      </svg>
      <div className="graph-legend"><span><i className="edge-issued" />Issued / bid</span><span><i className="edge-award" />Award</span>{recurring ? <span><i className="edge-repeat" />Repeated co-bid evidence</span> : null}</div>
      <p className="panel-note">Relationships show observed tender participation. Repetition alone does not imply coordination or collusion.</p>
    </section>
  );
}
