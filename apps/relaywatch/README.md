# Relaywatch

Uptime and API monitoring for small engineering teams. Relaywatch checks customer sites and API endpoints on a schedule, records every result, and shows uptime and response times per monitor.

This repo is the web app: marketing site, pricing page, and the signed-in dashboard.

## Stack

- [Next.js](https://nextjs.org) 16 (App Router, server actions) + TypeScript
- Tailwind CSS 4
- SQLite via [Drizzle ORM](https://orm.drizzle.team) and `better-sqlite3`
- Zod for input validation
- Vitest for tests

## Getting started

Requires Node.js 22+.

```bash
npm install
cp .env.example .env
npm run db:setup     # applies migrations and loads seed data
npm run dev          # http://localhost:3000
```

Re-running `npm run db:seed` resets the database to the seed data.

### Seeded accounts

All seeded users share the password `relaywatch`.

| Email                      | Organization      | Plan | Role   |
| -------------------------- | ----------------- | ---- | ------ |
| `maya@northwindlabs.com`   | Northwind Labs    | Pro  | Owner  |
| `jordan@northwindlabs.com` | Northwind Labs    | Pro  | Admin  |
| `sam@northwindlabs.com`    | Northwind Labs    | Pro  | Member |
| `dana@fernleaf.io`         | Fernleaf Software | Free | Owner  |

Fernleaf is on the Free plan and already at its 3-monitor limit, which is handy for working on the upgrade prompts. Northwind has a pending invite (`alex@northwindlabs.com`) and a monitor that is currently down.

## Scripts

| Script                | What it does                                                        |
| --------------------- | ------------------------------------------------------------------- |
| `npm run dev`         | Start the Next.js dev server                                        |
| `npm run build`       | Production build                                                    |
| `npm start`           | Serve the production build                                          |
| `npm run lint`        | ESLint (Next.js core-web-vitals + TypeScript rules)                 |
| `npm run typecheck`   | `tsc --noEmit`                                                      |
| `npm test`            | Run the Vitest suite once (`npm run test:watch` to watch)           |
| `npm run db:generate` | Generate a new SQL migration after editing `src/lib/db/schema.ts`   |
| `npm run db:migrate`  | Apply pending migrations                                            |
| `npm run db:seed`     | Wipe and reseed the database                                        |
| `npm run db:setup`    | `db:migrate` + `db:seed`                                            |
| `npm run checks:run`  | Run all due checks once (`-- --watch` to keep running every 30s)    |

## Configuration

See `.env.example`.

| Variable           | Default                | Notes                                                                 |
| ------------------ | ---------------------- | --------------------------------------------------------------------- |
| `DATABASE_PATH`    | `./data/relaywatch.db` | SQLite file. The directory is created automatically.                  |
| `CHECK_MODE`       | `live`                 | `live` makes real HTTP requests; `simulated` generates results offline. |
| `CHECK_TIMEOUT_MS` | `10000`                | Per-request timeout for live checks.                                  |
| `CRON_SECRET`      | –                      | Bearer token required by `POST /api/checks/run`.                      |

The seeded monitors point at hostnames that don't resolve, so `.env.example` sets `CHECK_MODE=simulated` for local development.

## How checks run

`src/lib/checks/runner.ts` owns check execution. `runDueChecks()` selects every unpaused monitor whose interval has elapsed, performs the request (or simulates it), writes a row to `check_results`, and updates the monitor's `last_status`, `last_checked_at` and `last_response_ms`.

It's triggered three ways:

- **Scheduler (production):** `POST /api/checks/run` with `Authorization: Bearer $CRON_SECRET`, every 30 seconds.
- **Locally:** `npm run checks:run -- --watch` in a second terminal.
- **On demand:** the "Run check now" button on a monitor page, and automatically when a monitor is created.

## Plans and limits

Plans are defined in `src/lib/plans.ts` and are the single source of truth for prices and limits shown on the pricing page, in Settings → Plan, and enforced on the server.

| Plan | Price (USD/mo) | Monitors | Fastest interval | Seats |
| ---- | -------------- | -------- | ---------------- | ----- |
| Free | $0             | 3        | 5 min            | 1     |
| Pro  | $29            | 25       | 1 min            | 5     |
| Team | $99            | 100      | 30 s             | 20    |

Limit checks live in `src/lib/limits.ts` (`canCreateMonitor`, `checkIntervalAllowed`, `canAddSeat`) and are called from the data layer, so the UI and the JSON API enforce the same rules. Pending invites count toward seats.

An organization's plan is stored in `organizations.plan`. Plan changes are handled by the team: the upgrade buttons in Settings → Plan open a "contact us" panel that emails sales@relaywatch.io, and someone updates the workspace's plan.

## Project layout

```
drizzle/                    SQL migrations (generated by drizzle-kit)
scripts/
  migrate.ts                apply migrations
  seed.ts                   seed orgs, users, monitors and 7 days of check history
  run-checks.ts             run due checks from the CLI
src/
  app/
    (marketing)/            landing page and /pricing
    (app)/                  signed-in app (layout enforces a session)
      dashboard/            monitor list
      monitors/             new / detail / edit, server actions, form
      settings/             organization, plan, team
    login/                  sign-in page and auth server actions
    api/
      monitors/             JSON API for monitors (session cookie auth)
      checks/run/           scheduler entry point
      health/               liveness probe
  components/               shared UI (buttons, cards, badges, plan cards, uptime bar)
  lib/
    auth/                   password hashing, cookie sessions
    checks/runner.ts        check execution
    db/                     Drizzle schema and connection
    plans.ts, limits.ts     plan config and limit rules
    monitors.ts             monitor queries, validation, mutations
    organizations.ts        company profile, members, invites
    uptime.ts               uptime %, averages, hourly buckets
tests/                      Vitest suites (in-memory SQLite per file)
```

## Auth

Email/password only. Passwords are hashed with scrypt (`src/lib/auth/password.ts`). Signing in creates a row in `sessions` and sets an httpOnly `rw_session` cookie (30-day expiry). Server components and actions read it via `requireSession()`; route handlers use `getRequestSession(request)`. Invited members are created with `status = 'pending'` and no password until they accept.

## API

All endpoints use the session cookie and are scoped to the caller's organization.

| Method | Path                 | Notes                                                    |
| ------ | -------------------- | -------------------------------------------------------- |
| GET    | `/api/monitors`      | List monitors                                            |
| POST   | `/api/monitors`      | Create. `403 plan_limit` when over the plan's limits     |
| GET    | `/api/monitors/:id`  | Fetch one                                                |
| PATCH  | `/api/monitors/:id`  | Partial update                                           |
| DELETE | `/api/monitors/:id`  | Delete, including history                                |
| POST   | `/api/checks/run`    | Scheduler only (`CRON_SECRET`)                           |

## Tests

```bash
npm test
```

Each test file runs against a fresh in-memory SQLite database with the real migrations applied (`tests/setup.ts`). Suites cover plan limits, uptime math, the check runner, auth and org helpers, and the monitors route handlers.
