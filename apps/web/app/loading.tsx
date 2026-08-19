export default function DashboardLoading() {
  return <main className="app-shell loading-shell" aria-busy="true"><div className="skeleton skeleton-nav" /><div className="skeleton skeleton-intro" /><div className="skeleton skeleton-dashboard" /><span className="sr-only">Loading portfolio</span></main>;
}
