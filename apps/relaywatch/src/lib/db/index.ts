import fs from "node:fs";
import path from "node:path";
import Database from "better-sqlite3";
import { drizzle, type BetterSQLite3Database } from "drizzle-orm/better-sqlite3";
import * as schema from "./schema";

export type DB = BetterSQLite3Database<typeof schema>;

const globalForDb = globalThis as unknown as { __relaywatchDb?: DB };

function databasePath(): string {
  return process.env.DATABASE_PATH ?? "./data/relaywatch.db";
}

function connect(): DB {
  const file = databasePath();
  if (file !== ":memory:") {
    fs.mkdirSync(path.dirname(path.resolve(/* turbopackIgnore: true */ process.cwd(), file)), {
      recursive: true,
    });
  }
  const sqlite = new Database(file);
  sqlite.pragma("journal_mode = WAL");
  sqlite.pragma("foreign_keys = ON");
  return drizzle(sqlite, { schema });
}

/**
 * Returns the shared database connection. The connection is cached on
 * globalThis so Next.js hot reloads don't open a new handle on every change.
 */
export function getDb(): DB {
  if (!globalForDb.__relaywatchDb) {
    globalForDb.__relaywatchDb = connect();
  }
  return globalForDb.__relaywatchDb;
}

export { schema };
