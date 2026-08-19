# Public portfolio deployment

## Runtime boundary

The public system has three independently operated parts:

1. **Vercel:** `apps/web`, the Next.js read-only portfolio interface.
2. **Supabase:** PostgreSQL/PostGIS, migrations, RLS, and curated public views/RPCs.
3. **Offline batch:** `packages/analytics`, procurement ingestion, resolution, mining, satellite aggregation, scoring, and database loading.

OpenFreeMap Liberty is the default browser basemap. The website never initializes Earth Engine and does not need Earth Engine credentials. It reads only precomputed rows from Supabase.

## Environment contract

### Vercel — Production, Preview, and Development

Add only these values to the web project:

```text
DEMO_MODE=false
NEXT_PUBLIC_SITE_URL=https://your-production-domain.example
NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
```

The URL and publishable key are intentionally browser-visible and constrained by RLS. Do not add `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_DB_PASSWORD`, procurement tokens, or any Earth Engine/Google credential to Vercel.

### Offline batch machine only

The local/batch environment may use `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and provider credentials. Earth Engine remains optional. None may use a `NEXT_PUBLIC_` prefix or be copied to Vercel.

## Supabase: click-by-click

1. Open the Supabase dashboard and select **New project**.
2. Choose the organization, project name, region, and a strong database password. Store the password in a password manager; never commit it.
3. Wait for provisioning. Open **Project Settings → Data API** and copy the Project URL and publishable key for Vercel.
4. On the local deployment machine, install the current Supabase CLI using the official method.
5. From the repository root run `supabase login`.
6. Run `supabase link --project-ref YOUR_PROJECT_REF` and enter the database password when prompted.
7. Run `supabase migration list` and confirm the target is the intended new project.
8. Preview with `supabase db push --dry-run`.
9. Confirm migrations `0001` through `0007` are pending in order.
10. Apply them with `supabase db push`. Do **not** pass `--include-seed` in production.
11. Run `supabase migration list` again; local and remote versions must match.
12. In **Database → Extensions**, verify PostGIS and pg_trgm are enabled.
13. In **SQL Editor**, run the read-only verification queries below.
14. Load reviewed records using the offline batch loader. Publish only with `is_public = true` and a non-null `published_at` after review.

For disposable staging only, deterministic seed data may be loaded explicitly. Never run `supabase db reset --linked` or include demo seed data against production.

## RLS verification queries

```sql
select schemaname, tablename, rowsecurity
from pg_tables
where schemaname in ('raw', 'groundtruth')
order by schemaname, tablename;

select n.nspname as schema_name, c.relname as view_name, c.reloptions
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relname in ('project_rankings', 'project_details');

select grantee, table_schema, table_name, privilege_type
from information_schema.role_table_grants
where grantee in ('anon', 'authenticated')
  and privilege_type <> 'SELECT'
order by grantee, table_schema, table_name;
```

Expected: every `raw`/`groundtruth` table reports RLS enabled; both views include `security_invoker=true`; the non-SELECT grant query returns zero rows. Test with the publishable key: unpublished projects must not appear, and writes must be denied.

## Vercel: click-by-click

1. Push the reviewed repository branch to GitHub.
2. In Vercel choose **Add New → Project** and import `Karan-Brar-01/groundtruth`.
3. Set **Framework Preset** to **Next.js** and **Root Directory** to `apps/web`.
4. In Root Directory settings, enable **Include source files outside of the Root Directory in the Build Step**; shared fixtures live at repository level.
5. Keep `apps/web/vercel.json` commands: `pnpm install --frozen-lockfile`, `pnpm build`, and detected Next.js output.
6. Under **Environment Variables**, add the four Vercel variables above to Production. For Preview, use a separate Supabase project or set `DEMO_MODE=true`.
7. Search the variable list for `SECRET`, `DATABASE`, `EARTH`, `GOOGLE`, and `PROCUREMENT`; no elevated variable should exist.
8. Select **Deploy** and wait for the production build.
9. Open the deployment, `/api/health`, `/methodology`, a project route, `/robots.txt`, and `/sitemap.xml`.
10. Under **Settings → Domains**, add the domain, update `NEXT_PUBLIC_SITE_URL` to the final HTTPS origin, and redeploy.
11. After removing any environment variable, redeploy without reusing the old build cache before validating its absence.

## Query, cache, and thumbnail policy

- `/api/projects` performs server-side search/risk/evidence filtering, caps pages at 50, and uses one-minute CDN freshness plus five-minute stale-while-revalidate.
- `/api/projects/map` calls bounded `project_map_points`: an `ST_Intersects` query using the primary-geometry GiST index. It returns six fields and at most 1,000 rows.
- The map endpoint caches for five minutes with fifteen-minute stale-while-revalidate.
- Curated detail data contains at most 12 aggregate satellite periods. Raw images and thumbnail URLs are not stored.
- Optional offline Earth Engine thumbnails are disabled by default, limited to two, capped at 512 × 512 pixels (384 × 384 default), and never persisted.

## Release verification

From a clean checkout:

```bash
pnpm install --frozen-lockfile
pnpm check
pnpm security:bundle
pnpm audit --prod
uv --cache-dir .cache/uv pip check --project packages/analytics
```

`pnpm audit` requires registry access. Review advisories instead of applying broad automatic upgrades. The bundle check fails if web source reads elevated environment variables or if an elevated variable name/value appears in a generated browser asset.

## Rollback

Vercel can promote a previous known-good deployment. Database migrations are forward-only: fix a production issue with a new numbered migration, test it on staging, preview with `supabase db push --dry-run`, then push. Never edit or delete a migration already recorded by production.
