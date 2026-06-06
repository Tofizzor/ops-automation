import { useCallback, useEffect, useRef, useState } from "react";

const BASE_BACKOFF_MS = 500;
const MAX_BACKOFF_MS = 30000;

function makeRequestId() {
  if (globalThis.crypto?.randomUUID) {
    return globalThis.crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function buildWsUrl(path) {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}${path}`;
}

/**
 * Manage a native WebSocket to `path` (proxied to the backend /ws) with:
 * - auto-reconnect using capped exponential backoff
 * - connection status: "connecting" | "connected" | "reconnecting" | "disconnected"
 * - send(type, payload) that wraps values in the v0 envelope and generates request_id
 * - subscribe(listener) for inbound messages
 * - automatic `ack` replies to server `heartbeat` messages
 */
export function useSocket(path = "/ws") {
  const [status, setStatus] = useState("connecting");
  const [lastMessage, setLastMessage] = useState(null);

  const socketRef = useRef(null);
  const listenersRef = useRef(new Set());

  const send = useCallback((type, payload = {}, requestId) => {
    const request_id = requestId ?? makeRequestId();
    const socket = socketRef.current;
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(
        JSON.stringify({ type, request_id, ts: new Date().toISOString(), payload })
      );
    }
    return request_id;
  }, []);

  const subscribe = useCallback((listener) => {
    listenersRef.current.add(listener);
    return () => {
      listenersRef.current.delete(listener);
    };
  }, []);

  useEffect(() => {
    let stopped = false;
    let attempts = 0;
    let reconnectTimer = null;

    const open = () => {
      if (stopped) return;
      const socket = new WebSocket(buildWsUrl(path));
      socketRef.current = socket;
      setStatus(attempts === 0 ? "connecting" : "reconnecting");

      socket.onopen = () => {
        if (stopped) {
          socket.close();
          return;
        }
        attempts = 0;
        setStatus("connected");
      };

      socket.onmessage = (event) => {
        let message;
        try {
          message = JSON.parse(event.data);
        } catch {
          return;
        }
        if (message?.type === "heartbeat") {
          send("ack", { for: "heartbeat" });
        }
        setLastMessage(message);
        listenersRef.current.forEach((listener) => {
          try {
            listener(message);
          } catch {
            // a faulty listener must not break the socket
          }
        });
      };

      socket.onclose = () => {
        if (socketRef.current === socket) {
          socketRef.current = null;
        }
        if (stopped) {
          setStatus("disconnected");
          return;
        }
        attempts += 1;
        const delay = Math.min(BASE_BACKOFF_MS * 2 ** (attempts - 1), MAX_BACKOFF_MS);
        setStatus("reconnecting");
        reconnectTimer = setTimeout(open, delay);
      };

      socket.onerror = () => {
        socket.close();
      };
    };

    open();

    return () => {
      stopped = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      const socket = socketRef.current;
      if (socket) socket.close();
      socketRef.current = null;
    };
  }, [path, send]);

  return { status, lastMessage, send, subscribe };
}
