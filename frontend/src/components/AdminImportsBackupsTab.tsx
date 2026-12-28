"use client";

import { useState } from "react";
import { DatabaseBackup, FileSpreadsheet, RotateCcw, Upload } from "lucide-react";
import { API_BASE, apiFetch } from "@/lib/api";
import { getCsrfToken } from "@/lib/csrf";
import type { BackupRecordItem, ImportJobItem } from "@/lib/types";

interface Props {
  backups: BackupRecordItem[];
  imports: ImportJobItem[];
  onRefresh: () => void;
  onNotify: (msg: string) => void;
}

export function AdminImportsBackupsTab({ backups, imports, onRefresh, onNotify }: Props) {
  const [importType, setImportType] = useState("PARTICIPANTS");
  const [file, setFile] = useState<File | null>(null);
  const [previewJob, setPreviewJob] = useState<ImportJobItem | null>(null);
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null);
  const [confirmPhrase, setConfirmPhrase] = useState("");

  const handlePreview = async () => {
    if (!file) return onNotify("Please select an .xlsx file first.");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("import_type", importType);
    try {
      const job = await apiFetch<ImportJobItem>("/imports/preview/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: fd,
      });
      setPreviewJob(job);
      onNotify(`Preview ready: ${job.valid_rows} valid, ${job.error_rows} error(s).`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Excel preview failed.");
    }
  };

  const handleCommit = async (jobId: string) => {
    try {
      const res = await apiFetch<ImportJobItem>(`/imports/${jobId}/commit/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
      });
      setPreviewJob(null);
      setFile(null);
      onNotify(`Committed ${res.imported_rows} valid rows into database.`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Commit failed.");
    }
  };

  const createBackup = async () => {
    try {
      const rec = await apiFetch<BackupRecordItem>("/backups/create_backup/", {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ notes: "Manual backup from Admin Panel" }),
      });
      onNotify(`Backup created: ${rec.filename} (SHA-256 verified).`);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Backup failed.");
    }
  };

  const executeRestore = async (id: string) => {
    try {
      const res = await apiFetch<{ detail: string }>(`/backups/${id}/restore/`, {
        method: "POST",
        headers: { "X-CSRFToken": getCsrfToken() },
        body: JSON.stringify({ confirmation_phrase: confirmPhrase }),
      });
      setRestoreTarget(null);
      setConfirmPhrase("");
      onNotify(res.detail);
      onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Restore rejected.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Excel Import Engine */}
      <section className="stadium-card space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-emerald-400" />
            <h2 className="text-lg font-bold text-white">Excel Bulk Import (Preview & Validate)</h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {["DEPARTMENTS", "PARTICIPANTS", "TEAMS", "REGISTRATIONS"].map((t) => (
              <a
                key={t}
                href={`${API_BASE}/imports/template/?type=${t}`}
                className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-sky-500/50"
              >
                {t} Template
              </a>
            ))}
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <select
            value={importType}
            onChange={(e) => setImportType(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          >
            <option value="PARTICIPANTS">Participants</option>
            <option value="DEPARTMENTS">Departments</option>
            <option value="TEAMS">Teams</option>
            <option value="REGISTRATIONS">Registrations</option>
          </select>
          <input
            type="file"
            accept=".xlsx"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-300"
          />
          <button
            onClick={handlePreview}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            <Upload className="h-3.5 w-3.5" /> Validate & Preview
          </button>
        </div>

        {previewJob && (
          <div className="space-y-3 rounded-xl border border-sky-500/30 bg-slate-900/80 p-4 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <strong className="text-white">{previewJob.filename}</strong> · Total:{" "}
                {previewJob.total_rows} ·{" "}
                <span className="text-emerald-400">Valid: {previewJob.valid_rows}</span> ·{" "}
                <span className="text-red-400">Errors: {previewJob.error_rows}</span>
              </div>
              {previewJob.valid_rows > 0 && (
                <button
                  onClick={() => handleCommit(previewJob.id)}
                  className="rounded-lg bg-emerald-500 px-3.5 py-1.5 font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  Confirm & Import {previewJob.valid_rows} Valid Rows
                </button>
              )}
            </div>
            {previewJob.errors.length > 0 && (
              <ul className="max-h-36 space-y-1 overflow-y-auto rounded-lg bg-red-500/10 p-2.5 text-red-300">
                {previewJob.errors.map((err, i) => (
                  <li key={i}>
                    Row {err.row}: {err.errors.join("; ")}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {imports.length > 0 && (
          <div className="text-xs text-slate-400">
            Recent imports:{" "}
            {imports.slice(0, 4).map((j) => `${j.import_type} (${j.imported_rows}/${j.total_rows} ${j.status})`).join(" · ")}
          </div>
        )}
      </section>

      {/* Database Backup & Restore */}
      <section className="stadium-card space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <DatabaseBackup className="h-5 w-5 text-sky-400" />
            <h2 className="text-lg font-bold text-white">Database Backup & Safe Restore</h2>
          </div>
          <button
            onClick={createBackup}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
          >
            <DatabaseBackup className="h-4 w-4" /> Create Manual Backup
          </button>
        </div>

        {backups.length === 0 ? (
          <p className="text-xs text-slate-400">No backups recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 uppercase text-slate-400">
                  <th className="pb-2 pr-3">Filename</th>
                  <th className="pb-2 pr-3">Type</th>
                  <th className="pb-2 pr-3">Size</th>
                  <th className="pb-2 pr-3">SHA-256</th>
                  <th className="pb-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {backups.map((b) => (
                  <tr key={b.id}>
                    <td className="py-2.5 pr-3 font-mono text-white">{b.filename}</td>
                    <td className="py-2.5 pr-3 text-slate-300">{b.backup_type}</td>
                    <td className="py-2.5 pr-3 text-slate-400">
                      {(b.size_bytes / 1024).toFixed(1)} KB
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[10px] text-slate-500">
                      {b.checksum_sha256.slice(0, 14)}…
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => setRestoreTarget(b.id)}
                        className="inline-flex items-center gap-1 rounded bg-amber-500/15 px-2.5 py-1 text-amber-300 ring-1 ring-amber-500/30 hover:bg-amber-500/25"
                      >
                        <RotateCcw className="h-3 w-3" /> Restore
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {restoreTarget && (
          <div className="space-y-3 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs">
            <p className="font-semibold text-amber-200">
              A pre-restore safety snapshot will be created automatically. Type{" "}
              <code className="rounded bg-black/40 px-1.5 py-0.5 text-white">CONFIRM RESTORE</code>{" "}
              to proceed.
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                value={confirmPhrase}
                onChange={(e) => setConfirmPhrase(e.target.value)}
                placeholder="CONFIRM RESTORE"
                className="rounded-lg border border-amber-500/40 bg-slate-950 px-3 py-1.5 text-xs text-white"
              />
              <button
                onClick={() => executeRestore(restoreTarget)}
                className="rounded-lg bg-amber-500 px-3.5 py-1.5 font-semibold text-slate-950 hover:bg-amber-400"
              >
                Execute Safe Restore
              </button>
              <button
                onClick={() => {
                  setRestoreTarget(null);
                  setConfirmPhrase("");
                }}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-300"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
