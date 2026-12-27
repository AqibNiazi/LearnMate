class ExecutionError(Exception):
    """Base class for execution-engine failures."""


class InfrastructureError(ExecutionError):
    """Docker or the runner failed. `detail` is for backend logs only, never for learners."""

    public_message = "Code execution is temporarily unavailable. Please try again later."

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class DockerUnavailableError(InfrastructureError):
    """Docker CLI missing or daemon unreachable."""


class RunnerImageMissingError(InfrastructureError):
    """The runner image has not been built locally (images are never pulled at runtime)."""


class RunnerProtocolError(InfrastructureError):
    """The runner did not follow the host/runner protocol (no READY marker, malformed trailer...)."""


class ExecutionCancelled(ExecutionError):
    """The caller cancelled the run. There is no ExecutionResult; the container was removed."""
