"""
Excel Import Service (OpenPyXL) & Safe Logical JSON Backup/Restore Service.
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core import serializers
from django.db import transaction
from openpyxl import Workbook, load_workbook

from apps.departments.models import Department
from apps.notifications.models import BackupRecord, ImportJob
from apps.participants.models import Gender, Participant
from apps.sports.models import SportCategory
from apps.teams.models import Registration, Team
from apps.tournaments.models import Tournament

TEMPLATE_COLUMNS = {
    "DEPARTMENTS": ["name", "code", "color", "description"],
    "PARTICIPANTS": ["student_id", "full_name", "department_code", "gender", "semester", "email", "phone"],
    "TEAMS": ["code", "name", "department_code", "sport_category_name", "seed"],
    "REGISTRATIONS": ["sport_category_name", "team_code", "student_id", "seed"],
}


def build_excel_template(import_type: str) -> bytes:
    cols = TEMPLATE_COLUMNS.get(import_type.upper(), [])
    wb = Workbook()
    ws = wb.active
    ws.title = import_type.upper()
    ws.append(cols)
    # Add one sample row for clarity
    samples = {
        "DEPARTMENTS": ["Information Technology", "IT", "#06b6d4", "IT Department"],
        "PARTICIPANTS": ["STU-2026-001", "Aarav Sharma", "CE", "MALE", "6th", "aarav@example.edu", "9800000000"],
        "TEAMS": ["CE-FUT-01", "CE Strikers", "CE", "Futsal (Open)", "1"],
        "REGISTRATIONS": ["Futsal (Open)", "CE-FUT-01", "", "1"],
    }
    if import_type.upper() in samples:
        ws.append(samples[import_type.upper()])
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def preview_excel_import(*, file_obj, import_type: str, tournament: Tournament | None, user) -> ImportJob:
    itype = import_type.upper()
    expected = TEMPLATE_COLUMNS.get(itype)
    if not expected:
        raise ValueError(f"Unsupported import_type: {import_type}")

    wb = load_workbook(file_obj, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    header_row = next(rows_iter, None)
    if not header_row:
        raise ValueError("Uploaded workbook is empty.")
    headers = [str(h or "").strip().lower() for h in header_row]
    missing_cols = [c for c in expected[:2] if c not in headers]
    if missing_cols:
        raise ValueError(f"Missing required column(s): {', '.join(missing_cols)}")

    preview = []
    errors = []
    seen_keys = set()
    total = 0

    for idx, raw in enumerate(rows_iter, start=2):
        if not any(raw):
            continue
        total += 1
        row_dict = {headers[i]: (str(raw[i]).strip() if i < len(raw) and raw[i] is not None else "") for i in range(len(headers))}
        row_errs = []

        if itype == "DEPARTMENTS":
            if not row_dict.get("name") or not row_dict.get("code"):
                row_errs.append("name and code are required.")
            dup_key = row_dict.get("code", "").upper()
            if dup_key in seen_keys:
                row_errs.append(f"Duplicate code in file: {dup_key}")
            seen_keys.add(dup_key)

        elif itype == "PARTICIPANTS":
            if not row_dict.get("student_id") or not row_dict.get("full_name"):
                row_errs.append("student_id and full_name are required.")
            dept_code = row_dict.get("department_code", "").upper()
            if dept_code and not Department.objects.filter(code__iexact=dept_code).exists():
                row_errs.append(f"Unknown department_code: {dept_code}")
            sid = row_dict.get("student_id", "").upper()
            if sid in seen_keys:
                row_errs.append(f"Duplicate student_id in file: {sid}")
            seen_keys.add(sid)

        elif itype == "TEAMS":
            if not row_dict.get("code") or not row_dict.get("name"):
                row_errs.append("code and name are required.")
            if row_dict.get("department_code") and not Department.objects.filter(code__iexact=row_dict["department_code"]).exists():
                row_errs.append(f"Unknown department_code: {row_dict['department_code']}")

        elif itype == "REGISTRATIONS":
            if not row_dict.get("sport_category_name"):
                row_errs.append("sport_category_name is required.")
            if not row_dict.get("team_code") and not row_dict.get("student_id"):
                row_errs.append("Either team_code or student_id is required.")

        if row_errs:
            errors.append({"row": idx, "errors": row_errs, "data": row_dict})
        else:
            preview.append(row_dict)

    return ImportJob.objects.create(
        import_type=itype,
        tournament=tournament,
        filename=getattr(file_obj, "name", f"{itype.lower()}.xlsx"),
        total_rows=total,
        valid_rows=len(preview),
        error_rows=len(errors),
        status="PREVIEW",
        errors=errors,
        preview_data=preview,
        uploaded_by=user,
    )


def commit_excel_import(job: ImportJob) -> ImportJob:
    imported = 0
    with transaction.atomic():
        for row in job.preview_data:
            if job.import_type == "DEPARTMENTS":
                Department.objects.update_or_create(
                    code=row["code"].upper(),
                    defaults={"name": row["name"], "color": row.get("color") or "#6366f1", "description": row.get("description", "")},
                )
                imported += 1
            elif job.import_type == "PARTICIPANTS":
                dept = Department.objects.filter(code__iexact=row.get("department_code", "")).first()
                if not dept:
                    continue
                g = row.get("gender", "MALE").upper()
                if g not in Gender.values:
                    g = Gender.MALE
                Participant.objects.update_or_create(
                    student_id=row["student_id"],
                    defaults={
                        "full_name": row["full_name"],
                        "department": dept,
                        "gender": g,
                        "semester": row.get("semester", ""),
                        "email": row.get("email", ""),
                        "phone": row.get("phone", ""),
                    },
                )
                imported += 1
            elif job.import_type == "TEAMS" and job.tournament:
                dept = Department.objects.filter(code__iexact=row.get("department_code", "")).first()
                cat = SportCategory.objects.filter(tournament=job.tournament, name__iexact=row.get("sport_category_name", "")).first()
                if not dept or not cat:
                    continue
                Team.objects.update_or_create(
                    code=row["code"],
                    defaults={
                        "name": row["name"],
                        "tournament": job.tournament,
                        "department": dept,
                        "sport_category": cat,
                        "seed": int(row["seed"]) if row.get("seed") else None,
                    },
                )
                imported += 1
            elif job.import_type == "REGISTRATIONS" and job.tournament:
                cat = SportCategory.objects.filter(tournament=job.tournament, name__iexact=row.get("sport_category_name", "")).first()
                if not cat:
                    continue
                team = Team.objects.filter(code__iexact=row.get("team_code", "")).first() if row.get("team_code") else None
                part = Participant.objects.filter(student_id__iexact=row.get("student_id", "")).first() if row.get("student_id") else None
                if bool(team) == bool(part):
                    continue
                Registration.objects.get_or_create(
                    tournament=job.tournament,
                    sport_category=cat,
                    team=team,
                    participant=part,
                    defaults={"seed": int(row["seed"]) if row.get("seed") else None},
                )
                imported += 1

        job.imported_rows = imported
        job.status = "COMPLETED"
        job.save(update_fields=["imported_rows", "status", "updated_at"])
    return job


BACKUP_MODELS = [
    "tournaments.Tournament",
    "sports.Sport",
    "sports.StatDefinition",
    "sports.SportCategory",
    "departments.Department",
    "participants.Participant",
    "teams.Team",
    "teams.TeamMember",
    "teams.Registration",
    "venues.Venue",
    "fixtures.Group",
    "fixtures.DrawHistory",
    "fixtures.FixtureBatch",
    "matches.Match",
    "matches.MatchParticipant",
    "matches.ResultSubmission",
    "matches.ResultApproval",
    "matches.PlayerStat",
    "rankings.RankingRule",
    "rankings.Standing",
    "rankings.DepartmentRanking",
    "rankings.Award",
    "notifications.Announcement",
]


def create_logical_backup(*, user, backup_type: str = "MANUAL", notes: str = "") -> BackupRecord:
    from django.apps import apps

    backup_dir = Path(settings.BASE_DIR).parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"sportsweek_backup_{ts}.json"
    fpath = backup_dir / filename

    payload_objects = []
    counts = {}
    for label in BACKUP_MODELS:
        model = apps.get_model(label)
        qs = model.objects.all()
        counts[label] = qs.count()
        payload_objects.extend(json.loads(serializers.serialize("json", qs)))

    raw = json.dumps({"created_at": ts, "counts": counts, "objects": payload_objects}, indent=2).encode("utf-8")
    fpath.write_bytes(raw)
    checksum = hashlib.sha256(raw).hexdigest()

    return BackupRecord.objects.create(
        backup_type=backup_type,
        engine="DJANGO_JSON",
        filename=filename,
        file_path=str(fpath),
        size_bytes=len(raw),
        checksum_sha256=checksum,
        record_counts=counts,
        is_validated=True,
        status="COMPLETED",
        created_by=user,
        notes=notes,
    )
