import {demoFixture} from "./demo-data";

export type HealthStatus = {
  status: "ok";
  service: "groundtruth-web";
  mode: "demo" | "configured";
  checks: {
    fixture: "ok";
    database: "not-required" | "configured" | "not-configured";
  };
  demo: {
    synthetic: true;
    projects: number;
    schemaVersion: string;
  };
};

export function buildHealthStatus(
  environment: Readonly<Record<string, string | undefined>> = process.env,
): HealthStatus {
  const demoMode = environment.DEMO_MODE !== "false";
  const databaseConfigured = Boolean(
    environment.NEXT_PUBLIC_SUPABASE_URL &&
      environment.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
  );

  return {
    status: "ok",
    service: "groundtruth-web",
    mode: demoMode ? "demo" : "configured",
    checks: {
      fixture: "ok",
      database: demoMode ? "not-required" : databaseConfigured ? "configured" : "not-configured",
    },
    demo: {
      synthetic: true,
      projects: demoFixture.projects.length,
      schemaVersion: demoFixture.schemaVersion,
    },
  };
}
