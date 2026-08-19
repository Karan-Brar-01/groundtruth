"use client";

import {useState} from "react";
import {GitBranch, Info} from "lucide-react";

import {
  networkEdges,
  networkNodes,
  networkViewForSelection,
  type NetworkEdgeKind,
  type NetworkNodeKind,
} from "@/lib/network-demo-data";

const edgeLabels: Record<NetworkEdgeKind, string> = {
  bid: "Bid on",
  award: "Awarded",
  issued: "Issued",
  "co-bid": "Same tender",
};

const nodeLabels: Record<NetworkNodeKind, string> = {
  agency: "Agency",
  bidder: "Bidder",
  project: "Project",
  supplier: "Supplier",
};

export function NetworkPrototype() {
  const [selectedId, setSelectedId] = useState("supplier-abc");
  const selected = networkNodes.find((node) => node.id === selectedId) ?? networkNodes[0];
  const view = networkViewForSelection(selectedId);
  const relatedEdges = networkEdges.filter((edge) => view.edgeIds.has(edge.id));
  const nodeById = new Map(networkNodes.map((node) => [node.id, node]));

  return (
    <section className="network-panel panel" aria-labelledby="network-title">
      <div className="panel-heading network-heading">
        <div>
          <p className="eyebrow">Network evidence · prototype</p>
          <h2 id="network-title">Procurement relationships</h2>
        </div>
        <label className="network-selector">
          <span>Focus project or organization</span>
          <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
            {networkNodes.map((node) => (
              <option key={node.id} value={node.id}>
                {nodeLabels[node.kind]} · {node.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="network-layout">
        <div className="network-canvas">
          <svg viewBox="0 0 1060 300" role="img" aria-label="Interactive synthetic procurement relationship network">
            <g className="network-edge-layer">
              {networkEdges.map((edge) => {
                const source = nodeById.get(edge.source);
                const target = nodeById.get(edge.target);
                if (!source || !target) return null;
                const active = view.edgeIds.has(edge.id);
                return (
                  <line
                    className={`network-edge edge-${edge.kind} ${active ? "is-active" : "is-muted"}`}
                    key={edge.id}
                    x1={source.x}
                    y1={source.y}
                    x2={target.x}
                    y2={target.y}
                    strokeWidth={edge.kind === "co-bid" ? 1 + edge.weight * 1.5 : 1.25}
                  />
                );
              })}
            </g>
            <g className="network-node-layer">
              {networkNodes.map((node) => {
                const active = view.nodeIds.has(node.id);
                const isSelected = selectedId === node.id;
                return (
                  <g
                    className={`network-node node-${node.kind} ${active ? "is-active" : "is-muted"} ${isSelected ? "is-selected" : ""}`}
                    key={node.id}
                    role="button"
                    tabIndex={0}
                    aria-label={`Focus ${nodeLabels[node.kind]} ${node.label}`}
                    onClick={() => setSelectedId(node.id)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") setSelectedId(node.id);
                    }}
                  >
                    {node.kind === "project" ? (
                      <rect x={node.x - 36} y={node.y - 20} width="72" height="40" rx="3" />
                    ) : (
                      <circle cx={node.x} cy={node.y} r={isSelected ? 25 : 21} />
                    )}
                    <text x={node.x} y={node.y + 4}>{node.shortLabel}</text>
                  </g>
                );
              })}
            </g>
          </svg>
          <div className="network-legend" aria-label="Network legend">
            <span><i className="node-key agency" /> Agency</span>
            <span><i className="node-key project" /> Project</span>
            <span><i className="node-key supplier" /> Supplier / bidder</span>
            <span><i className="edge-key cobid" /> Weighted same-tender edge</span>
          </div>
        </div>

        <aside className="network-inspector" aria-live="polite">
          <div className="network-inspector-title">
            <GitBranch size={15} aria-hidden="true" />
            <span>{nodeLabels[selected.kind]}</span>
          </div>
          <h3>{selected.label}</h3>
          <div className="network-stats">
            <div><span>Degree</span><strong>{selected.degree}</strong></div>
            <div><span>Weighted degree</span><strong>{selected.weightedDegree}</strong></div>
            <div><span>PageRank</span><strong>{selected.pagerank.toFixed(3)}</strong></div>
            <div><span>Community</span><strong>{selected.community ?? "—"}</strong></div>
          </div>
          <p className="network-evidence-heading">Connected evidence</p>
          <ul className="network-evidence-list">
            {relatedEdges.map((edge) => {
              const counterpartId = edge.source === selectedId ? edge.target : edge.source;
              const counterpart = nodeById.get(counterpartId);
              return (
                <li key={edge.id}>
                  <span>{edgeLabels[edge.kind]} · {counterpart?.shortLabel}</span>
                  <strong>{edge.kind === "co-bid" ? `${edge.weight} tenders` : edge.projectIds[0]}</strong>
                  <small>{edge.evidence}</small>
                </li>
              );
            })}
          </ul>
          <p className="network-caution"><Info size={13} /> Repeated appearances are descriptive review evidence, not proof of improper conduct.</p>
        </aside>
      </div>
    </section>
  );
}
