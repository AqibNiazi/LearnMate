"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/services/api";
import type { HealthResponse } from "@/types/health";

type State =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "loaded"; health: HealthResponse };

export default function BackendStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((health) => !cancelled && setState({ kind: "loaded", health }))
      .catch(
        (e: unknown) =>
          !cancelled &&
          setState({ kind: "error", message: e instanceof Error ? e.message : "Unknown error" }),
      );
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section aria-labelledby="status-heading" className="card">
      <h2 id="status-heading">System status</h2>
      <div role="status" aria-live="polite">
        {state.kind === "loading" && <p>Checking backend…</p>}
        {state.kind === "error" && (
          <p className="bad">Backend unreachable: {state.message}</p>
        )}
        {state.kind === "loaded" && (
          <ul>
            <li className={state.health.status === "ok" ? "good" : "bad"}>
              API: {state.health.status}
            </li>
            <li className={state.health.database === "ok" ? "good" : "bad"}>
              Database: {state.health.database}
            </li>
            <li>
              Version {state.health.version} ({state.health.environment})
            </li>
          </ul>
        )}
      </div>
    </section>
  );
}
