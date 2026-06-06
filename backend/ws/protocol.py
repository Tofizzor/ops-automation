"""WebSocket protocol models (v0).

Implements the envelope and control messages defined in docs/ws_protocol.md
and docs/agent_implementation_plan.md section 6. Later slices extend this file
additively (new `type` values only); never repurpose an existing type.
"""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field

# v0 message type names. Keep in sync with docs/ws_protocol.md.
TYPE_HEARTBEAT = "heartbeat"  # s2c
TYPE_ACK = "ack"  # c2s
TYPE_ERROR = "error"  # s2c

# Plan 1.2 — execution over WebSocket (keep in sync with docs/ws_protocol.md).
TYPE_ACTION_EXECUTE = "action_execute"  # c2s
TYPE_ACTION_ACK = "action_ack"         # s2c
TYPE_ACTION_OUTPUT = "action_output"   # s2c
TYPE_ACTION_RESULT = "action_result"   # s2c

# Plan 2.1 — menu/catalog over WebSocket.
TYPE_MENU_REQUEST = "menu_request"  # c2s
TYPE_MENU_DATA = "menu_data"        # s2c

HEARTBEAT_INTERVAL_MS = 15000


def now_iso() -> str:
    """Current time as an ISO-8601 string (UTC)."""
    return datetime.now(timezone.utc).isoformat()


class Envelope(BaseModel):
    """The v0 envelope shared by every message in both directions."""

    type: str
    request_id: str | None = None
    ts: str = Field(default_factory=now_iso)
    payload: dict = Field(default_factory=dict)


class HeartbeatPayload(BaseModel):
    """s2c heartbeat payload."""

    interval_ms: int = HEARTBEAT_INTERVAL_MS


class AckPayload(BaseModel):
    """c2s ack payload. `for` names the message kind being acknowledged."""

    model_config = ConfigDict(populate_by_name=True)

    for_: str = Field(alias="for")


class ErrorPayload(BaseModel):
    """s2c error payload. Echoes the originating request_id when known."""

    code: str
    message: str
    request_id: str | None = None


def build_heartbeat() -> Envelope:
    """Build a heartbeat envelope (s2c)."""
    return Envelope(type=TYPE_HEARTBEAT, payload=HeartbeatPayload().model_dump())


def build_error(code: str, message: str, request_id: str | None = None) -> Envelope:
    """Build an error envelope (s2c) that echoes request_id on the envelope and payload."""
    return Envelope(
        type=TYPE_ERROR,
        request_id=request_id,
        payload=ErrorPayload(code=code, message=message, request_id=request_id).model_dump(),
    )


# ---------------------------------------------------------------------------
# Plan 1.2 — execution messages
# ---------------------------------------------------------------------------


class ActionExecutePayload(BaseModel):
    """c2s payload for action_execute."""

    intent_id: str
    params: dict = Field(default_factory=dict)


class ActionAckPayload(BaseModel):
    """s2c payload for action_ack — correlates a run to the originating request."""

    request_id: str
    run_id: str


class ActionOutputPayload(BaseModel):
    """s2c payload for action_output — one streamed chunk from a running script."""

    run_id: str
    stream: str  # "stdout" | "stderr"
    chunk: str


class ActionResultPayload(BaseModel):
    """s2c payload for action_result — final outcome of a completed run."""

    run_id: str
    status: str  # "ok" | "error" | "timeout"
    exit_code: int
    stdout: str
    stderr: str


def build_action_ack(request_id: str, run_id: str) -> Envelope:
    """Build an action_ack envelope (s2c)."""
    return Envelope(
        type=TYPE_ACTION_ACK,
        request_id=request_id,
        payload=ActionAckPayload(request_id=request_id, run_id=run_id).model_dump(),
    )


def build_action_output(run_id: str, stream: str, chunk: str) -> Envelope:
    """Build an action_output envelope (s2c)."""
    return Envelope(
        type=TYPE_ACTION_OUTPUT,
        payload=ActionOutputPayload(run_id=run_id, stream=stream, chunk=chunk).model_dump(),
    )


def build_action_result(
    run_id: str,
    status: str,
    exit_code: int,
    stdout: str,
    stderr: str,
) -> Envelope:
    """Build an action_result envelope (s2c)."""
    return Envelope(
        type=TYPE_ACTION_RESULT,
        payload=ActionResultPayload(
            run_id=run_id,
            status=status,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
        ).model_dump(),
    )


# ---------------------------------------------------------------------------
# Plan 2.1 — menu/catalog messages
# ---------------------------------------------------------------------------


class MenuRequestPayload(BaseModel):
    """c2s payload for menu_request. All filters optional in dev."""

    team: str | None = None
    region: str | None = None
    env: str | None = None


class MenuDataPayload(BaseModel):
    """s2c payload for menu_data."""

    categories: list[dict]


def build_menu_data(categories: list[dict], request_id: str | None = None) -> Envelope:
    """Build a menu_data envelope (s2c) echoing request_id."""
    return Envelope(
        type=TYPE_MENU_DATA,
        request_id=request_id,
        payload=MenuDataPayload(categories=categories).model_dump(),
    )
