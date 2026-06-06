"""WebSocket transport shell (v0).

Provides the /ws endpoint, a connection manager, a per-connection heartbeat
task, and handling for inbound `ack` plus error responses for malformed or
unknown messages. No execution, intents, menu, or auth yet (Plan 1.1).

Plan 1.2 adds action_execute handling with intent-registry-based resolution,
streaming output, and a final result message.
"""

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api.menu_data import build_menu
from app.executor import stream_script
from audit.audit import AuditContext, build_audit_record, stamp_invoke, start_timeline
from auth.session import identify_ws_user
from db.repositories.audit_repo import insert_audit
from db.repositories.intents_repo import get_intent
from intents.config import load_intent_config
from log.logger import get_logger
from models.params import IntentParamConfig, ParamValidationError, build_argument_list, validate_params
from models.user import ANONYMOUS_USER, PublicUser
from ws.protocol import (
    HEARTBEAT_INTERVAL_MS,
    TYPE_ACK,
    TYPE_ACTION_EXECUTE,
    TYPE_MENU_REQUEST,
    ActionExecutePayload,
    MenuRequestPayload,
    Envelope,
    build_action_ack,
    build_action_output,
    build_action_result,
    build_error,
    build_heartbeat,
    build_menu_data,
)

logger = get_logger("app")
router = APIRouter()

HEARTBEAT_INTERVAL_S = HEARTBEAT_INTERVAL_MS / 1000


class ConnectionManager:
    """Tracks active WebSocket connections and the identity behind each one."""

    def __init__(self) -> None:
        self._active: set[WebSocket] = set()
        self._users: dict[WebSocket, PublicUser] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user: PublicUser) -> None:
        await websocket.accept()
        async with self._lock:
            self._active.add(websocket)
            self._users[websocket] = user
        logger.info(
            "WebSocket connected as %s (%d active)",
            user.user_name if user.authenticated else "anonymous",
            len(self._active),
        )

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._active.discard(websocket)
            self._users.pop(websocket, None)
        logger.info("WebSocket disconnected (%d active)", len(self._active))

    def user_for(self, websocket: WebSocket) -> PublicUser:
        """Return the identity associated with a connection (anonymous if none)."""
        return self._users.get(websocket, ANONYMOUS_USER)

    async def send(self, websocket: WebSocket, envelope: Envelope) -> None:
        await websocket.send_text(envelope.model_dump_json())

    async def broadcast(self, envelope: Envelope) -> None:
        async with self._lock:
            targets = list(self._active)
        text = envelope.model_dump_json()
        for websocket in targets:
            try:
                await websocket.send_text(text)
            except Exception:  # noqa: BLE001 - best-effort fan-out; drop on failure
                logger.debug("broadcast send failed; dropping a connection")


manager = ConnectionManager()


async def _heartbeat_loop(websocket: WebSocket) -> None:
    """Send a heartbeat every interval until cancelled or the socket closes."""
    try:
        while True:
            await asyncio.sleep(HEARTBEAT_INTERVAL_S)
            await manager.send(websocket, build_heartbeat())
            logger.debug("heartbeat sent")
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - socket closed mid-send; end the task quietly
        logger.debug("heartbeat loop ending: %s", exc)


def _request_id_of(data: object) -> str | None:
    """Best-effort extraction of request_id from a raw decoded message."""
    if isinstance(data, dict):
        request_id = data.get("request_id")
        if isinstance(request_id, str):
            return request_id
    return None


async def _handle_action_execute(
    websocket: WebSocket,
    data: dict,
    request_id: str | None,
    user: PublicUser,
) -> None:
    def _config_from_intent_metadata() -> IntentParamConfig | None:
        if not intent.parameters:
            return None
        keyed: dict[str, dict] = {}
        for index, item in enumerate(intent.parameters):
            if not isinstance(item, dict):
                continue
            param_name = item.get("param_name") or f"param_{index}"
            keyed[str(param_name)] = item
        if not keyed:
            return None
        return IntentParamConfig(
            intent_id=intent.intent_id,
            script_id=intent.script_id,
            form_parameters=intent.form_parameters,
            param_env_defaults=intent.param_env_defaults,
            parameters=keyed,
        )

    """Validate intent, run the script off the event loop, and stream output."""
    try:
        payload = ActionExecutePayload(**data.get("payload", {}))
    except Exception:
        await manager.send(
            websocket,
            build_error("invalid_payload", "action_execute payload must have intent_id", request_id),
        )
        return

    intent = await get_intent(payload.intent_id)
    if intent is None:
        await manager.send(
            websocket,
            build_error("unknown_intent", f"Unknown intent_id: {payload.intent_id!r}", request_id),
        )
        return

    config = load_intent_config(payload.intent_id) or _config_from_intent_metadata()
    validated_params: dict = {}
    if config is not None:
        try:
            validated = validate_params(config, payload.params)
            validated_params = validated
            arguments = build_argument_list(config, validated)
        except ParamValidationError as exc:
            await manager.send(
                websocket,
                build_error("invalid_params", str(exc), request_id),
            )
            return
        except ValueError as exc:
            await manager.send(
                websocket,
                build_error("invalid_config", str(exc), request_id),
            )
            return
    else:
        arguments = payload.params.get("arguments") if payload.params else None

    run_id = str(uuid.uuid4())
    requestor = user.user_name if user.authenticated else "anonymous"
    requestor_name = (user.full_name or user.user_name) if user.authenticated else "anonymous"
    audit_ctx = AuditContext(
        run_id=run_id,
        timeline=start_timeline(),
        intent=intent,
        validated_params=validated_params,
        config=config,
        arguments=arguments if isinstance(arguments, list) else None,
        requestor=requestor,
        requestor_name=requestor_name,
    )
    await manager.send(websocket, build_action_ack(request_id or "", run_id))
    logger.info("run %s starting intent %s", run_id, payload.intent_id)

    script_path = str(Path(intent.script_dir) / intent.script_name)
    timeout = intent.max_run_time

    loop = asyncio.get_event_loop()
    item_queue: asyncio.Queue[tuple[str, object]] = asyncio.Queue()
    stamp_invoke(audit_ctx.timeline)

    async def _persist_audit(
        *,
        exit_code: int,
        stdout: str = "",
        stderr: str = "",
        error_message: str | None = None,
    ) -> None:
        try:
            record = build_audit_record(
                audit_ctx,
                exit_code=exit_code,
                stdout=stdout,
                stderr=stderr,
                error_message=error_message,
            )
            await insert_audit(record)
            logger.info("run %s audit persisted (ulid=%s)", run_id, run_id)
        except Exception as exc:  # noqa: BLE001 - audit failure must not break the run response
            logger.error("run %s audit persist failed: %s", run_id, exc)

    def _run_in_thread() -> None:
        """Iterate the blocking generator, pushing items into the asyncio queue."""
        try:
            gen = stream_script(script_path, arguments, timeout)
            result: dict | None = None
            try:
                while True:
                    try:
                        item = next(gen)
                        loop.call_soon_threadsafe(item_queue.put_nowait, ("chunk", item))
                    except StopIteration as exc:
                        result = exc.value
                        break
            except Exception as exc:  # noqa: BLE001
                loop.call_soon_threadsafe(item_queue.put_nowait, ("error", str(exc)))
                return
            loop.call_soon_threadsafe(item_queue.put_nowait, ("done", result))
        except Exception as exc:  # noqa: BLE001
            loop.call_soon_threadsafe(item_queue.put_nowait, ("error", str(exc)))

    executor_task = loop.run_in_executor(None, _run_in_thread)

    try:
        while True:
            kind, data_item = await item_queue.get()

            if kind == "chunk":
                stream_name, chunk = data_item  # type: ignore[misc]
                await manager.send(
                    websocket,
                    build_action_output(run_id, stream_name, chunk),
                )

            elif kind == "done":
                result = data_item  # type: ignore[assignment]
                status = "ok" if result["exit_code"] == 0 else "error"
                await manager.send(
                    websocket,
                    build_action_result(
                        run_id,
                        status,
                        result["exit_code"],
                        result["stdout"],
                        result["stderr"],
                    ),
                )
                logger.info(
                    "run %s finished: exit_code=%s status=%s",
                    run_id,
                    result["exit_code"],
                    status,
                )
                await _persist_audit(
                    exit_code=result["exit_code"],
                    stdout=result["stdout"],
                    stderr=result["stderr"],
                )
                break

            elif kind == "error":
                error_msg = str(data_item)
                logger.error("run %s error: %s", run_id, error_msg)
                await _persist_audit(exit_code=1, error_message=error_msg)
                await manager.send(
                    websocket,
                    build_error("execution_error", error_msg, request_id),
                )
                break

    finally:
        await executor_task


async def _handle_menu_request(
    websocket: WebSocket,
    data: dict,
    request_id: str | None,
) -> None:
    """Build the catalog from Mongo and reply with menu_data."""
    try:
        payload = MenuRequestPayload(**data.get("payload", {}))
    except Exception:
        await manager.send(
            websocket,
            build_error("invalid_payload", "menu_request payload is invalid", request_id),
        )
        return

    menu = await build_menu(team=payload.team, region=payload.region, env=payload.env)
    await manager.send(websocket, build_menu_data(menu["categories"], request_id))


async def _handle_message(websocket: WebSocket, raw: str, user: PublicUser) -> None:
    """Parse and dispatch a single inbound text message."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        await manager.send(websocket, build_error("invalid_json", "Message was not valid JSON"))
        return

    if not isinstance(data, dict) or not isinstance(data.get("type"), str):
        await manager.send(
            websocket,
            build_error("invalid_envelope", "Message does not match the v0 envelope", _request_id_of(data)),
        )
        return

    msg_type = data["type"]
    request_id = _request_id_of(data)

    if msg_type == TYPE_ACK:
        logger.debug("ack received: %s", data.get("payload"))
        return

    if msg_type == TYPE_ACTION_EXECUTE:
        await _handle_action_execute(websocket, data, request_id, user)
        return

    if msg_type == TYPE_MENU_REQUEST:
        await _handle_menu_request(websocket, data, request_id)
        return

    await manager.send(
        websocket,
        build_error("unknown_type", f"Unsupported message type: {msg_type}", request_id),
    )


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    user = await identify_ws_user(websocket)
    await manager.connect(websocket, user)
    heartbeat_task = asyncio.create_task(_heartbeat_loop(websocket))
    try:
        while True:
            raw = await websocket.receive_text()
            asyncio.create_task(_handle_message(websocket, raw, user))
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001 - log unexpected errors, then clean up
        logger.warning("WebSocket error: %s", exc)
    finally:
        heartbeat_task.cancel()
        try:
            await heartbeat_task
        except asyncio.CancelledError:
            pass
        await manager.disconnect(websocket)
