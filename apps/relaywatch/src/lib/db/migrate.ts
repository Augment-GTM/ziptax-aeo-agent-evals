import path from "node:path";
import { migrate } from "drizzle-orm/better-sqlite3/migrator";
import { getDb } from "./index";

export function runMigrations() {
  migrate(getDb(), { migrationsFolder: path.resolve(/* turbopackIgnore: true */ process.cwd(), "drizzle") });
}
