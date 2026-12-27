# Development handoff

Branch: `milestone-2-stage-2.2`. Do not modify `main`; commit or push only when asked.

## State
- Stage 2.2.1 (runner image, settings, schemas): verified, commit `c15691e`.
- Stage 2.2.2 (`backend/app/execution/docker_manager.py`): verified locally; a later corrective patch
  (hardening flags, output draining) still needs local verification. See `PROGRESS.md`.
- Stage 2.2.3: not started. Start only after 2.2.2 is verified.

## Using the manager
`get_executor().execute(ExecutionRequest(...), cancel)`; details in `docs/execution.md`.
