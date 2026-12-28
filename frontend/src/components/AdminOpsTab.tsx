"use client";

import { useState } from "react";
import { Archive, Building2, Calendar, MapPin, Plus, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { getCsrfToken } from "@/lib/csrf";
import type {
  DepartmentItem,
  ParticipantItem,
  SportCategoryItem,
  TournamentItem,
  VenueItem,
} from "@/lib/types";

interface Props {
  tournaments: TournamentItem[];
  departments: DepartmentItem[];
  venues: VenueItem[];
  participants: ParticipantItem[];
  categories: SportCategoryItem[];
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

export function AdminOpsTab({
  tournaments,
  departments,
  venues,
  participants,
  categories,
  onRefresh,
  onNotify,
}: Props) {
  const [tForm, setTForm] = useState({ name: "", year: 2027, start_date: "", end_date: "", college_name: "" });
  const [dForm, setDForm] = useState({ name: "", code: "", color: "#38bdf8" });
  const [vForm, setVForm] = useState({ name: "", code: "", venue_type: "Court", location: "" });
  const [pForm, setPForm] = useState({ student_id: "", full_name: "", department: "", gender: "MALE" });
  const [teamForm, setTeamForm] = useState({ code: "", name: "", department: "", sport_category: "" });

  const createTournament = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const slug = `${tForm.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-${tForm.year}`;
      await apiFetch("/tournaments/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ ...tForm, slug }),
      });
      setTForm({ name: "", year: 2027, start_date: "", end_date: "", college_name: "" });
      onNotify("Annual tournament created!");
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to create tournament.");
    }
  };

  const archiveTournament = async (id: string) => {
    await apiFetch(`/tournaments/${id}/archive/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
    });
    onNotify("Tournament archived safely (historical records preserved).");
    onRefresh();
  };

  const setCurrentTournament = async (id: string) => {
    await apiFetch(`/tournaments/${id}/set_current/`, {
      method: "POST",
      headers: { "X-CSRFToken": getCsrfToken() },
    });
    onNotify("Updated current active tournament.");
    onRefresh();
  };

  const createDepartment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/departments/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ ...dForm, code: dForm.code.toUpperCase() }),
      });
      setDForm({ name: "", code: "", color: "#38bdf8" });
      onNotify("Department created.");
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to create department.");
    }
  };

  const createVenue = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/venues/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ ...vForm, code: vForm.code.toUpperCase() }),
      });
      setVForm({ name: "", code: "", venue_type: "Court", location: "" });
      onNotify("Venue created.");
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to create venue.");
    }
  };

  const createParticipant = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/participants/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify(pForm),
      });
      setPForm({ student_id: "", full_name: "", department: "", gender: "MALE" });
      onNotify("Central participant identity created.");
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to create participant.");
    }
  };

  const createAndRegisterTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    const currentT = tournaments.find((t) => t.is_current) || tournaments[0];
    if (!currentT) return onNotify("No active tournament found.");
    try {
      const team = await apiFetch<{ id: string }>("/teams/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({
          ...teamForm,
          code: teamForm.code.toUpperCase(),
          tournament: currentT.id,
        }),
      });
      await apiFetch("/registrations/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({
          tournament: currentT.id,
          sport_category: teamForm.sport_category,
          team: team.id,
          status: "APPROVED",
          is_eligible: true,
        }),
      });
      setTeamForm({ code: "", name: "", department: "", sport_category: "" });
      onNotify("Team created & automatically registered in the selected sport category!");
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to create team.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Tournaments & Historical Archives */}
      <section className="stadium-card space-y-4 p-5">
        <div className="flex items-center gap-2">
          <Calendar className="h-5 w-5 text-sky-400" />
          <h2 className="text-lg font-bold text-white">Tournaments & Historical Archives</h2>
        </div>
        <form onSubmit={createTournament} className="grid gap-2 sm:grid-cols-5">
          <input
            required
            value={tForm.name}
            onChange={(e) => setTForm({ ...tForm, name: e.target.value })}
            placeholder="Tournament name"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            required
            type="number"
            value={tForm.year}
            onChange={(e) => setTForm({ ...tForm, year: Number(e.target.value) })}
            placeholder="Year"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            required
            type="date"
            value={tForm.start_date}
            onChange={(e) => setTForm({ ...tForm, start_date: e.target.value })}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            required
            type="date"
            value={tForm.end_date}
            onChange={(e) => setTForm({ ...tForm, end_date: e.target.value })}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            <Plus className="h-3.5 w-3.5" /> Create Edition
          </button>
        </form>
        <div className="space-y-2">
          {tournaments.map((t) => (
            <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-3.5 py-2.5 text-xs">
              <div>
                <span className="font-bold text-white">{t.name}</span>{" "}
                <span className="text-slate-400">({t.year}) · {t.start_date} → {t.end_date}</span>
                {t.is_current && (
                  <span className="ml-2 rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold text-emerald-300">
                    CURRENT
                  </span>
                )}
                {t.is_archived && (
                  <span className="ml-2 rounded bg-slate-700 px-1.5 py-0.5 text-[10px] font-bold text-slate-300">
                    ARCHIVED
                  </span>
                )}
              </div>
              <div className="flex gap-2">
                {!t.is_current && !t.is_archived && (
                  <button
                    onClick={() => setCurrentTournament(t.id)}
                    className="rounded bg-sky-500/20 px-2.5 py-1 text-sky-300 hover:bg-sky-500/30"
                  >
                    Set Current
                  </button>
                )}
                {!t.is_archived && (
                  <button
                    onClick={() => archiveTournament(t.id)}
                    className="inline-flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-slate-300 hover:bg-slate-700"
                  >
                    <Archive className="h-3 w-3" /> Archive
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Departments & Venues */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="stadium-card space-y-3 p-5">
          <div className="flex items-center gap-2">
            <Building2 className="h-5 w-5 text-indigo-400" />
            <h2 className="text-base font-bold text-white">Departments ({departments.length})</h2>
          </div>
          <form onSubmit={createDepartment} className="flex gap-2">
            <input
              required
              value={dForm.name}
              onChange={(e) => setDForm({ ...dForm, name: e.target.value })}
              placeholder="Department name"
              className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <input
              required
              value={dForm.code}
              onChange={(e) => setDForm({ ...dForm, code: e.target.value })}
              placeholder="CODE"
              className="w-20 rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-white uppercase"
            />
            <button type="submit" className="rounded-lg bg-indigo-500 px-3 py-1.5 text-xs font-semibold text-white">
              Add
            </button>
          </form>
          <div className="flex flex-wrap gap-2">
            {departments.map((d) => (
              <span key={d.id} className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-200">
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: d.color }} />
                {d.name} ({d.code})
              </span>
            ))}
          </div>
        </section>

        <section className="stadium-card space-y-3 p-5">
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 text-amber-400" />
            <h2 className="text-base font-bold text-white">Venues ({venues.length})</h2>
          </div>
          <form onSubmit={createVenue} className="grid grid-cols-3 gap-2">
            <input
              required
              value={vForm.name}
              onChange={(e) => setVForm({ ...vForm, name: e.target.value })}
              placeholder="Venue name"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <input
              required
              value={vForm.code}
              onChange={(e) => setVForm({ ...vForm, code: e.target.value })}
              placeholder="Code (FUT-B)"
              className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-white uppercase"
            />
            <button type="submit" className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950">
              Add Venue
            </button>
          </form>
          <div className="flex flex-wrap gap-2">
            {venues.map((v) => (
              <span key={v.id} className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-200">
                {v.name} ({v.code})
              </span>
            ))}
          </div>
        </section>
      </div>

      {/* Central Participants & Team Quick-Register */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="stadium-card space-y-3 p-5">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-emerald-400" />
            <h2 className="text-base font-bold text-white">
              Central Participants ({participants.length})
            </h2>
          </div>
          <form onSubmit={createParticipant} className="grid grid-cols-2 gap-2">
            <input
              required
              value={pForm.student_id}
              onChange={(e) => setPForm({ ...pForm, student_id: e.target.value })}
              placeholder="Student ID (unique)"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <input
              required
              value={pForm.full_name}
              onChange={(e) => setPForm({ ...pForm, full_name: e.target.value })}
              placeholder="Full name"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <select
              required
              value={pForm.department}
              onChange={(e) => setPForm({ ...pForm, department: e.target.value })}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            >
              <option value="">Department...</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
            <button type="submit" className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950">
              Add Participant
            </button>
          </form>
          <p className="text-[11px] text-slate-400">
            One student identity is shared across all sports to prevent cross-sport schedule clashes.
          </p>
        </section>

        <section className="stadium-card space-y-3 p-5">
          <h2 className="text-base font-bold text-white">Create & Register Team</h2>
          <form onSubmit={createAndRegisterTeam} className="grid grid-cols-2 gap-2">
            <input
              required
              value={teamForm.code}
              onChange={(e) => setTeamForm({ ...teamForm, code: e.target.value })}
              placeholder="Team code (e.g. CE-FUT-1)"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white uppercase"
            />
            <input
              required
              value={teamForm.name}
              onChange={(e) => setTeamForm({ ...teamForm, name: e.target.value })}
              placeholder="Team name"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            />
            <select
              required
              value={teamForm.department}
              onChange={(e) => setTeamForm({ ...teamForm, department: e.target.value })}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            >
              <option value="">Department...</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
            <select
              required
              value={teamForm.sport_category}
              onChange={(e) => setTeamForm({ ...teamForm, sport_category: e.target.value })}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-white"
            >
              <option value="">Sport Category...</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            <button type="submit" className="col-span-2 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950">
              Create Team & Register
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
