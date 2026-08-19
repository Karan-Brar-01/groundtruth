import "server-only";

import {DemoProjectRepository} from "./demo-project-repository";
import type {ProjectRepository} from "./project-repository";

type Environment = Readonly<Record<string, string | undefined>>;

export function isDemoMode(environment: Environment = process.env): boolean {
  return environment.DEMO_MODE !== "false";
}

export async function createProjectRepository(
  environment: Environment = process.env,
): Promise<ProjectRepository> {
  if (isDemoMode(environment)) {
    return new DemoProjectRepository();
  }

  const url = environment.NEXT_PUBLIC_SUPABASE_URL;
  const publishableKey = environment.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !publishableKey) {
    throw new Error(
      "Supabase mode requires NEXT_PUBLIC_SUPABASE_URL and " +
        "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY.",
    );
  }

  const {SupabaseProjectRepository} = await import("./supabase-project-repository");
  return new SupabaseProjectRepository(url, publishableKey);
}
