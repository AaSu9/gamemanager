"use client";

import type { MatchItem } from "@/lib/types";

export function BracketView({ matches }: { matches: MatchItem[] }) {
  const bracketMatches = matches.filter(
    (m) => m.stage !== "LEAGUE" && m.stage !== "GROUP" && m.stage !== "SERIES"
  );

  if (bracketMatches.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-700 py-10 text-center text-sm text-slate-400">
        No knockout bracket matches generated for this category yet.
      </div>
    );
  }

  const roundsMap = new Map<number, MatchItem[]>();
  for (const m of bracketMatches) {
    const existing = roundsMap.get(m.round_number) || [];
    existing.push(m);
    roundsMap.set(m.round_number, existing);
  }

  const roundNums = Array.from(roundsMap.keys()).sort((a, b) => a - b);

  return (
    <div className="flex gap-5 overflow-x-auto pb-3">
      {roundNums.map((rnum) => {
        const list = (roundsMap.get(rnum) || []).sort(
          (a, b) => a.match_code.localeCompare(b.match_code)
        );
        const label = list[0]?.round_label || `Round ${rnum}`;
        return (
          <div key={rnum} className="min-w-[230px] flex-shrink-0 space-y-3">
            <div className="rounded-lg bg-slate-900/90 px-3 py-1.5 text-center text-xs font-bold uppercase tracking-wider text-sky-400 ring-1 ring-slate-800">
              {label}
            </div>
            <div className="flex flex-col justify-around gap-4">
              {list.map((m) => {
                const a = m.participants[0];
                const b = m.participants[1];
                return (
                  <div
                    key={m.id}
                    className="rounded-xl border border-slate-800 bg-slate-900/75 p-3 text-xs shadow-lg"
                  >
                    <div className="mb-2 flex items-center justify-between text-[10px] text-slate-400">
                      <span className="font-mono">{m.match_code}</span>
                      <span
                        className={`rounded px-1.5 py-0.5 font-semibold ${
                          m.status === "LIVE"
                            ? "bg-red-500/20 text-red-300"
                            : m.status === "APPROVED"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        {m.status}
                      </span>
                    </div>
                    {[a, b].map((p, idx) => (
                      <div
                        key={p?.id || idx}
                        className={`flex items-center justify-between rounded-md px-2 py-1.5 ${
                          p?.is_winner
                            ? "bg-emerald-500/15 font-bold text-emerald-200"
                            : "text-slate-200"
                        }`}
                      >
                        <span className="truncate pr-2">
                          {p?.display_name || "TBD"}
                        </span>
                        <span className="font-mono font-bold text-sky-400">
                          {p?.score_display || "-"}
                        </span>
                      </div>
                    ))}
                    <div className="mt-2 text-[10px] text-slate-500">
                      {m.scheduled_date || "TBD"}{" "}
                      {m.start_time ? `· ${m.start_time.slice(0, 5)}` : ""}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
