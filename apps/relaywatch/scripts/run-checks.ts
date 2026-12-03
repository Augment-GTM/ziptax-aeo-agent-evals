import { runDueChecks } from "@/lib/checks/runner";

/**
 * Runs every due check once. Pass --watch to keep running every 30 seconds,
 * which is handy alongside `npm run dev`.
 */
async function tick() {
  const { checked, failed } = await runDueChecks();
  console.log(`[${new Date().toISOString()}] checked ${checked} monitor(s), ${failed} failing`);
}

async function main() {
  await tick();
  if (process.argv.includes("--watch")) {
    setInterval(() => void tick(), 30_000);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
