"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Trophy, Radio, ShieldCheck, ClipboardEdit, Menu, X } from "lucide-react";
import { useState } from "react";

export function Navbar({ liveMode }: { liveMode?: "ws" | "polling" | "connecting" }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  const navItems = [
    { href: "/", label: "Public Hub", icon: Trophy },
    { href: "/editor", label: "Editor Panel", icon: ClipboardEdit },
    { href: "/admin", label: "Admin Panel", icon: ShieldCheck },
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#070b14]/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-sky-400 to-indigo-600 shadow-lg shadow-sky-500/20">
            <Trophy className="h-5 w-5 text-white" />
          </div>
          <div className="leading-tight">
            <div className="text-sm font-bold tracking-wide text-white">
              SPORTSWEEK MANAGER
            </div>
            <div className="text-[11px] font-medium text-sky-400">
              Annual College Championship
            </div>
          </div>
        </Link>

        <nav className="hidden items-center gap-2 md:flex">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
          {liveMode && (
            <span
              title={
                liveMode === "ws"
                  ? "Connected via WebSocket"
                  : liveMode === "polling"
                  ? "Fallback polling active"
                  : "Connecting"
              }
              className={`ml-2 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                liveMode === "ws"
                  ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                  : "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30"
              }`}
            >
              <Radio className="h-3 w-3 animate-pulse" />
              {liveMode === "ws" ? "LIVE WS" : liveMode === "polling" ? "AUTO SYNC" : "SYNCING"}
            </span>
          )}
        </nav>

        <button
          aria-label="Toggle menu"
          onClick={() => setOpen(!open)}
          className="rounded-lg p-2 text-slate-300 hover:bg-slate-800 md:hidden"
        >
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <div className="border-t border-slate-800 bg-[#0d1424] px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setOpen(false)}
                  className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
                >
                  <Icon className="h-4 w-4 text-sky-400" />
                  {item.label}
                </Link>
              );
            })}
          </div>
        </div>
      )}
    </header>
  );
}
