import {formatMonth, type InvestigationProject} from "@/lib/investigation-data";

function utc(date: string): number {
  return new Date(`${date}T00:00:00Z`).getTime();
}

function timelinePosition(date: string, start: number, end: number): number {
  return 86 + ((utc(date) - start) / Math.max(1, end - start)) * 828;
}

export function RealityGapTimeline({project}: {project: InvestigationProject}) {
  const dates = [
    project.temporal.administrativeStart,
    project.temporal.administrativeEnd,
    ...project.temporal.changePoints.map((point) => point.date),
  ];
  const start = Math.min(...dates.map(utc));
  const end = Math.max(...dates.map(utc));
  const adminStartX = timelinePosition(project.temporal.administrativeStart, start, end);
  const adminEndX = timelinePosition(project.temporal.administrativeEnd, start, end);
  const firstActivityX = project.temporal.firstMeaningfulChange
    ? timelinePosition(project.temporal.firstMeaningfulChange, start, end)
    : null;
  const offset = project.temporal.activityStartOffsetDays;
  const deltaStart = Math.min(adminStartX, firstActivityX ?? adminStartX);
  const deltaWidth = Math.abs((firstActivityX ?? adminStartX) - adminStartX);

  const physicalPath = project.temporal.changePoints.map((point, index) => {
    const x = timelinePosition(point.date, start, end);
    const y = 209 - Math.min(58, point.magnitude * 105);
    return `${index === 0 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");

  return (
    <figure className="timeline-figure">
      <div className="section-heading"><div><p className="eyebrow">Administrative record × observed change</p><h2>Reality Gap Timeline</h2></div><p>Two clocks, held apart.</p></div>
      <svg className="reality-timeline" viewBox="0 0 1000 300" role="img" aria-labelledby="timeline-title timeline-desc">
        <title id="timeline-title">{`Reality Gap Timeline for ${project.name}`}</title>
        <desc id="timeline-desc">The recorded contract period is shown separately from detected physical change. The highlighted span is the offset between the administrative start and first meaningful change.</desc>
        <defs>
          <linearGradient id={`admin-${project.id}`} x1="0" x2="1"><stop offset="0" stopColor="#2b6956"/><stop offset="1" stopColor="#71b89a"/></linearGradient>
          <linearGradient id={`physical-${project.id}`} x1="0" x2="1"><stop offset="0" stopColor="#e7a643"/><stop offset="1" stopColor="#e55f4a"/></linearGradient>
          <pattern id={`hatch-${project.id}`} width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="#ca725e" strokeOpacity=".22" strokeWidth="3"/></pattern>
        </defs>

        <text x="26" y="80" className="timeline-lane-label">RECORD</text>
        <line x1="86" y1="74" x2="914" y2="74" className="timeline-guide" />
        <line x1={adminStartX} y1="74" x2={adminEndX} y2="74" stroke={`url(#admin-${project.id})`} strokeWidth="14" strokeLinecap="round" />
        <circle cx={adminStartX} cy="74" r="8" className="timeline-admin-dot" />
        <circle cx={adminEndX} cy="74" r="8" className="timeline-admin-dot" />
        <text x={adminStartX} y="48" textAnchor="middle" className="timeline-event-label">{`START · ${formatMonth(project.temporal.administrativeStart)}`}</text>
        <text x={adminEndX} y="48" textAnchor="middle" className="timeline-event-label">{`END · ${formatMonth(project.temporal.administrativeEnd)}`}</text>

        {deltaWidth > 1 ? <>
          <rect x={deltaStart} y="92" width={deltaWidth} height="90" rx="8" fill={`url(#hatch-${project.id})`} />
          <path d={`M ${adminStartX} 101 C ${adminStartX} 132, ${firstActivityX} 132, ${firstActivityX} 177`} className="timeline-thread" />
          <g transform={`translate(${deltaStart + deltaWidth / 2} 129)`}>
            <rect x="-63" y="-17" width="126" height="34" rx="17" className="timeline-gap-pill" />
            <text textAnchor="middle" y="4" className="timeline-gap-label">{offset === null ? "NO CHANGE FOUND" : `${Math.abs(offset)} DAYS ${offset < 0 ? "EARLY" : "LATE"}`}</text>
          </g>
        </> : null}

        <text x="26" y="219" className="timeline-lane-label">REALITY</text>
        <line x1="86" y1="209" x2="914" y2="209" className="timeline-guide" />
        <path d={physicalPath || "M 86 209 L 914 209"} fill="none" stroke={`url(#physical-${project.id})`} strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" className="timeline-physical-path" />
        {project.temporal.changePoints.filter((point) => point.meaningful).map((point) => {
          const x = timelinePosition(point.date, start, end);
          const y = 209 - Math.min(58, point.magnitude * 105);
          return <g key={point.date}><circle cx={x} cy={y} r="9" className="timeline-change-ring" /><circle cx={x} cy={y} r="3" className="timeline-change-core" /></g>;
        })}
        {firstActivityX ? <text x={firstActivityX} y="254" textAnchor="middle" className="timeline-event-label">{`FIRST CHANGE · ${formatMonth(project.temporal.firstMeaningfulChange!)}`}</text> : <text x="500" y="254" textAnchor="middle" className="timeline-event-label">NO MEANINGFUL CHANGE DETECTED</text>}
        <text x="914" y="286" textAnchor="end" className="timeline-footnote">Quality-weighted composite observations · separate evidence streams</text>
      </svg>
      <figcaption className="timeline-summary">
        <span><small>Observed offset</small><strong>{offset === null ? "Not detected" : `${Math.abs(offset)} days ${offset < 0 ? "before" : "after"} recorded start`}</strong></span>
        <span><small>Activity duration</small><strong>{project.temporal.activityDurationDays} days</strong></span>
        <span><small>During execution</small><strong>{Math.round(project.temporal.changeDuringExecution * 100)}% of detected change</strong></span>
      </figcaption>
    </figure>
  );
}
