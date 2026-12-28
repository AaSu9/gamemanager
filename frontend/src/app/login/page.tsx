"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, LogIn, ShieldCheck, ClipboardEdit, Copy, Check } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";
import type { UserProfile } from "@/lib/types";

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return m ? decodeURIComponent(m[2]) : "";
}

const DEMO_ACCOUNTS = [
  {
    role: "Admin",
    username: "admin",
    password: "AdminChangeMe123!",
    desc: "Full tournament, fixture, approval, import, backup & PDF control",
    target: "/admin",
    accent: "border-sky-500/40 bg-sky-500/10 hover:bg-sky-500/20 text-sky-300",
    icon: ShieldCheck,
  },
  {
    role: "Editor",
    username: "editor",
    password: "EditorChangeMe123!",
    desc: "Live scores, sport-specific score entry, drafts & submissions",
    target: "/editor",
    accent: "border-emerald-500/40 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300",
    icon: ClipboardEdit,
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);

  const performLogin = async (u: string, p: string) => {
    setBusy(true);
    setError(null);
    try {
      const csrf = await apiFetch<{ csrfToken: string }>("/auth/csrf/");
      const token = csrf.csrfToken || getCookie("csrftoken");
      const user = await apiFetch<UserProfile>("/auth/login/", {
        method: "POST",
        headers: { "X-CSRFToken": token },
        body: JSON.stringify({ username: u, password: p }),
      });
      if (user.role === "ADMIN") router.push("/admin");
      else if (user.role === "EDITOR") router.push("/editor");
      else router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(username, password);
  };

  const handleOneClick = async (u: string, p: string) => {
    setUsername(u);
    setPassword(p);
    await performLogin(u, p);
  };

  const copyCred = (text: string, key: string) => {
    navigator.clipboard?.writeText(text);
    setCopied(key);
    setTimeout(() => setCopied(null), 1500);
  };

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto flex max-w-lg flex-col justify-center px-4 py-14">
        <div className="stadium-card space-y-6 p-8">
          <div className="flex flex-col items-center text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-sky-500/15 text-sky-400 ring-1 ring-sky-500/30">
              <Lock className="h-6 w-6" />
            </div>
            <h1 className="text-2xl font-bold text-white">Staff Sign In</h1>
            <p className="mt-1 text-sm text-slate-400">
              Admin & Editor access is verified server-side. Public viewers need no login.
            </p>
          </div>

          {error && (
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
              {error}
            </div>
          )}

          {/* One-Click Demo / Default Access */}
          <div className="space-y-2.5">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              One-Click Sign In (seeded accounts — change passwords before live event)
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {DEMO_ACCOUNTS.map((acc) => {
                const Icon = acc.icon;
                return (
                  <div
                    key={acc.role}
                    className={`flex flex-col justify-between gap-2.5 rounded-xl border p-3.5 transition ${acc.accent}`}
                  >
                    <div>
                      <div className="flex items-center gap-1.5 text-sm font-bold text-white">
                        <Icon className="h-4 w-4" />
                        {acc.role}
                      </div>
                      <p className="mt-1 text-[11px] text-slate-300/90">{acc.desc}</p>
                      <div className="mt-2 space-y-1 rounded-lg bg-slate-950/60 p-2 font-mono text-[10px] text-slate-300">
                        <div className="flex items-center justify-between gap-1">
                          <span>User: {acc.username}</span>
                          <button
                            type="button"
                            onClick={() => copyCred(acc.username, `${acc.role}-u`)}
                            className="text-slate-400 hover:text-white"
                            title="Copy username"
                          >
                            {copied === `${acc.role}-u` ? (
                              <Check className="h-3 w-3 text-emerald-400" />
                            ) : (
                              <Copy className="h-3 w-3" />
                            )}
                          </button>
                        </div>
                        <div className="flex items-center justify-between gap-1">
                          <span className="truncate">Pass: {acc.password}</span>
                          <button
                            type="button"
                            onClick={() => copyCred(acc.password, `${acc.role}-p`)}
                            className="text-slate-400 hover:text-white"
                            title="Copy password"
                          >
                            {copied === `${acc.role}-p` ? (
                              <Check className="h-3 w-3 text-emerald-400" />
                            ) : (
                              <Copy className="h-3 w-3" />
                            )}
                          </button>
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleOneClick(acc.username, acc.password)}
                      className="w-full rounded-lg bg-white/15 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-white/25 disabled:opacity-50"
                    >
                      One-Click {acc.role} Login
                    </button>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-slate-800" />
            <span className="mx-3 flex-shrink text-[11px] uppercase text-slate-500">
              or enter manually
            </span>
            <div className="flex-grow border-t border-slate-800" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Username
              </label>
              <input
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-sky-500 focus:outline-none"
                placeholder="admin or editor"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">
                Password
              </label>
              <input
                required
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-sky-500 focus:outline-none"
                placeholder="••••••••"
              />
            </div>
            <button
              disabled={busy}
              type="submit"
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
            >
              <LogIn className="h-4 w-4" />
              {busy ? "Signing in..." : "Sign In"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
