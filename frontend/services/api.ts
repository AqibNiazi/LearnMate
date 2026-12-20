import type { HealthResponse } from "@/types/health";

/** The API answers 503 with a valid body when the database is down, so 503 is not an error here. */
export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health", { cache: "no-store" });
  if (!res.ok && res.status !== 503) {
    throw new Error(`Health check failed with HTTP ${res.status}`);
  }
  return (await res.json()) as HealthResponse;
}
