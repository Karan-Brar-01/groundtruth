"use client";

import {MapboxOverlay} from "@deck.gl/mapbox";
import {GeoJsonLayer, ScatterplotLayer} from "@deck.gl/layers";
import {Map, NavigationControl, type ErrorEvent as MapLibreErrorEvent, type Map as MapLibreMap} from "maplibre-gl";
import {useEffect, useRef, useState} from "react";

import type {InvestigationProject} from "@/lib/investigation-data";

type MapProject = Pick<InvestigationProject, "id" | "name" | "coordinates" | "rgs"> & {geometry?: unknown};

type Props = {
  projects: MapProject[];
  selectedId: string | null;
  onSelect: (id: string) => void;
};

const OPENFREEMAP_STYLE = "https://tiles.openfreemap.org/styles/liberty";
const FALLBACK_STYLE = {
  version: 8 as const,
  sources: {},
  layers: [{id: "fallback-background", type: "background" as const, paint: {"background-color": "#dfe6e0"}}],
};
const PUNJAB_CONTEXT = {
  type: "Feature" as const,
  properties: {},
  geometry: {
    type: "Polygon" as const,
    coordinates: [[
      [75.65, 32.35],
      [75.90, 32.10],
      [76.30, 31.95],
      [76.50, 31.30],
      [76.85, 30.85],
      [76.95, 30.50],
      [76.50, 30.00],
      [75.80, 29.80],
      [75.20, 29.75],
      [74.50, 29.90],
      [73.90, 30.25],
      [74.00, 30.70],
      [74.40, 31.20],
      [74.80, 31.85],
      [75.30, 32.20],
      [75.65, 32.35],
    ]],
  },
};

function scoreColor(score: number, alpha = 230): [number, number, number, number] {
  if (score >= 70) return [238, 92, 72, alpha];
  if (score >= 45) return [232, 169, 62, alpha];
  return [55, 163, 126, alpha];
}

export function PunjabRiskMap({projects, selectedId, onSelect}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const overlayRef = useRef<MapboxOverlay | null>(null);
  const onSelectRef = useRef(onSelect);
  const [loaded, setLoaded] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const [basemapFallback, setBasemapFallback] = useState(false);

  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new Map({
      container: containerRef.current,
      style: OPENFREEMAP_STYLE,
      center: [75.40, 31.05],
      zoom: 6.9,
      minZoom: 5.5,
      maxZoom: 14,
      attributionControl: {compact: true},
    });
    map.addControl(new NavigationControl({showCompass: false}), "top-right");
    const overlay = new MapboxOverlay({interleaved: false, layers: []});
    map.addControl(overlay);
    let hasLoaded = false;
    const handleLoad = () => { hasLoaded = true; setLoaded(true); };
    map.on("load", handleLoad);
    const fallbackTimer = window.setTimeout(() => {
      if (hasLoaded) return;
      setBasemapFallback(true);
      setMapError(null);
      map.setStyle(FALLBACK_STYLE);
      map.once("style.load", handleLoad);
    }, 3500);
    map.on("error", (event: MapLibreErrorEvent) => {
      if (!map.isStyleLoaded() && event.error?.message.toLowerCase().includes("style")) {
        setMapError("The basemap could not be loaded. Project evidence remains available in the review queue.");
      }
    });
    mapRef.current = map;
    overlayRef.current = overlay;
    return () => {
      window.clearTimeout(fallbackTimer);
      mapRef.current = null;
      overlayRef.current = null;
      map.remove();
    };
  }, []);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;
    const features = projects
      .filter((project) => project.geometry)
      .map((project) => ({
        type: "Feature" as const,
        properties: {id: project.id, rgs: project.rgs},
        geometry: project.geometry,
      }));
    overlay.setProps({
      layers: [
        new GeoJsonLayer({
          id: "punjab-context",
          data: PUNJAB_CONTEXT,
          pickable: false,
          stroked: true,
          filled: true,
          getLineColor: [75, 109, 94, 135],
          getFillColor: [244, 246, 241, 155],
          lineWidthMinPixels: 1.5,
        }),
        new GeoJsonLayer({
          id: "project-geometries",
          data: {type: "FeatureCollection", features} as never,
          pickable: true,
          stroked: true,
          filled: true,
          lineWidthMinPixels: 2,
          getLineColor: (feature) => scoreColor(Number(feature.properties?.rgs ?? 0), 210),
          getFillColor: (feature) => scoreColor(Number(feature.properties?.rgs ?? 0), 54),
          getPointRadius: 4200,
          pointRadiusMinPixels: 5,
          onClick: ({object}) => {
            const id = object?.properties?.id;
            if (typeof id === "string") onSelectRef.current(id);
          },
          updateTriggers: {getLineColor: [selectedId], getFillColor: [selectedId]},
        }),
        new ScatterplotLayer<MapProject>({
          id: "project-score-points",
          data: projects,
          pickable: true,
          getPosition: (project) => project.coordinates,
          getRadius: (project) => (project.id === selectedId ? 18000 : 12500),
          radiusMinPixels: 7,
          radiusMaxPixels: 18,
          getFillColor: (project) => scoreColor(project.rgs),
          getLineColor: [250, 249, 244, 255],
          stroked: true,
          lineWidthMinPixels: 2,
          onClick: ({object}) => object && onSelectRef.current(object.id),
          updateTriggers: {getRadius: [selectedId]},
        }),
      ],
      getTooltip: ({object}) => object && "name" in object
        ? {text: `${String(object.name)}\nRGS ${String(object.rgs)} · Select to review`}
        : null,
    });
  }, [projects, selectedId]);

  useEffect(() => {
    const selected = projects.find((project) => project.id === selectedId);
    const map = mapRef.current;
    if (!selected || !map || !loaded) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    map.easeTo({center: selected.coordinates, zoom: Math.max(map.getZoom(), 6.5), duration: reduceMotion ? 0 : 650});
  }, [loaded, projects, selectedId]);

  return (
    <div className="risk-map-shell" aria-label="Interactive map of Punjab projects">
      <div ref={containerRef} className="risk-map" />
      {!loaded && !mapError ? <div className="map-state" role="status"><span className="spinner" />Loading basemap and evidence layer…</div> : null}
      {mapError ? <div className="map-state map-state-error" role="alert">{mapError}</div> : null}
      {loaded && projects.length === 0 ? <div className="map-state">No projects match the current filters.</div> : null}
      <div className="map-legend" aria-label="Reality Gap Score legend">
        <span><i className="legend-low" />Low</span>
        <span><i className="legend-moderate" />Moderate</span>
        <span><i className="legend-high" />High priority</span>
      </div>
      <p className="map-caption">RGS is a review-prioritization signal, not a fraud probability.</p>
      {basemapFallback ? <span className="map-fallback-badge">Basemap unavailable · evidence fallback</span> : null}
    </div>
  );
}

export {PunjabRiskMap as ParaguayRiskMap};
