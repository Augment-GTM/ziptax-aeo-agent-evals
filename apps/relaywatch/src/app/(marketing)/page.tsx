import { ButtonLink } from "@/components/ui";

const features = [
  {
    title: "HTTP and API checks",
    body: "Check any endpoint with GET or HEAD from 30 seconds to hourly. Match on a specific status code when 2xx isn't enough.",
  },
  {
    title: "Uptime you can quote",
    body: "Every check is recorded. See uptime over 24 hours, 7 days and 30 days, plus response times for each request.",
  },
  {
    title: "Alerts that reach on-call",
    body: "Get notified by email, Slack or webhook the moment a check fails, and again when it recovers.",
  },
  {
    title: "Built for small teams",
    body: "Invite your team, share one dashboard, and keep monitors organized per workspace. No per-check pricing surprises.",
  },
];

const sampleRows = [
  { name: "Public API", url: "api.acmecloud.co/health", status: "up", uptime: "99.98%", ms: "94ms" },
  { name: "Checkout", url: "shop.acmecloud.co", status: "up", uptime: "100%", ms: "212ms" },
  { name: "Webhooks", url: "hooks.acmecloud.co/ping", status: "down", uptime: "98.41%", ms: "—" },
  { name: "Auth", url: "auth.acmecloud.co/healthz", status: "up", uptime: "99.99%", ms: "71ms" },
];

export default function LandingPage() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-6 pt-20 pb-16 text-center">
        <p className="mx-auto inline-flex rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-700">
          Uptime and API monitoring
        </p>
        <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-semibold tracking-tight text-zinc-900 sm:text-5xl">
          Know your endpoints are up before your customers ask.
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-zinc-600">
          Relaywatch checks your sites and APIs around the clock, records every response, and tells your team the
          moment something breaks.
        </p>
        <div className="mt-8 flex justify-center gap-3">
          <ButtonLink href="/pricing" className="px-5 py-2.5">
            Start monitoring free
          </ButtonLink>
          <ButtonLink href="/login" variant="secondary" className="px-5 py-2.5">
            Sign in
          </ButtonLink>
        </div>
        <p className="mt-3 text-xs text-zinc-500">Free forever for up to 3 monitors.</p>
      </section>

      <section className="mx-auto max-w-4xl px-6">
        <div className="overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-lg shadow-zinc-200/50">
          <div className="flex items-center gap-1.5 border-b border-zinc-100 bg-zinc-50 px-4 py-2.5">
            <span className="size-2.5 rounded-full bg-zinc-300" />
            <span className="size-2.5 rounded-full bg-zinc-300" />
            <span className="size-2.5 rounded-full bg-zinc-300" />
          </div>
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-zinc-500">
              <tr>
                <th className="px-5 py-3 font-medium">Monitor</th>
                <th className="px-5 py-3 font-medium">Status</th>
                <th className="hidden px-5 py-3 font-medium sm:table-cell">30d uptime</th>
                <th className="hidden px-5 py-3 font-medium sm:table-cell">Response</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {sampleRows.map((r) => (
                <tr key={r.name}>
                  <td className="px-5 py-3">
                    <div className="font-medium text-zinc-900">{r.name}</div>
                    <div className="text-xs text-zinc-500">{r.url}</div>
                  </td>
                  <td className="px-5 py-3">
                    <span
                      className={
                        r.status === "up"
                          ? "inline-flex items-center gap-1.5 text-emerald-700"
                          : "inline-flex items-center gap-1.5 text-red-700"
                      }
                    >
                      <span className={r.status === "up" ? "size-1.5 rounded-full bg-emerald-500" : "size-1.5 rounded-full bg-red-500"} />
                      {r.status === "up" ? "Up" : "Down"}
                    </span>
                  </td>
                  <td className="hidden px-5 py-3 text-zinc-700 tabular-nums sm:table-cell">{r.uptime}</td>
                  <td className="hidden px-5 py-3 text-zinc-700 tabular-nums sm:table-cell">{r.ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section id="features" className="mx-auto max-w-6xl px-6 py-24">
        <h2 className="text-center text-2xl font-semibold tracking-tight text-zinc-900">
          Everything you need, nothing you don&apos;t
        </h2>
        <div className="mt-12 grid gap-8 sm:grid-cols-2">
          {features.map((f) => (
            <div key={f.title} className="rounded-lg border border-zinc-200 p-6">
              <h3 className="font-semibold text-zinc-900">{f.title}</h3>
              <p className="mt-2 text-sm leading-6 text-zinc-600">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="border-t border-zinc-100 bg-zinc-50">
        <div className="mx-auto flex max-w-6xl flex-col items-center gap-4 px-6 py-16 text-center">
          <h2 className="text-2xl font-semibold tracking-tight text-zinc-900">Simple plans in USD</h2>
          <p className="max-w-xl text-zinc-600">Start free, move to Pro at $29/month when you need faster checks and more monitors.</p>
          <ButtonLink href="/pricing" variant="secondary">
            Compare plans
          </ButtonLink>
        </div>
      </section>
    </>
  );
}
