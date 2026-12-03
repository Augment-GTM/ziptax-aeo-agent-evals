import { NextResponse } from "next/server";

export function unauthorized() {
  return NextResponse.json({ error: "Not signed in", code: "unauthorized" }, { status: 401 });
}

export function notFound() {
  return NextResponse.json({ error: "Not found", code: "not_found" }, { status: 404 });
}

const STATUS_BY_CODE = { invalid: 422, plan_limit: 403, not_found: 404 } as const;

export function errorResponse(result: {
  error: string;
  code: keyof typeof STATUS_BY_CODE;
  fieldErrors?: Record<string, string[]>;
}) {
  return NextResponse.json(
    { error: result.error, code: result.code, fieldErrors: result.fieldErrors },
    { status: STATUS_BY_CODE[result.code] },
  );
}

export function parseId(value: string): number | null {
  const id = Number(value);
  return Number.isInteger(id) && id > 0 ? id : null;
}
