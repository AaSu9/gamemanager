"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ShieldCheck,
  Check,
  X,
  FileDown,
  DatabaseBackup,
  Sparkles,
  LogOut,
  Plus,
  History,
  FileSpreadsheet,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { API_BASE, apiFetch } from "@/lib/api";
import type {
  DashboardStats,
  ResultSubmissionItem,
  SportCategoryItem,
  UserProfile,
} from "@/lib/types";

function getCsrfToken(): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(/(^| )csrftoken=([^;]+)/);
  return m ? decodeURIComponent(m[2]) : "";
}

const PDF_DOCS = [
  { key: "schedule", label: "Complete Tournament Schedule", fmt: "A4 Landscape" },
  { key: "sport_fixtures", label: "Sport-Wise Fixtures", fmt: "A4 Landscape" },
  { key: "bracket", label: "Knockout Brackets / Tie Sheets", fmt: "A3 Landscape" },
  { key: "round_robin", label: "Round-Robin Fixtures & Standings", fmt: "A4 Landscape" },
  { key: "scoresheet", label: "Individual Match Score Sheets", fmt: "A4 Portrait" },
  { key: "team_list", label: "Team Registration Lists", fmt: "A4 Portrait" },
  { key: "rankings", label: "Points Tables & Dept Rankings", fmt: "A4 Portrait" },
  { key: "awards", label: "Winners, Champions & Awards", fmt: "A4 Portrait" },
];

export default function AdminPanelPage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [pending, setPending] = useState<ResultSubmissionItem[]>([]);
  const [categories, setCategories] = useState<SportCategoryItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<
    Array<{ id: string; actor_username: string; action: string; summary: string; created_at: string }>
  >([]);
  const [newSportName, setNewSportName] = useState("");
  const [genCategory, setGenCategory] = useState("");
  const [genSeed, setGenSeed] = useState("");
  const [genFormat, setGenFormat] = useState("KNOCKOUT");
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    const me = await apiFetch<{ authenticated: boolean; user: UserProfile | null }>("/auth/me/");
    setUser(me.user);
    if (me.user && me.user.role === "ADMIN") {
      const [st, sub, cats, logs] = await Promise.all([
        apiFetch<DashboardStats>("/dashboard/stats/"),
        apiFetch<{ results: ResultSubmissionItem[] }>("/result-submissions/?status=PENDING"),
        apiFetch<{ results: SportCategoryItem[] }>("/sport-categories/?page_size=50"),
        apiFetch<{ results: Array<{ id: string; actor_username: string; action: string; summary: string; created_at: string }> }>("/audit-logs/?page_size=15"),
      ]);
      setStats(st);
      setPending(sub.results || []);
      setCategories(cats.results || []);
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
    setMessage(`Result ${decision.toLowerCase()}. Standings recalculated.`);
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
    setNewSportName("");
    setMessage(`Dynamic sport "${newSportName.trim()}" added with zero code changes!`);
    load();
  };

  const generateFixtures = async () => {
    if (!genCategory) return;
    try {
      const res = await apiFetch<{ id: string; quality_report: { total_matches: number; status_label: string } }>(
        "/fixture-batches/generate/",
        {
          method: "POST",
          headers: { "X-CSRFToken": getCsrfToken() },
          body: JSON.stringify({
            sport_category: genCategory,
            format: genFormat,
            seed_value: genSeed || undefined,
          }),
        }
      );
      setMessage(
        `Generated ${res.quality_report.total_matches} matches (${res.quality_report.status_label}). Approve batch to publish.`
      );
      load();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not generate fixtures.");
    }
  };

  const createBackup = async () => {
    const rec = await apiFetch<{ filename: string; size_bytes: number }>(
      "/backups/create_backup/",
      {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ notes: "Manual Admin Panel backup" }),
      }
    );
    setMessage(`Backup created: ${rec.filename} (${rec.size_bytes} bytes)`);
    load();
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
          <div className="flex items-center gap-2">
            <button
              onClick={createBackup}
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2 text-xs font-semibold text-emerald-300 hover:bg-emerald-500/20"
            >
              <DatabaseBackup className="h-4 w-4" />
              Create Backup
            </button>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" />
              Sign Out
            </button>
          </div>
        </div>

        {message && (
          <div className="rounded-xl border border-sky-500/30 bg-sky-500/10 p-3 text-sm text-sky-200">
            {message}
          </div>
        )}

        {/* KPI Grid */}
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

        {/* Result Approvals Queue */}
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
                          CORRECTION
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-400">
                      Submitted by {sub.submitted_by_username} · Winner:{" "}
                      <span className="text-sky-300">{sub.is_draw ? "Draw" : sub.winner_name || "TBD"}</span>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => reviewResult(sub.id, "APPROVED")}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Approve
                    </button>
                    <button
                      onClick={() => reviewResult(sub.id, "REJECTED")}
                      className="inline-flex items-center gap-1 rounded-lg bg-red-500/20 px-3 py-1.5 text-xs font-semibold text-red-300 ring-1 ring-red-500/40 hover:bg-red-500/30"
                    >
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Fixture Generator + Dynamic Sports */}
        <section className="grid gap-6 lg:grid-cols-2">
          <div className="stadium-card space-y-4 p-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-sky-400" />
              <h2 className="text-lg font-bold text-white">Intelligent Fixture Generator</h2>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <select
                value={genCategory}
                onChange={(e) => setGenCategory(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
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
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="KNOCKOUT">Knockout</option>
                <option value="SINGLE_ROUND_ROBIN">Single Round Robin</option>
                <option value="DOUBLE_ROUND_ROBIN">Double Round Robin</option>
                <option value="LEAGUE_KNOCKOUT">League + Knockout</option>
                <option value="GROUP_KNOCKOUT">Group Stage + Knockout</option>
                <option value="BEST_OF">Best-of Series</option>
              </select>
            </div>
            <input
              value={genSeed}
              onChange={(e) => setGenSeed(e.target.value)}
              placeholder="Optional auditable random draw seed (e.g. ACSW-2026-DRAW1)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
            <button
              onClick={generateFixtures}
              className="rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400"
            >
              Generate Conflict-Aware Schedule
            </button>
          </div>

          <div className="stadium-card space-y-4 p-5">
            <div className="flex items-center gap-2">
              <Plus className="h-5 w-5 text-emerald-400" />
              <h2 className="text-lg font-bold text-white">Add Dynamic Sport (No Code Change)</h2>
            </div>
            <form onSubmit={addDynamicSport} className="flex gap-2">
              <input
                value={newSportName}
                onChange={(e) => setNewSportName(e.target.value)}
                placeholder="e.g. Kabaddi, Throwball, Athletics..."
                className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <button
                type="submit"
                className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-emerald-400"
              >
                Add Sport
              </button>
            </form>
            <div className="border-t border-slate-800 pt-3">
              <div className="mb-2 flex items-center gap-2 text-sm font-bold text-white">
                <FileSpreadsheet className="h-4 w-4 text-sky-400" />
                Excel Import Templates
              </div>
              <div className="flex flex-wrap gap-2">
                {["DEPARTMENTS", "PARTICIPANTS", "TEAMS", "REGISTRATIONS"].map((t) => (
                  <a
                    key={t}
                    href={`${API_BASE}/imports/template/?type=${t}`}
                    className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-sky-500/50"
                  >
                    {t} .xlsx
                  </a>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Mandatory 8 PDF Hub */}
        <section className="stadium-card p-5">
          <div className="mb-3 flex items-center gap-2">
            <FileDown className="h-5 w-5 text-sky-400" />
            <h2 className="text-lg font-bold text-white">Official Printable PDF Center (8 Mandatory Docs)</h2>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {PDF_DOCS.map((doc) => (
              <a
                key={doc.key}
                href={`${API_BASE}/reports/pdf/${doc.key}/`}
                target="_blank"
                rel="noreferrer"
                className="stadium-card-hover flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-3.5"
              >
                <div className="text-sm font-semibold text-white">{doc.label}</div>
                <div className="mt-2 text-[11px] font-medium text-sky-400">{doc.fmt} · Download PDF →</div>
              </a>
            ))}
          </div>
        </section>

        {/* Audit Logs */}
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
      </main>
    </div>
  );
}
