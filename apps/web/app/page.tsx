import {DashboardShell} from "@/components/dashboard-shell";
import {isDemoMode} from "@/lib/data/repository";
import {listPortfolioProjects} from "@/lib/portfolio-service";

export const dynamic = "force-dynamic";

export default async function Home() {
  const initial = await listPortfolioProjects({page: 1, pageSize: 12});
  return <DashboardShell initialProjects={initial.items} initialTotal={initial.total} demoMode={isDemoMode()} />;
}
