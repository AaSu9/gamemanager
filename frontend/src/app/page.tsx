"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Calendar,
  FileDown,
  Medal,
  Radio,
  Share2,
  Trophy,
  Award as AwardIcon,
  Search,
  MapPin,
  GitBranch,
  BarChart3,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { BracketView } from "@/components/BracketView";
import { NeonRealtimeTicker } from "@/components/NeonRealtimeTicker";
import { API_BASE, apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/useRealtime";
import type {
  AwardItem,
  DashboardStats,
  DepartmentRankingItem,
  LeaderboardRow,
  MatchItem,
  SportItem,
  StandingItem,
} from "@/lib/types";

function StatusBadge({ status }: { status: string }) {
  if (status === "LIVE") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-500/20 px-2.5 py-0.5 text-[11px] font-bold text-red-300 ring-1 ring-red-500/40">
        <Radio className="h-3 w-3 animate-pulse" />
        LIVE
      </span>
    );
  }
  if (status === "APPROVED" || status === "COMPLETED") {
    return (
      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300 ring-1 ring-emerald-500/30">
        {status}
      </span>
    );
  }
  if (status === "POSTPONED") {
    return (
      <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-amber-300 ring-1 ring-amber-500/30">
        POSTPONED
      </span>
    );
  }
  return (
    <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300 ring-1 ring-sky-500/30">
      {status}
    </span>
  );
}

type ViewTab = "fixtures" | "bracket" | "standings" | "leaders";

export default function PublicHomePage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [sports, setSports] = useState<SportItem[]>([]);
  const [matches, setMatches] = useState<MatchItem[]>([]);
  const [rankings, setRankings] = useState<DepartmentRankingItem[]>([]);
  const [awards, setAwards] = useState<AwardItem[]>([]);
  const [standings, setStandings] = useState<StandingItem[]>([]);
  const [leaders, setLeaders] = useState<LeaderboardRow[]>([]);
  const [selectedSport, setSelectedSport] = useState<string>("ALL");
  const [viewTab, setViewTab] = useState<ViewTab>("fixtures");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [st, sp, mx, rk, aw, stnd, lb] = await Promise.all([
        apiFetch<DashboardStats>("/dashboard/stats/"),
        apiFetch<{ results: SportItem[] }>("/sports/?page_size=50"),
        apiFetch<{ results: MatchItem[] }>("/matches/?page_size=100"),
        apiFetch<{ results: DepartmentRankingItem[] }>("/department-rankings/?page_size=50"),
        apiFetch<{ results: AwardItem[] }>("/awards/?page_size=50"),
        apiFetch<{ results: StandingItem[] }>("/standings/?page_size=100"),
        apiFetch<LeaderboardRow[]>("/leaderboards/"),
      ]);
      setStats(st);
      setSports(sp.results || []);
      setMatches(mx.results || []);
      setRankings(rk.results || []);
      setAwards(aw.results || []);
      setStandings(stnd.results || []);
      setLeaders(Array.isArray(lb) ? lb : []);
      setError(null);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Unable to connect to SportsWeek Manager API."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const { mode } = useRealtime(
    useCallback(() => {
      loadData();
    }, [loadData]),
    stats?.tournament?.id
  );

  const filteredMatches = matches.filter((m) => {
    if (selectedSport !== "ALL" && m.sport_name !== selectedSport) return false;
    if (query.trim()) {
      const q = query.toLowerCase();
      const names = m.participants.map((p) => p.display_name.toLowerCase()).join(" ");
      return (
        m.match_code.toLowerCase().includes(q) ||
        m.sport_name.toLowerCase().includes(q) ||
        names.includes(q)
      );
    }
    return true;
  });

  const liveMatches = matches.filter((m) => m.status === "LIVE");
  const tournament = stats?.tournament;

  const shareWhatsApp = async (text: string) => {
    try {
      const res = await apiFetch<{ url: string }>(
        `/share/whatsapp/?text=${encodeURIComponent(text)}&path=/`
      );
      window.open(res.url, "_blank", "noopener,noreferrer");
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen">
      <Navbar liveMode={mode} />

      <main className="mx-auto max-w-7xl space-y-8 px-4 py-8 sm:px-6 lg:px-8">
        {/* Championship Hero */}
        <section className="stadium-card relative overflow-hidden p-6 sm:p-10">
          <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-sky-500/10 blur-3xl" />
          <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-2xl space-y-3">
              <div className="inline-flex items-center gap-2 rounded-full bg-sky-500/15 px-3 py-1 text-xs font-semibold text-sky-300 ring-1 ring-sky-500/30">
                <Trophy className="h-3.5 w-3.5" />
                {tournament ? `${tournament.college_name} · ${tournament.year}` : "Official Tournament Portal"}
              </div>
              <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-5xl">
                {tournament?.name || "Annual College Sports Week"}
              </h1>
              <p className="text-sm text-slate-300 sm:text-base">
                Live scoreboard, fixtures, knockout brackets, verified results,
                department championship rankings, and printable PDF sheets.
              </p>
              <div className="flex flex-wrap gap-3 pt-2">
                <a
                  href={`${API_BASE}/reports/pdf/schedule/`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400"
                >
                  <FileDown className="h-4 w-4" />
                  Schedule PDF
                </a>
                <a
                  href={`${API_BASE}/reports/pdf/rankings/`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/70 px-4 py-2.5 text-sm font-semibold text-white transition hover:border-sky-500/50"
                >
                  <Medal className="h-4 w-4 text-yellow-400" />
                  Rankings PDF
                </a>
                <button
                  onClick={() =>
                    shareWhatsApp(
                      `Follow live scores & fixtures for ${tournament?.name || "SportsWeek Manager"}!`
                    )
                  }
                  className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm font-semibold text-emerald-300 transition hover:bg-emerald-500/20"
                >
                  <Share2 className="h-4 w-4" />
                  Share on WhatsApp
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-2">
              {[
                { label: "Sports", val: stats?.totals.sports ?? "—", color: "text-sky-400" },
                { label: "Departments", val: stats?.totals.departments ?? "—", color: "text-indigo-400" },
                { label: "Live Now", val: stats?.totals.live ?? 0, color: "text-red-400" },
                { label: "Matches", val: stats?.totals.matches ?? 0, color: "text-emerald-400" },
              ].map((kpi) => (
                <div
                  key={kpi.label}
                  className="rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3 text-center"
                >
                  <div className={`text-2xl font-bold ${kpi.color}`}>{kpi.val}</div>
                  <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    {kpi.label}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {error && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">
            Backend API not reachable right now ({error}). Start the Django server at{" "}
            <code className="rounded bg-black/30 px-1.5 py-0.5">{API_BASE}</code> to load live database data.
          </div>
        )}

        <NeonRealtimeTicker
          realtimeUrl={process.env.NEXT_PUBLIC_NEON_REALTIME_URL || ""}
        />

        {/* Live Matches Section */}
        {liveMatches.length > 0 && (
          <section className="space-y-4">
            <div className="flex items-center gap-2">
              <Radio className="h-5 w-5 animate-pulse text-red-400" />
              <h2 className="text-xl font-bold text-white">Live Scoreboard</h2>
            </div>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {liveMatches.map((m) => (
                <div
                  key={m.id}
                  className="stadium-card stadium-card-hover border-red-500/30 p-5"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <span
                      className="text-xs font-bold uppercase tracking-wider"
                      style={{ color: m.sport_accent || "#38bdf8" }}
                    >
                      {m.sport_name} · {m.round_label}
                    </span>
                    <StatusBadge status={m.status} />
                  </div>
                  <div className="space-y-2.5">
                    {m.participants.map((p) => (
                      <div key={p.id} className="flex items-center justify-between">
                        <span className="font-semibold text-white">{p.display_name}</span>
                        <span className="text-xl font-extrabold text-sky-300">
                          {p.score_display || "0"}
                        </span>
                      </div>
                    ))}
                  </div>
                  <div className="mt-4 flex items-center gap-2 text-xs text-slate-400">
                    <MapPin className="h-3.5 w-3.5" />
                    {m.venue_name} · {m.match_code}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Sports Filter Pills */}
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">Sports & Events</h2>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setSelectedSport("ALL")}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                selectedSport === "ALL"
                  ? "bg-sky-500 text-slate-950"
                  : "border border-slate-700 bg-slate-900/60 text-slate-300 hover:border-sky-500/40"
              }`}
            >
              All Sports
            </button>
            {sports.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedSport(s.name)}
                className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  selectedSport === s.name
                    ? "bg-sky-500 text-slate-950"
                    : "border border-slate-700 bg-slate-900/60 text-slate-300 hover:border-sky-500/40"
                }`}
              >
                <span
                  className="mr-1.5 inline-block h-2 w-2 rounded-full"
                  style={{ backgroundColor: s.accent_color }}
                />
                {s.name}
              </button>
            ))}
          </div>
        </section>

        {/* Main Grid: Tabbed Hub + Department Tally */}
        <section className="grid gap-6 lg:grid-cols-3">
          <div className="stadium-card space-y-4 p-5 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
              <div className="flex flex-wrap gap-2">
                {[
                  { id: "fixtures" as ViewTab, label: "Fixtures & Results", icon: Calendar },
                  { id: "bracket" as ViewTab, label: "Knockout Bracket", icon: GitBranch },
                  { id: "standings" as ViewTab, label: "Standings", icon: Medal },
                  { id: "leaders" as ViewTab, label: "Player Leaders", icon: BarChart3 },
                ].map((t) => {
                  const Icon = t.icon;
                  return (
                    <button
                      key={t.id}
                      onClick={() => setViewTab(t.id)}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        viewTab === t.id
                          ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40"
                          : "text-slate-400 hover:bg-slate-800/70 hover:text-white"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {t.label}
                    </button>
                  );
                })}
              </div>
              {viewTab === "fixtures" && (
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-2 h-3.5 w-3.5 text-slate-400" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search team or code..."
                    className="w-48 rounded-lg border border-slate-700 bg-slate-950/70 py-1.5 pl-8 pr-3 text-xs text-white placeholder-slate-500 focus:border-sky-500 focus:outline-none"
                  />
                </div>
              )}
            </div>

            {viewTab === "fixtures" &&
              (loading ? (
                <div className="py-12 text-center text-sm text-slate-400">
                  Loading fixtures from database...
                </div>
              ) : filteredMatches.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-700 py-12 text-center text-sm text-slate-400">
                  No fixtures published yet for this filter.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                        <th className="pb-2.5 pr-3">Match</th>
                        <th className="pb-2.5 pr-3">Participants</th>
                        <th className="pb-2.5 pr-3">Schedule</th>
                        <th className="pb-2.5 text-right">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {filteredMatches.slice(0, 30).map((m) => {
                        const a = m.participants[0];
                        const b = m.participants[1];
                        return (
                          <tr key={m.id} className="hover:bg-slate-800/30">
                            <td className="py-3 pr-3">
                              <div className="font-semibold text-white">{m.sport_name}</div>
                              <div className="text-xs text-slate-400">
                                {m.match_code} · {m.round_label}
                              </div>
                            </td>
                            <td className="py-3 pr-3 text-slate-200">
                              {a?.display_name || "TBD"}{" "}
                              <span className="font-bold text-sky-400">{a?.score_display || ""}</span>{" "}
                              <span className="text-slate-500">vs</span>{" "}
                              {b?.display_name || "TBD"}{" "}
                              <span className="font-bold text-sky-400">{b?.score_display || ""}</span>
                            </td>
                            <td className="py-3 pr-3 text-xs text-slate-400">
                              <div>{m.scheduled_date || "TBD"}</div>
                              <div>
                                {m.start_time ? m.start_time.slice(0, 5) : "--:--"} · {m.venue_name}
                              </div>
                            </td>
                            <td className="py-3 text-right">
                              <StatusBadge status={m.status} />
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ))}

            {viewTab === "bracket" && <BracketView matches={filteredMatches} />}

            {viewTab === "standings" &&
              (standings.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-700 py-10 text-center text-sm text-slate-400">
                  No official standings yet. Standings update only after Admin approves match results.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 uppercase text-slate-400">
                        <th className="pb-2">#</th>
                        <th className="pb-2">Team / Player</th>
                        <th className="pb-2">Event</th>
                        <th className="pb-2 text-center">P</th>
                        <th className="pb-2 text-center">W</th>
                        <th className="pb-2 text-center">D</th>
                        <th className="pb-2 text-center">L</th>
                        <th className="pb-2 text-right">Diff</th>
                        <th className="pb-2 text-right">Pts</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {standings.map((s) => (
                        <tr key={s.id}>
                          <td className="py-2 font-bold text-slate-400">{s.rank}</td>
                          <td className="py-2 font-semibold text-white">{s.team_name}</td>
                          <td className="py-2 text-slate-400">{s.sport_category_name}</td>
                          <td className="py-2 text-center">{s.played}</td>
                          <td className="py-2 text-center text-emerald-400">{s.won}</td>
                          <td className="py-2 text-center text-slate-400">{s.drawn}</td>
                          <td className="py-2 text-center text-red-400">{s.lost}</td>
                          <td className="py-2 text-right">{s.difference}</td>
                          <td className="py-2 text-right font-bold text-sky-400">{s.points}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}

            {viewTab === "leaders" &&
              (leaders.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-700 py-10 text-center text-sm text-slate-400">
                  No approved player statistics yet.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 uppercase text-slate-400">
                        <th className="pb-2">Player</th>
                        <th className="pb-2">Dept</th>
                        <th className="pb-2">Sport</th>
                        <th className="pb-2">Stat</th>
                        <th className="pb-2 text-right">Total</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {leaders.map((row, idx) => (
                        <tr key={`${row.participant_id}-${row.stat_key}-${idx}`}>
                          <td className="py-2 font-semibold text-white">{row.participant__full_name}</td>
                          <td className="py-2 text-slate-400">{row.participant__department__code}</td>
                          <td className="py-2 text-slate-300">{row.sport__name}</td>
                          <td className="py-2 uppercase text-sky-300">{row.stat_key}</td>
                          <td className="py-2 text-right font-bold text-white">{row.total}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
          </div>

          {/* Department Championship & Medal Tally */}
          <div className="stadium-card space-y-4 p-5">
            <div className="flex items-center gap-2">
              <Medal className="h-5 w-5 text-yellow-400" />
              <h2 className="text-lg font-bold text-white">Department Tally</h2>
            </div>

            {rankings.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-700 py-8 text-center text-xs text-slate-400">
                No official awards approved yet. Rankings update automatically when
                Admin approves results and awards.
              </div>
            ) : (
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-[11px] uppercase text-slate-400">
                    <th className="pb-2">#</th>
                    <th className="pb-2">Dept</th>
                    <th className="pb-2 text-center text-yellow-400">G</th>
                    <th className="pb-2 text-center text-slate-300">S</th>
                    <th className="pb-2 text-center text-orange-400">B</th>
                    <th className="pb-2 text-right">Pts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {rankings.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2.5 font-bold text-slate-400">{r.rank}</td>
                      <td className="py-2.5 font-semibold text-white">{r.department_code}</td>
                      <td className="py-2.5 text-center font-semibold text-yellow-300">{r.gold}</td>
                      <td className="py-2.5 text-center text-slate-300">{r.silver}</td>
                      <td className="py-2.5 text-center text-orange-300">{r.bronze}</td>
                      <td className="py-2.5 text-right font-bold text-sky-400">{r.total_points}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {tournament?.ranking_methodology && (
              <p className="rounded-lg bg-slate-900/80 p-3 text-xs leading-relaxed text-slate-400">
                <strong className="text-slate-300">Methodology:</strong>{" "}
                {tournament.ranking_methodology}
              </p>
            )}

            <div className="border-t border-slate-800 pt-4">
              <div className="mb-2 flex items-center gap-2 text-sm font-bold text-white">
                <AwardIcon className="h-4 w-4 text-purple-400" />
                Recent Awards
              </div>
              {awards.length === 0 ? (
                <p className="text-xs text-slate-500">No awards published yet.</p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {awards.slice(0, 5).map((a) => (
                    <li
                      key={a.id}
                      className="flex items-center justify-between rounded-lg bg-slate-900/60 px-3 py-2"
                    >
                      <span className="font-medium text-white">{a.title}</span>
                      <span className="text-sky-400">
                        {a.participant_name || a.team_name || a.department_code}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
