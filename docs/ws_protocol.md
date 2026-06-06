# WebSocket protocol (v0)

Canonical contract for client–server messages. Source: `docs/agent_implementation_plan.md` §6. Later slices extend this document **additively** (new `type` values only).

## Rules

- **Never repurpose** an existing `type`. Add new types when behavior changes.
- **Extend additively** — do not rename or remove fields in the v0 envelope without updating this doc and all consumers.
- **Always echo `request_id`** on server responses that correlate to a client request so the SPA can match replies to in-flight calls.

## Envelope (both directions)

Every message uses this shape:

```json
{
  "type": "string",
  "request_id": "string|null",
  "ts": "ISO-8601 string",
  "payload": {}
}
```

| Field | Description |
|-------|-------------|
| `type` | Message kind, e.g. `action_execute` |
| `request_id` | Client-generated correlation id; server echoes it on related responses |
| `ts` | ISO-8601 timestamp |
| `payload` | Type-specific body (object) |

## Core message types (v0)

| Direction | `type` | Payload (summary) | Added in |
|-----------|--------|-------------------|----------|
| s2c | `heartbeat` | `{ "interval_ms": 15000 }` | 1.1 |
| c2s | `ack` | `{ "for": "heartbeat" }` | 1.1 |
| s2c | `error` | `{ "code", "message", "request_id" }` | 1.1 |
| c2s | `action_execute` | `{ "intent_id", "params": {} }` | 1.2 |
| s2c | `action_ack` | `{ "request_id", "run_id" }` | 1.2 |
| s2c | `action_output` | `{ "run_id", "stream": "stdout\|stderr", "chunk" }` | 1.2 (stream) |
| s2c | `action_result` | `{ "run_id", "status", "exit_code", "stdout", "stderr" }` | 1.2 |
| c2s | `menu_request` | `{ "team?", "region?", "env?" }` | 2.1 |
| s2c | `menu_data` | `{ "categories": [...] }` | 2.1 |
| s2c | `approval_update` | `{ "request_id", "status", ... }` | 5.2 |

Direction legend: **c2s** = client to server, **s2c** = server to client.

## Related docs

- Connection flow: `docs/work flow.md`
- Build order and when each type is implemented: `docs/agent_implementation_plan.md`
