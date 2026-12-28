"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ShieldCheck,
  Check,
  X,
  FileDown,
  Sparkles,
  LogOut,
  Plus,
  History,
  CheckCircle2,
  Fingerprint,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { AdminOpsTab } from "@/components/AdminOpsTab";
import { AdminImportsBackupsTab } from "@/components/AdminImportsBackupsTab";
import { API_BASE, apiFetch } from "@/lib/api";
import { getCsrfToken } from "@/lib/csrf";
import type {
  BackupRecordItem,
  DashboardStats,
  DepartmentItem,
  DrawHistoryItem,
  FixtureBatchItem,
  ImportJobItem,
  ParticipantItem,
  ResultSubmissionItem,
  SportCategoryItem,
  TournamentItem,
  UserProfile,
  VenueItem,
} from "@/lib/types";

type AdminTab = "overview" | "management" | "fixtures" | "imports" | "pdfs";

const PDF_DOCS = [
  { key: "schedule", label: "Complete Tournament Schedule", fmt: "A4_LANDSCAPE" },
  { key: "sport_fixtures", label: "Sport-Wise Fixtures", fmt: "A4_LANDSCAPE" },
  { key: "bracket", label: "Knockout Brackets / Tie Sheets", fmt: "A3_LANDSCAPE" },
  { key: "round_robin", label: "Round-Robin Fixtures & Standings", fmt: "A4_LANDSCAPE" },
  { key: "scoresheet", label: "Individual Match Score Sheets", fmt: "A4_PORTRAIT" },
  { key: "team_list", label: "Team Registration Lists", fmt: "A4_PORTRAIT" },
  { key: "rankings", label: "Points Tables & Dept Rankings", fmt: "A4_PORTRAIT" },
  { key: "awards", label: "Winners, Champions & Awards", fmt: "A4_PORTRAIT" },
];

export default function AdminPanelPage() {
  const [tab, setTab] = useState<AdminTab>("overview");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [pending, setPending] = useState<ResultSubmissionItem[]>([]);
  const [categories, setCategories] = useState<SportCategoryItem[]>([]);
  const [tournaments, setTournaments] = useState<TournamentItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [venues, setVenues] = useState<VenueItem[]>([]);
  const [participants, setParticipants] = useState<ParticipantItem[]>([]);
  const [batches, setBatches] = useState<FixtureBatchItem[]>([]);
  const [draws, setDraws] = useState<DrawHistoryItem[]>([]);
  const [backups, setBackups] = useState<BackupRecordItem[]>([]);
  const [imports, setImports] = useState<ImportJobItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<
    Array<{ id: string; actor_username: string; action: string; summary: string; created_at: string }>
  >([]);

  const [newSportName, setNewSportName] = useState("");
  const [genCategory, setGenCategory] = useState("");
  const [genSeed, setGenSeed] = useState("");
  const [genFormat, setGenFormat] = useState("KNOCKOUT");
  const [pdfPageFormat, setPdfPageFormat] = useState("");
  const [pdfCategory, setPdfCategory] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    const me = await apiFetch<{ authenticated: boolean; user: UserProfile | null }>("/auth/me/");
    setUser(me.user);
    if (me.user && me.user.role === "ADMIN") {
      const [st, sub, cats, tList, dList, vList, pList, bList, drList, bkList, imList, logs] =
        await Promise.all([
          apiFetch<DashboardStats>("/dashboard/stats/"),
          apiFetch<{ results: ResultSubmissionItem[] }>("/result-submissions/?status=PENDING"),
          apiFetch<{ results: SportCategoryItem[] }>("/sport-categories/?page_size=50"),
          apiFetch<{ results: TournamentItem[] }>("/tournaments/?page_size=50"),
          apiFetch<{ results: DepartmentItem[] }>("/departments/?page_size=50"),
          apiFetch<{ results: VenueItem[] }>("/venues/?page_size=50"),
          apiFetch<{ results: ParticipantItem[] }>("/participants/?page_size=100"),
          apiFetch<{ results: FixtureBatchItem[] }>("/fixture-batches/?page_size=20"),
          apiFetch<{ results: DrawHistoryItem[] }>("/draws/?page_size=20"),
          apiFetch<{ results: BackupRecordItem[] }>("/backups/?page_size=20"),
          apiFetch<{ results: ImportJobItem[] }>("/imports/?page_size=20"),
          apiFetch<{ results: Array<{ id: string; actor_username: string; action: string; summary: string; created_at: string }> }>("/audit-logs/?page_size=20"),
        ]);
      setStats(st);
      setPending(sub.results || []);
      setCategories(cats.results || []);
      setTournaments(tList.results || []);
      setDepartments(dList.results || []);
      setVenues(vList.results || []);
      setParticipants(pList.results || []);
      setBatches(bList.results || []);
      setDraws(drList.results || []);
      setBackups(bkList.results || []);
      setImports(imList.results || []);
      setAuditLogs(logs.results || []);
    }
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const reviewResult = async (id: string, decision: "APPROVED" | "REJECTED") => {
    await apiFetch(`/result-submissions/${id}/review/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ decision, remarks: `Reviewed via Admin Panel (${decision})` }),
    });
    setMessage(`Result ${decision.toLowerCase()}. Official standings updated.`);
    load();
  };

  const addDynamicSport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSportName.trim()) return;
    await apiFetch("/sports/", {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ name: newSportName.trim() }),
    });
    setMessage(`Dynamic sport "${newSportName.trim()}" added with zero code changes!`);
    setNewSportName("");
    load();
  };

  const generateFixtures = async () => {
    if (!genCategory) return setMessage("Select a sport category first.");
    try {
      const res = await apiFetch<FixtureBatchItem>("/fixture-batches/generate/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({
          sport_category: genCategory,
          format: genFormat,
          seed_value: genSeed || undefined,
        }),
      });
      setMessage(
        `Generated ${res.quality_report.total_matches ?? 0} matches (${res.quality_report.status_label}). Review quality report and publish.`
      );
      load();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not generate fixtures.");
    }
  };

  const publishBatch = async (batchId: string) => {
    await apiFetch(`/fixture-batches/${batchId}/publish/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
    });
    setMessage("Fixture batch approved & published live!");
    load();
  };

  const verifyDraw = async (drawId: string) => {
    const res = await apiFetch<{ verified: boolean; seed_value: string }>(`/draws/${drawId}/verify/`);
    setMessage(
      res.verified
        ? `Draw seed "${res.seed_value}" VERIFIED — SHA-256 hash matches exact reproducible draw!`
        : `Draw verification FAILED for seed "${res.seed_value}".`
    );
  };

  const handleLogout = async () => {
    await apiFetch("/auth/logout/", { method: "POST", headers: { "X-CSRFToken": getCsrfToken() } });
    setUser(null);
  };

  if (!user || user.role !== "ADMIN") {
    return (
      <div className="min-h-screen">
        <Navbar />
        <main className="mx-auto max-w-lg px-4 py-20 text-center">
          <div className="stadium-card space-y-4 p-8">
            <ShieldCheck className="mx-auto h-10 w-10 text-sky-400" />
            <h1 className="text-2xl font-bold text-white">Admin Panel</h1>
            <p className="text-sm text-slate-400">
              Admin authentication is strictly required to manage sports, fixtures, result approvals, PDFs, imports, and backups.
            </p>
            <Link
              href="/login"
              className="inline-block rounded-lg bg-sky-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400"
            >
              Sign In as Admin
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const tabs: Array<{ id: AdminTab; label: string }> = [
    { id: "overview", label: "Overview & Approvals" },
    { id: "management", label: "Management & Archives" },
    { id: "fixtures", label: "Fixtures & Draws" },
    { id: "imports", label: "Imports & Backups" },
    { id: "pdfs", label: "PDF Center (8 Docs)" },
  ];

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Admin Control Center</h1>
            <p className="text-sm text-slate-400">
              {stats?.tournament?.name} · Real-time database metrics & governance
            </p>
          </div>
          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
          >
            <LogOut className="h-4 w-4" /> Sign Out
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-800 pb-3">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`rounded-lg px-4 py-2 text-xs font-semibold transition ${
                tab === t.id
                  ? "bg-sky-500 text-slate-950"
                  : "bg-slate-900/70 text-slate-300 hover:bg-slate-800"
              }`}
            >
              {t.label}
              {t.id === "overview" && pending.length > 0 && (
                <span className="ml-2 rounded-full bg-red-500 px-1.5 py-0.5 text-[10px] text-white">
                  {pending.length}
                </span>
              )}
            </button>
          ))}
        </div>

        {message && (
          <div className="flex items-center gap-2 rounded-xl border border-sky-500/30 bg-sky-500/10 p-3 text-sm text-sky-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {message}
          </div>
        )}

        {tab === "overview" && (
          <div className="space-y-6">
            <section className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
              {[
                { label: "Sports", val: stats?.totals.sports ?? 0 },
                { label: "Departments", val: stats?.totals.departments ?? 0 },
                { label: "Teams", val: stats?.totals.teams ?? 0 },
                { label: "Participants", val: stats?.totals.participants ?? 0 },
                { label: "Live Matches", val: stats?.totals.live ?? 0 },
                { label: "Pending Approvals", val: stats?.totals.pending_approvals ?? 0 },
              ].map((k) => (
                <div key={k.label} className="stadium-card p-4 text-center">
                  <div className="text-2xl font-bold text-white">{k.val}</div>
                  <div className="mt-0.5 text-[11px] uppercase tracking-wider text-slate-400">
                    {k.label}
                  </div>
                </div>
              ))}
            </section>

            <section className="stadium-card p-5">
              <h2 className="mb-3 text-lg font-bold text-white">
                Pending Result Approvals ({pending.length})
              </h2>
              {pending.length === 0 ? (
                <p className="text-xs text-slate-400">
                  All clear — no pending result submissions awaiting review.
                </p>
              ) : (
                <div className="space-y-2">
                  {pending.map((sub) => (
                    <div
                      key={sub.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3"
                    >
                      <div>
                        <div className="text-sm font-bold text-white">
                          {sub.match_code} — {sub.sport_name}
                          {sub.is_correction && (
                            <span className="ml-2 rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] text-amber-300">
                              CORRECTION: {sub.correction_reason}
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-400">
                          Submitted by {sub.submitted_by_username} · Winner:{" "}
                          <span className="text-sky-300">
                            {sub.is_draw ? "Draw" : sub.winner_name || "TBD"}
                          </span>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => reviewResult(sub.id, "APPROVED")}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                        >
                          <Check className="h-3.5 w-3.5" /> Approve
                        </button>
                        <button
                          onClick={() => reviewResult(sub.id, "REJECTED")}
                          className="inline-flex items-center gap-1 rounded-lg bg-red-500/20 px-3 py-1.5 text-xs font-semibold text-red-300 ring-1 ring-red-500/40 hover:bg-red-500/30"
                        >
                          <X className="h-3.5 w-3.5" /> Reject
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="stadium-card space-y-3 p-5">
              <div className="flex items-center gap-2">
                <Plus className="h-5 w-5 text-emerald-400" />
                <h2 className="text-base font-bold text-white">Add Dynamic Sport (Zero Code Change)</h2>
              </div>
              <form onSubmit={addDynamicSport} className="flex max-w-lg gap-2">
                <input
                  value={newSportName}
                  onChange={(e) => setNewSportName(e.target.value)}
                  placeholder="e.g. Kabaddi, Throwball, Athletics..."
                  className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  Add Sport
                </button>
              </form>
            </section>

            <section className="stadium-card p-5">
              <div className="mb-3 flex items-center gap-2">
                <History className="h-5 w-5 text-purple-400" />
                <h2 className="text-lg font-bold text-white">Recent Immutable Audit Logs</h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 uppercase text-slate-400">
                      <th className="pb-2 pr-3">Action</th>
                      <th className="pb-2 pr-3">Actor</th>
                      <th className="pb-2 pr-3">Summary</th>
                      <th className="pb-2 text-right">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {auditLogs.map((l) => (
                      <tr key={l.id}>
                        <td className="py-2 pr-3 font-mono text-sky-300">{l.action}</td>
                        <td className="py-2 pr-3 text-slate-300">{l.actor_username}</td>
                        <td className="py-2 pr-3 text-slate-400">{l.summary}</td>
                        <td className="py-2 text-right text-slate-500">
                          {new Date(l.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        )}

        {tab === "management" && (
          <AdminOpsTab
            tournaments={tournaments}
            departments={departments}
            venues={venues}
            participants={participants}
            categories={categories}
            onRefresh={load}
            onNotify={setMessage}
          />
        )}

        {tab === "fixtures" && (
          <div className="space-y-6">
            <section className="stadium-card space-y-4 p-5">
              <div className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-sky-400" />
                <h2 className="text-lg font-bold text-white">Intelligent Fixture Generator</h2>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <select
                  value={genCategory}
                  onChange={(e) => setGenCategory(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                >
                  <option value="">Select Sport Category...</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.registration_count} registered)
                    </option>
                  ))}
                </select>
                <select
                  value={genFormat}
                  onChange={(e) => setGenFormat(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                >
                  <option value="KNOCKOUT">Knockout</option>
                  <option value="SINGLE_ROUND_ROBIN">Single Round Robin</option>
                  <option value="DOUBLE_ROUND_ROBIN">Double Round Robin</option>
                  <option value="LEAGUE_KNOCKOUT">League + Knockout</option>
                  <option value="GROUP_KNOCKOUT">Group Stage + Knockout</option>
                  <option value="BEST_OF">Best-of Series</option>
                </select>
                <input
                  value={genSeed}
                  onChange={(e) => setGenSeed(e.target.value)}
                  placeholder="Optional PRNG seed"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
                />
              </div>
              <button
                onClick={generateFixtures}
                className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
              >
                Generate Conflict-Aware Schedule
              </button>
            </section>

            {/* Fixture Batches & Quality Reports */}
            <section className="stadium-card space-y-3 p-5">
              <h2 className="text-base font-bold text-white">Fixture Batches & Quality Reports</h2>
              {batches.length === 0 ? (
                <p className="text-xs text-slate-400">No fixture batches generated yet.</p>
              ) : (
                <div className="space-y-3">
                  {batches.map((b) => (
                    <div
                      key={b.id}
                      className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="font-bold text-white">{b.sport_category_name}</span> ·{" "}
                          <span className="text-sky-400">{b.format_used}</span> ·{" "}
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-bold">
                            {b.status}
                          </span>
                        </div>
                        {b.status === "DRAFT" && (
                          <button
                            onClick={() => publishBatch(b.id)}
                            className="rounded-lg bg-emerald-500 px-3 py-1 font-semibold text-slate-950 hover:bg-emerald-400"
                          >
                            Approve & Publish Live
                          </button>
                        )}
                      </div>
                      <div className="mt-2 flex flex-wrap gap-4 text-slate-400">
                        <span>Total: {b.quality_report.total_matches ?? 0}</span>
                        <span>Scheduled: {b.quality_report.scheduled_matches ?? 0}</span>
                        <span>Conflicts: {b.conflicts.length}</span>
                        <span>Min Rest: {b.quality_report.min_rest_minutes ?? 0}m</span>
                        <span>Avg Rest: {b.quality_report.avg_rest_minutes ?? 0}m</span>
                        {b.draw_seed && <span>Seed: <code className="text-sky-300">{b.draw_seed}</code></span>}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Auditable Knockout Draws */}
            <section className="stadium-card space-y-3 p-5">
              <div className="flex items-center gap-2">
                <Fingerprint className="h-5 w-5 text-purple-400" />
                <h2 className="text-base font-bold text-white">Auditable Knockout Draw History</h2>
              </div>
              {draws.length === 0 ? (
                <p className="text-xs text-slate-400">No knockout draws recorded yet.</p>
              ) : (
                <div className="space-y-2">
                  {draws.map((d) => (
                    <div
                      key={d.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <span className="font-bold text-white">{d.sport_category_name}</span> · Seed:{" "}
                        <code className="text-sky-300">{d.seed_value}</code> · Hash:{" "}
                        <code className="text-[10px] text-slate-500">{d.verification_hash.slice(0, 14)}…</code>
                      </div>
                      <button
                        onClick={() => verifyDraw(d.id)}
                        className="rounded-lg border border-purple-500/40 bg-purple-500/15 px-3 py-1 text-purple-200 hover:bg-purple-500/25"
                      >
                        Verify Seed Reproducibility
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}

        {tab === "imports" && (
          <AdminImportsBackupsTab
            backups={backups}
            imports={imports}
            onRefresh={load}
            onNotify={setMessage}
          />
        )}

        {tab === "pdfs" && (
          <section className="stadium-card space-y-4 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <FileDown className="h-5 w-5 text-sky-400" />
                <h2 className="text-lg font-bold text-white">Official Printable PDF Center (8 Mandatory Docs)</h2>
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  value={pdfCategory}
                  onChange={(e) => setPdfCategory(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
                >
                  <option value="">All Sport Categories</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <select
                  value={pdfPageFormat}
                  onChange={(e) => setPdfPageFormat(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
                >
                  <option value="">Auto Page Size</option>
                  <option value="A4_PORTRAIT">A4 Portrait</option>
                  <option value="A4_LANDSCAPE">A4 Landscape</option>
                  <option value="A3_LANDSCAPE">A3 Landscape</option>
                </select>
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {PDF_DOCS.map((doc) => {
                const params = new URLSearchParams();
                if (pdfCategory) params.set("sport_category", pdfCategory);
                if (pdfPageFormat) params.set("page_format", pdfPageFormat);
                const qs = params.toString();
                return (
                  <a
                    key={doc.key}
                    href={`${API_BASE}/reports/pdf/${doc.key}/${qs ? `?${qs}` : ""}`}
                    target="_blank"
                    rel="noreferrer"
                    className="stadium-card-hover flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-4"
                  >
                    <div className="text-sm font-semibold text-white">{doc.label}</div>
                    <div className="mt-2 text-[11px] font-medium text-sky-400">
                      {pdfPageFormat || doc.fmt} · Download PDF →
                    </div>
                  </a>
                );
              })}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
