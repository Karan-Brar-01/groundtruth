import {readdir, readFile} from "node:fs/promises";
import {extname, join} from "node:path";

const sourceRoot = new URL("../apps/web/", import.meta.url);
const bundleRoot = new URL("../apps/web/.next/static/", import.meta.url);
const forbiddenNames = ["DATABASE_URL", "SUPABASE_SECRET_KEY", "SUPABASE_DB_PASSWORD", "GOOGLE_APPLICATION_CREDENTIALS", "EARTH_ENGINE_SERVICE_ACCOUNT", "PY_PROCUREMENT_ACCESS_TOKEN"];
const forbiddenLiterals = ["sb_secret_", "postgresql://", "-----BEGIN PRIVATE KEY-----"];
const allowedPublicNames = new Set(["NEXT_PUBLIC_SITE_URL", "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"]);

async function files(root, extensions) {
  const output = [];
  for (const entry of await readdir(root, {withFileTypes: true})) {
    const path = join(root.pathname, entry.name);
    if (entry.isDirectory()) output.push(...await files(new URL(`file://${path}/`), extensions));
    else if (extensions.has(extname(entry.name))) output.push(path);
  }
  return output;
}

const sourceFiles = await files(sourceRoot, new Set([".ts", ".tsx", ".mjs"]));
const bundleFiles = await files(bundleRoot, new Set([".js", ".css", ".map"]));
const findings = [];
const configuredValues = new Map(forbiddenNames.map((name) => [name, process.env[name]]));
try {
  const localEnv = await readFile(new URL("../apps/web/.env.local", import.meta.url), "utf8");
  for (const line of localEnv.split(/\r?\n/)) {
    const match = line.match(/^([A-Z0-9_]+)=(.*)$/);
    if (match && forbiddenNames.includes(match[1])) {
      findings.push(`apps/web/.env.local defines elevated variable ${match[1]}`);
      configuredValues.set(match[1], match[2]);
    }
  }
} catch (error) {
  if (error?.code !== "ENOENT") throw error;
}
for (const path of sourceFiles) {
  const content = await readFile(path, "utf8");
  for (const match of content.matchAll(/NEXT_PUBLIC_[A-Z0-9_]+/g)) if (!allowedPublicNames.has(match[0])) findings.push(`${path}: unapproved public variable ${match[0]}`);
  for (const name of forbiddenNames) if (content.includes(`process.env.${name}`) || content.includes(`environment.${name}`)) findings.push(`${path}: reads elevated variable ${name}`);
  for (const literal of forbiddenLiterals) if (content.includes(literal)) findings.push(`${path}: contains an elevated credential pattern`);
}
for (const path of bundleFiles) {
  const content = await readFile(path, "utf8");
  for (const name of forbiddenNames) {
    if (content.includes(name)) findings.push(`${path}: contains elevated variable name ${name}`);
    const value = configuredValues.get(name);
    if (value && value.length >= 8 && content.includes(value)) findings.push(`${path}: contains the configured value of ${name}`);
  }
  for (const literal of forbiddenLiterals) if (content.includes(literal)) findings.push(`${path}: contains an elevated credential pattern`);
}
if (findings.length) {
  console.error(findings.join("\n"));
  process.exitCode = 1;
} else console.log(`Browser bundle security check passed (${bundleFiles.length} static assets scanned).`);
