"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ClipboardEdit, Radio, Send, LogOut, CheckCircle2, Save, FileWarning } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";
import { getCsrfToken } from "@/lib/csrf";
import type { MatchItem, ResultSubmissionItem, UserProfile } from "@/lib/types";

const SPORT_FIELDS: Record<string, Array<{ key: string; label: string; type?: string }>> = {
  FUTSAL: [
    { key: "goals_a", label: "Goals (A)" },
    { key: "goals_b", label: "Goals (B)" },
    { key: "yellow_cards_a", label: "Yellow Cards (A)" },
    { key: "yellow_cards_b", label: "Yellow Cards (B)" },
    { key: "red_cards_a", label: "Red Cards (A)" },
    { key: "red_cards_b", label: "Red Cards (B)" },
  ],
  CRICKET: [
    { key: "runs_a", label: "Runs (A)" },
    { key: "wickets_a", label: "Wickets (A)" },
    { key: "overs_a", label: "Overs (A)", type: "text" },
    { key: "runs_b", label: "Runs (B)" },
    { key: "wickets_b", label: "Wickets (B)" },
    { key: "overs_b", label: "Overs (B)", type: "text" },
    { key: "player_of_match", label: "Player of the Match", type: "text" },
  ],
  BASKETBALL: [
    { key: "points_a", label: "Points (A)" },
    { key: "points_b", label: "Points (B)" },
    { key: "fouls_a", label: "Fouls (A)" },
    { key: "fouls_b", label: "Fouls (B)" },
  ],
  VOLLEYBALL: [
    { key: "sets_a", label: "Sets Won (A)" },
    { key: "sets_b", label: "Sets Won (B)" },
    { key: "set_scores", label: "Set Scores (e.g. 25-21, 25-19)", type: "text" },
  ],
  BADMINTON: [
    { key: "games_a", label: "Games Won (A)" },
    { key: "games_b", label: "Games Won (B)" },
    { key: "game_scores", label: "Game Scores (e.g. 21-15, 21-18)", type: "text" },
  ],
  TABLE_TENNIS: [
    { key: "games_a", label: "Games Won (A)" },
    { key: "games_b", label: "Games Won (B)" },
    { key: "game_scores", label: "Game Scores (e.g. 11-7, 11-9)", type: "text" },
  ],
  CHESS: [
    { key: "points_a", label: "Tournament Points (A)", type: "text" },
    { key: "points_b", label: "Tournament Points (B)", type: "text" },
    { key: "result_code", label: "Result (1-0 / 0-1 / 0.5-0.5)", type: "text" },
  ],
  TUG_OF_WAR: [
    { key: "rounds_a", label: "Rounds Won (A)" },
    { key: "rounds_b", label: "Rounds Won (B)" },
  ],
};

export default function EditorPanelPage() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [matches, setMatches] = useState<MatchItem[]>([]);
  const [submissions, setSubmissions] = useState<ResultSubmissionItem[]>([]);
  const [selectedMatch, setSelectedMatch] = useState<MatchItem | null>(null);
  const [scoreData, setScoreData] = useState<Record<string, string | number>>({});
  const [winnerReg, setWinnerReg] = useState<string>("");
  const [isDraw, setIsDraw] = useState(false);
  const [correctionReason, setCorrectionReason] = useState("");
  const [toast, setToast] = useState<string | null>(null);

  const load = useCallback(async () => {
    const me = await apiFetch<{ authenticated: boolean; user: UserProfile | null }>("/auth/me/");
    setUser(me.user);
    if (me.user && (me.user.role === "EDITOR" || me.user.role === "ADMIN")) {
      const [mx, subs] = await Promise.all([
        apiFetch<{ results: MatchItem[] }>("/matches/?page_size=100"),
        apiFetch<{ results: ResultSubmissionItem[] }>("/result-submissions/?page_size=30"),
      ]);
      setMatches(mx.results || []);
      setSubmissions(subs.results || []);
    }
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const selectMatch = (m: MatchItem) => {
    setSelectedMatch(m);
    const existing = (m.live_score_data || m.official_score_data || {}) as Record<string, string | number>;
    setScoreData({ ...existing });
    setWinnerReg("");
    setIsDraw(m.is_draw);
    setCorrectionReason("");
  };

  const pushLiveScore = async () => {
    if (!selectedMatch) return;
    await apiFetch(`/matches/${selectedMatch.id}/live_score/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
      body: JSON.stringify({ score_data: scoreData }),
    });
    setToast(`Live score broadcast for ${selectedMatch.match_code}!`);
    load();
  };

  const saveResult = async (andSubmit: boolean) => {
    if (!selectedMatch) return;
    const isCorrection = selectedMatch.status === "APPROVED";
    if (isCorrection && !correctionReason.trim()) {
      setToast("Correction reason is mandatory when revising an approved result.");
      return;
    }
    try {
      const sub = await apiFetch<{ id: string }>("/result-submissions/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({
          match: selectedMatch.id,
          score_data: scoreData,
          winner: isDraw ? null : winnerReg || null,
          is_draw: isDraw,
          is_correction: isCorrection,
          correction_reason: correctionReason.trim(),
        }),
      });
      if (andSubmit) {
        await apiFetch(`/result-submissions/${sub.id}/submit/`, {
          method: "POST",
          headers: { "X-CSRFToken": getCsrfToken() },
        });
        setToast(
          `Result ${isCorrection ? "correction " : ""}submitted for ${selectedMatch.match_code} — awaiting Admin approval.`
        );
      } else {
        setToast(`Draft saved for ${selectedMatch.match_code}.`);
      }
      setCorrectionReason("");
      load();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Failed to save result.");
    }
  };

  const handleSubmitExisting = async (id: string) => {
    await apiFetch(`/result-submissions/${id}/submit/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
    });
    setToast("Draft submitted for Admin approval.");
    load();
  };

  const handleLogout = async () => {
    await apiFetch("/auth/logout/", { method: "POST", headers: { "X-CSRFToken": getCsrfToken() } });
    setUser(null);
  };

  if (!user || (user.role !== "EDITOR" && user.role !== "ADMIN")) {
    return (
      <div className="min-h-screen">
        <Navbar />
        <main className="mx-auto max-w-lg px-4 py-20 text-center">
          <div className="stadium-card space-y-4 p-8">
            <ClipboardEdit className="mx-auto h-10 w-10 text-sky-400" />
            <h1 className="text-2xl font-bold text-white">Editor Panel</h1>
            <p className="text-sm text-slate-400">
              Sign in with an Editor or Admin account to enter sport-specific scores and submit results for approval.
            </p>
            <Link
              href="/login"
              className="inline-block rounded-lg bg-sky-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400"
            >
              Sign In
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const fields = selectedMatch
    ? SPORT_FIELDS[selectedMatch.scoring_type] || [
        { key: "score_a", label: "Score (A)" },
        { key: "score_b", label: "Score (B)" },
      ]
    : [];

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Editor Scorekeeping Panel</h1>
            <p className="text-sm text-slate-400">
              Signed in as <strong className="text-sky-400">{user.username}</strong> ({user.role}).
              Official standings update only after Admin approval.
            </p>
          </div>
          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-700 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
          >
            <LogOut className="h-4 w-4" /> Sign Out
          </button>
        </div>

        {toast && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-300">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {toast}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-3">
          {/* Match List */}
          <div className="stadium-card p-5">
            <h2 className="mb-3 text-base font-bold text-white">Matches ({matches.length})</h2>
            {matches.length === 0 ? (
              <p className="text-xs text-slate-400">No matches available yet.</p>
            ) : (
              <div className="max-h-[520px] space-y-2 overflow-y-auto pr-1">
                {matches.map((m) => (
                  <button
                    key={m.id}
                    onClick={() => selectMatch(m)}
                    className={`w-full rounded-xl border p-3 text-left transition ${
                      selectedMatch?.id === m.id
                        ? "border-sky-500 bg-sky-500/10"
                        : "border-slate-800 bg-slate-900/60 hover:border-slate-600"
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-bold text-sky-400">{m.match_code}</span>
                      <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {m.status}
                      </span>
                    </div>
                    <div className="mt-1 text-sm font-semibold text-white">{m.sport_name}</div>
                    <div className="text-xs text-slate-400">
                      {m.participants[0]?.display_name || "TBD"} vs{" "}
                      {m.participants[1]?.display_name || "TBD"}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Sport-Specific Score Entry Form */}
          <div className="stadium-card p-6 lg:col-span-2">
            {!selectedMatch ? (
              <div className="py-20 text-center text-sm text-slate-400">
                Select a match from the left to open its sport-specific scoring form.
              </div>
            ) : (
              <div className="space-y-5">
                <div className="border-b border-slate-800 pb-4">
                  <div className="text-xs font-semibold uppercase tracking-wider text-sky-400">
                    {selectedMatch.sport_name} · {selectedMatch.scoring_type} SCORING FORM
                  </div>
                  <h2 className="mt-1 text-xl font-bold text-white">
                    {selectedMatch.participants[0]?.display_name || "TBD"} vs{" "}
                    {selectedMatch.participants[1]?.display_name || "TBD"}
                  </h2>
                  <p className="text-xs text-slate-400">
                    {selectedMatch.match_code} · {selectedMatch.round_label} · {selectedMatch.venue_name}
                  </p>
                </div>

                {selectedMatch.status === "APPROVED" && (
                  <div className="space-y-2 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs">
                    <div className="flex items-center gap-1.5 font-bold text-amber-300">
                      <FileWarning className="h-4 w-4" />
                      Post-Approval Correction Request
                    </div>
                    <input
                      value={correctionReason}
                      onChange={(e) => setCorrectionReason(e.target.value)}
                      placeholder="Mandatory reason for correcting this approved result..."
                      className="w-full rounded-lg border border-amber-500/30 bg-slate-950 px-3 py-2 text-xs text-white"
                    />
                  </div>
                )}

                <div className="grid gap-4 sm:grid-cols-2">
                  {fields.map((f) => (
                    <div key={f.key}>
                      <label className="mb-1 block text-xs font-medium text-slate-300">
                        {f.label}
                      </label>
                      <input
                        type={f.type || "number"}
                        value={scoreData[f.key] ?? ""}
                        onChange={(e) =>
                          setScoreData((prev) => ({
                            ...prev,
                            [f.key]: f.type === "text" ? e.target.value : Number(e.target.value),
                          }))
                        }
                        className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none"
                      />
                    </div>
                  ))}
                </div>

                <div className="grid gap-4 border-t border-slate-800 pt-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-300">
                      Declared Winner
                    </label>
                    <select
                      disabled={isDraw}
                      value={winnerReg}
                      onChange={(e) => setWinnerReg(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-sky-500 focus:outline-none disabled:opacity-40"
                    >
                      <option value="">-- Select Winner --</option>
                      {selectedMatch.participants
                        .filter((p) => p.registration)
                        .map((p) => (
                          <option key={p.id} value={p.registration || ""}>
                            {p.display_name}
                          </option>
                        ))}
                    </select>
                  </div>
                  <label className="mt-6 flex items-center gap-2 text-sm text-slate-300">
                    <input
                      type="checkbox"
                      checked={isDraw}
                      onChange={(e) => setIsDraw(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                    />
                    Match ended in a Draw / Tie
                  </label>
                </div>

                <div className="flex flex-wrap gap-3 pt-2">
                  <button
                    onClick={pushLiveScore}
                    className="inline-flex items-center gap-2 rounded-lg border border-red-500/40 bg-red-500/15 px-4 py-2.5 text-sm font-semibold text-red-300 hover:bg-red-500/25"
                  >
                    <Radio className="h-4 w-4" /> Broadcast Live Score
                  </button>
                  <button
                    onClick={() => saveResult(false)}
                    className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-semibold text-slate-200 hover:bg-slate-800"
                  >
                    <Save className="h-4 w-4" /> Save Draft
                  </button>
                  <button
                    onClick={() => saveResult(true)}
                    className="inline-flex items-center gap-2 rounded-lg bg-sky-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400"
                  >
                    <Send className="h-4 w-4" />
                    {selectedMatch.status === "APPROVED"
                      ? "Submit Correction"
                      : "Submit for Admin Approval"}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Submission History Tracker */}
        <section className="stadium-card p-5">
          <h2 className="mb-3 text-base font-bold text-white">
            Submissions History ({submissions.length})
          </h2>
          {submissions.length === 0 ? (
            <p className="text-xs text-slate-400">No result submissions yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 uppercase text-slate-400">
                    <th className="pb-2 pr-3">Match</th>
                    <th className="pb-2 pr-3">Sport</th>
                    <th className="pb-2 pr-3">Winner</th>
                    <th className="pb-2 pr-3">Status</th>
                    <th className="pb-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {submissions.map((s) => (
                    <tr key={s.id}>
                      <td className="py-2 pr-3 font-mono text-white">{s.match_code}</td>
                      <td className="py-2 pr-3 text-slate-300">{s.sport_name}</td>
                      <td className="py-2 pr-3 text-slate-300">
                        {s.is_draw ? "Draw" : s.winner_name || "TBD"}
                      </td>
                      <td className="py-2 pr-3">
                        <span
                          className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                            s.status === "APPROVED"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : s.status === "REJECTED"
                              ? "bg-red-500/15 text-red-300"
                              : s.status === "PENDING"
                              ? "bg-amber-500/15 text-amber-300"
                              : "bg-slate-800 text-slate-300"
                          }`}
                        >
                          {s.status}
                        </span>
                      </td>
                      <td className="py-2 text-right">
                        {(s.status === "DRAFT" || s.status === "REJECTED") && (
                          <button
                            onClick={() => handleSubmitExisting(s.id)}
                            className="rounded bg-sky-500/20 px-2.5 py-1 text-sky-300 hover:bg-sky-500/30"
                          >
                            Submit
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
