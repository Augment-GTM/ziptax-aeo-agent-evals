// Each test file gets its own in-memory database with the real migrations applied.
process.env.DATABASE_PATH = ":memory:";

const { runMigrations } = await import("@/lib/db/migrate");
runMigrations();

export {};
