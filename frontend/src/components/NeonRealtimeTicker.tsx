"use client";

import { useCallback, useEffect, useState } from "react";
import {
  createRealtimeClient,
  type SealedLiveQuery,
} from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import { Zap } from "lucide-react";

interface LiveTickerRow {
  id: string;
  title: string;
  message: string;
  sport: string;
  created_at: string | Date;
}

function TickerSubscriber({
  sealedQuery,
  refreshQuery,
}: {
  sealedQuery: SealedLiveQuery<LiveTickerRow>;
  refreshQuery: () => Promise<SealedLiveQuery<LiveTickerRow>>;
}) {
  const { data, status, error } = useLiveQuery(sealedQuery, { refreshQuery });

  if (status === "error") {
    return (
      <p className="text-xs text-amber-300">
        Neon Realtime disconnected: {error?.message || "unknown error"}
      </p>
    );
  }

  if (data === undefined) {
    return (
      <p className="text-xs text-slate-400">
        Subscribing to Neon Realtime live ticker...
      </p>
    );
  }

  if (data.length === 0) {
    return (
      <p className="text-xs text-slate-400">
        Live stream connected — waiting for updates in <code>live_ticker</code>.
      </p>
    );
  }

  return (
    <ul className="space-y-2">
      {data.map((row) => (
        <li
          key={row.id}
          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/70 px-3 py-2 text-xs"
        >
          <div>
            <span className="mr-2 rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold uppercase text-emerald-300">
              {row.sport || "LIVE"}
            </span>
            <strong className="text-white">{row.title}</strong>
            <span className="ml-2 text-slate-300">{row.message}</span>
          </div>
          <span className="text-[10px] text-slate-500">
            {new Date(row.created_at).toLocaleTimeString()}
          </span>
        </li>
      ))}
    </ul>
  );
}

function NeonRealtimeTickerInner({ realtimeUrl }: { realtimeUrl: string }) {
  const [client] = useState(() => createRealtimeClient({ url: realtimeUrl }));
  const [sealed, setSealed] = useState<SealedLiveQuery<LiveTickerRow> | null>(
    null
  );
  const [err, setErr] = useState<string | null>(null);

  const refreshQuery = useCallback(async () => {
    const res = await fetch("/api/live-ticker/seal", {
      method: "POST",
      cache: "no-store",
    });
    if (!res.ok) {
      throw new Error(`Couldn't seal live query (${res.status})`);
    }
    return (await res.json()) as SealedLiveQuery<LiveTickerRow>;
  }, []);

  useEffect(() => {
    let active = true;
    refreshQuery()
      .then((q) => {
        if (active) setSealed(q);
      })
      .catch((e) => {
        if (active) setErr(e instanceof Error ? e.message : "Realtime error");
      });
    return () => {
      active = false;
    };
  }, [refreshQuery]);

  return (
    <section className="stadium-card space-y-3 border-emerald-500/25 p-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2 text-sm font-bold text-white">
          <Zap className="h-4 w-4 text-emerald-400" />
          Neon Realtime Live Feed
        </div>
        <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 ring-1 ring-emerald-500/30">
          Live SQL
        </span>
      </div>
      {err ? (
        <p className="text-xs text-amber-300">{err}</p>
      ) : !sealed ? (
        <p className="text-xs text-slate-400">Initializing live query...</p>
      ) : (
        <RealtimeProvider client={client}>
          <TickerSubscriber sealedQuery={sealed} refreshQuery={refreshQuery} />
        </RealtimeProvider>
      )}
    </section>
  );
}

export function NeonRealtimeTicker({ realtimeUrl }: { realtimeUrl: string }) {
  if (!realtimeUrl || !realtimeUrl.startsWith("ws")) return null;
  return <NeonRealtimeTickerInner realtimeUrl={realtimeUrl} />;
}
