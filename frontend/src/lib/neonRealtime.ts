import "server-only";

import { createRealtime, rawSql } from "@neon/realtime/server";

export interface LiveTickerRow {
  id: string;
  title: string;
  message: string;
  sport: string;
  created_at: Date;
}

let realtimeInstance: ReturnType<typeof createRealtime> | undefined;

function getRealtime() {
  const secret = process.env.NEON_REALTIME_SECRET;
  const dbUrl = process.env.DATABASE_URL;
  if (!secret || !dbUrl) {
    throw new Error(
      "NEON_REALTIME_SECRET and DATABASE_URL must be configured on the server."
    );
  }
  return (realtimeInstance ??= createRealtime({
    secret,
    db: new URL(dbUrl).pathname.slice(1),
  }));
}

function liveTickerQuery() {
  return rawSql<LiveTickerRow>(
    `SELECT id, title, message, sport, created_at FROM live_ticker ORDER BY created_at DESC, id DESC LIMIT 10`
  );
}

export const sealLiveTicker = () =>
  getRealtime().query(liveTickerQuery()).seal();
