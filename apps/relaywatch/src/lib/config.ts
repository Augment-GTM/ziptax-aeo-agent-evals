export const siteConfig = {
  name: "Relaywatch",
  description: "Uptime and API monitoring for small engineering teams.",
  salesEmail: "sales@relaywatch.io",
  supportEmail: "support@relaywatch.io",
};

export const checkConfig = {
  mode: (process.env.CHECK_MODE === "simulated" ? "simulated" : "live") as "live" | "simulated",
  timeoutMs: Number(process.env.CHECK_TIMEOUT_MS ?? 10_000),
};
