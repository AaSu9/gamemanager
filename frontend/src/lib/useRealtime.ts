"use client";

import { useEffect, useRef, useState } from "react";
import { API_BASE, WS_BASE } from "./api";

export interface RealtimeEventMsg {
  seq_id: number;
  event_id: string;
  event_type: string;
  entity_type: string;
  entity_id: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export function useRealtime(
  onEvent: (ev: RealtimeEventMsg) => void,
  tournamentId?: string
) {
  const [mode, setMode] = useState<"ws" | "polling" | "connecting">("connecting");
  const lastSeqRef = useRef(0);
  const seenIdsRef = useRef<Set<string>>(new Set());
  const cbRef = useRef(onEvent);
  cbRef.current = onEvent;

  useEffect(() => {
    let closed = false;
    let ws: WebSocket | null = null;
    let pollTimer: ReturnType<typeof setInterval> | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const dispatch = (msg: RealtimeEventMsg) => {
      if (!msg?.event_id || seenIdsRef.current.has(msg.event_id)) return;
      seenIdsRef.current.add(msg.event_id);
      if (msg.seq_id > lastSeqRef.current) lastSeqRef.current = msg.seq_id;
      cbRef.current(msg);
    };

    const pollOnce = async () => {
      try {
        const qs = new URLSearchParams({ after: String(lastSeqRef.current) });
        if (tournamentId) qs.set("tournament", tournamentId);
        const res = await fetch(`${API_BASE}/events/?${qs.toString()}`, {
          cache: "no-store",
        });
        if (!res.ok) return;
        const data = await res.json();
        if (typeof data.last_seq_id === "number" && data.last_seq_id > lastSeqRef.current) {
          lastSeqRef.current = data.last_seq_id;
        }
        for (const ev of data.events || []) dispatch(ev);
      } catch {
        // Silent retry on next interval
      }
    };

    const startPolling = () => {
      if (pollTimer || closed) return;
      setMode("polling");
      pollOnce();
      pollTimer = setInterval(pollOnce, 6000);
    };

    const connectWs = () => {
      if (closed) return;
      try {
        const url = tournamentId
          ? `${WS_BASE}/tournaments/${tournamentId}/`
          : `${WS_BASE}/live/`;
        ws = new WebSocket(url);
        ws.onopen = () => {
          if (closed) return;
          setMode("ws");
          pollOnce(); // Catch up any missed events
          if (pollTimer) {
            clearInterval(pollTimer);
            pollTimer = null;
          }
        };
        ws.onmessage = (e) => {
          try {
            const parsed = JSON.parse(e.data);
            if (parsed.event_id) dispatch(parsed);
          } catch {
            // ignore non-JSON frames
          }
        };
        ws.onerror = () => {
          ws?.close();
        };
        ws.onclose = () => {
          if (closed) return;
          startPolling();
          reconnectTimer = setTimeout(connectWs, 10000);
        };
      } catch {
        startPolling();
      }
    };

    connectWs();

    return () => {
      closed = true;
      ws?.close();
      if (pollTimer) clearInterval(pollTimer);
      if (reconnectTimer) clearTimeout(reconnectTimer);
    };
  }, [tournamentId]);

  return { mode };
}
