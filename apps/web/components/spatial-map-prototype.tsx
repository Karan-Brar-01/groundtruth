"use client";

import {useState} from "react";
import {MapPinned} from "lucide-react";

import {
  geometryPath,
  projectPosition,
  relatedProjectIds,
  spatialFeatures,
  spatialFixtureRelations,
} from "@/lib/spatial-demo-data";

export function SpatialMapPrototype() {
  const [selectedId, setSelectedId] = useState("demo-py-003");
  const selected =
    spatialFeatures.find((feature) => feature.properties.projectId === selectedId) ??
    spatialFeatures[0];
  const related = relatedProjectIds(selectedId);
  const relations = spatialFixtureRelations.filter((relation) =>
    relation.projectIds.includes(selectedId),
  );

  return (
    <div className="map-canvas spatial-map-canvas">
      <svg
        className="spatial-map"
        viewBox="0 0 920 390"
        role="img"
        aria-label="Selectable synthetic project geometries with confidence and spatial relations"
      >
        <path className="spatial-country-outline" d="M 84 42 L 720 48 L 835 166 L 778 340 L 420 365 L 132 302 Z" />
        <path className="spatial-river" d="M 190 32 C 240 105 198 198 270 354" />
        {spatialFeatures.map((feature) => {
          const projectId = feature.properties.projectId;
          const active = related.has(projectId);
          const isSelected = projectId === selectedId;
          const className = `spatial-geometry confidence-${feature.confidence.toLowerCase()} ${active ? "is-active" : "is-muted"} ${isSelected ? "is-selected" : ""}`;
          const path = geometryPath(feature.geometry);
          const [pointX, pointY] =
            feature.geometry.type === "Point"
              ? projectPosition(feature.geometry.coordinates)
              : [0, 0];
          return (
            <g
              className={className}
              key={feature.id}
              role="button"
              tabIndex={0}
              aria-label={`Focus ${feature.projectName}, ${feature.confidence} confidence`}
              onClick={() => setSelectedId(projectId)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") setSelectedId(projectId);
              }}
            >
              {path ? (
                <path d={path} />
              ) : (
                <circle cx={pointX} cy={pointY} r={isSelected ? 10 : 7} />
              )}
            </g>
          );
        })}
      </svg>

      <div className="spatial-map-controls">
        <label>
          <span>Project geometry</span>
          <select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>
            {spatialFeatures.map((feature) => (
              <option key={feature.id} value={feature.properties.projectId}>
                {feature.properties.projectId.toUpperCase()} · {feature.confidence}
              </option>
            ))}
          </select>
        </label>
      </div>

      <aside className="spatial-map-inspector" aria-live="polite">
        <div className="spatial-inspector-title">
          <MapPinned size={14} />
          <span>{selected.geometry.type}</span>
          <strong className={`confidence-chip confidence-${selected.confidence.toLowerCase()}`}>
            {selected.confidence}
          </strong>
        </div>
        <h3>{selected.projectName}</h3>
        <dl>
          <div><dt>Source</dt><dd>{selected.properties.geometrySource.replaceAll("_", " ")}</dd></div>
          <div><dt>Method</dt><dd>{selected.properties.locationMethod.replaceAll("_", " ")}</dd></div>
          <div><dt>Review</dt><dd>{selected.properties.reviewStatus.replaceAll("_", " ")}</dd></div>
          <div><dt>Original text</dt><dd>{selected.properties.originalLocationText}</dd></div>
        </dl>
        {relations.length > 0 ? (
          <div className="spatial-relations">
            {relations.map((relation) => (
              <div key={relation.id}>
                <span>{relation.types.join(" · ")}</span>
                <strong>{relation.metric}</strong>
              </div>
            ))}
          </div>
        ) : (
          <p className="spatial-no-relation">No qualifying fixture relation for this geometry.</p>
        )}
        {!selected.automaticAnalysisEligible && (
          <p className="spatial-low-note">Coarse LOW-confidence geometry is shown for review but excluded from automatic spatial mining.</p>
        )}
      </aside>

      <div className="map-legend spatial-map-legend">
        <span><i className="legend-dot confidence-high" /> High confidence</span>
        <span><i className="legend-dot confidence-medium" /> Medium confidence</span>
        <span><i className="legend-dot confidence-low" /> Low · review only</span>
      </div>
      <div className="coordinate-readout">EPSG:4326 DISPLAY · EPSG:32721 ANALYSIS · SYNTHETIC</div>
    </div>
  );
}
