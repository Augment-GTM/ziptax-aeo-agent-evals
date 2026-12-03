import { describe, expect, it } from "vitest";
import { GET, POST } from "@/app/api/monitors/route";
import { DELETE, PATCH } from "@/app/api/monitors/[id]/route";
import { addMonitors, apiRequest, createOrgWithUser, params } from "./helpers";

const validMonitor = { name: "Public API", url: "https://api.service.test/health", intervalSeconds: 300 };

describe("/api/monitors", () => {
  it("requires a session", async () => {
    const res = await GET(apiRequest("/api/monitors"));
    expect(res.status).toBe(401);
  });

  it("creates and lists monitors for the signed-in organization only", async () => {
    const a = await createOrgWithUser("free");
    const b = await createOrgWithUser("free");

    const created = await POST(apiRequest("/api/monitors", { token: a.token, method: "POST", body: validMonitor }));
    expect(created.status).toBe(201);
    const { monitor } = await created.json();
    expect(monitor).toMatchObject({ name: "Public API", status: "pending", method: "GET" });

    const listA = await (await GET(apiRequest("/api/monitors", { token: a.token }))).json();
    const listB = await (await GET(apiRequest("/api/monitors", { token: b.token }))).json();
    expect(listA.monitors).toHaveLength(1);
    expect(listB.monitors).toHaveLength(0);
  });

  it("rejects invalid input with field errors", async () => {
    const { token } = await createOrgWithUser();
    const res = await POST(
      apiRequest("/api/monitors", { token, method: "POST", body: { name: "", url: "ftp://nope", intervalSeconds: 7 } }),
    );
    expect(res.status).toBe(422);
    const body = await res.json();
    expect(Object.keys(body.fieldErrors)).toEqual(expect.arrayContaining(["name", "url", "intervalSeconds"]));
  });

  it("blocks a 4th monitor on the Free plan", async () => {
    const { org, token } = await createOrgWithUser("free");
    addMonitors(org.id, 3);

    const res = await POST(apiRequest("/api/monitors", { token, method: "POST", body: validMonitor }));
    expect(res.status).toBe(403);
    expect(await res.json()).toMatchObject({ code: "plan_limit" });
  });

  it("blocks intervals faster than the plan allows", async () => {
    const free = await createOrgWithUser("free");
    const pro = await createOrgWithUser("pro");
    const body = { ...validMonitor, intervalSeconds: 60 };

    const blocked = await POST(apiRequest("/api/monitors", { token: free.token, method: "POST", body }));
    expect(blocked.status).toBe(403);

    const allowed = await POST(apiRequest("/api/monitors", { token: pro.token, method: "POST", body }));
    expect(allowed.status).toBe(201);
  });
});

describe("/api/monitors/[id]", () => {
  it("updates and deletes a monitor", async () => {
    const { token } = await createOrgWithUser("pro");
    const { monitor } = await (
      await POST(apiRequest("/api/monitors", { token, method: "POST", body: validMonitor }))
    ).json();

    const patched = await PATCH(
      apiRequest(`/api/monitors/${monitor.id}`, { token, method: "PATCH", body: { name: "Renamed", paused: true } }),
      params({ id: String(monitor.id) }),
    );
    expect(patched.status).toBe(200);
    expect((await patched.json()).monitor).toMatchObject({ name: "Renamed", paused: true, status: "paused" });

    const deleted = await DELETE(
      apiRequest(`/api/monitors/${monitor.id}`, { token, method: "DELETE" }),
      params({ id: String(monitor.id) }),
    );
    expect(deleted.status).toBe(204);
  });

  it("does not expose monitors from another organization", async () => {
    const owner = await createOrgWithUser("pro");
    const other = await createOrgWithUser("pro");
    const { monitor } = await (
      await POST(apiRequest("/api/monitors", { token: owner.token, method: "POST", body: validMonitor }))
    ).json();

    const res = await DELETE(
      apiRequest(`/api/monitors/${monitor.id}`, { token: other.token, method: "DELETE" }),
      params({ id: String(monitor.id) }),
    );
    expect(res.status).toBe(404);
  });
});
