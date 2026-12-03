import { runMigrations } from "@/lib/db/migrate";

runMigrations();
console.log(`Migrations applied to ${process.env.DATABASE_PATH ?? "./data/relaywatch.db"}`);
