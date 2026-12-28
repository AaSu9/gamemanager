import { NextResponse } from "next/server";
import { sealLiveTicker } from "@/lib/neonRealtime";

export const dynamic = "force-dynamic";

export async function POST() {
  try {
    const sealed = await sealLiveTicker();
    return NextResponse.json(sealed, {
      headers: { "Cache-Control": "private, no-store" },
    });
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Failed to seal Neon Realtime query.";
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
