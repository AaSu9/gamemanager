"""
SportsWeek Manager — ReportLab PDF Generator.
Implements ALL 8 mandatory tournament PDF documents:
  1. Complete tournament schedule
  2. Sport-wise fixtures
  3. Knockout brackets and tie sheets
  4. Round-robin fixtures and standings
  5. Individual match score sheets
  6. Team registration lists
  7. Points tables and department rankings
  8. Winners, champions and award lists

Supports: A4_PORTRAIT, A4_LANDSCAPE, A3_LANDSCAPE.
Pure-Python (ReportLab) — zero native OS/Cairo dependencies, grayscale-print safe.
"""

from __future__ import annotations

import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, A4, landscape, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from apps.matches.models import Match
from apps.rankings.models import Award, DepartmentRanking, Standing
from apps.sports.models import SportCategory
from apps.teams.models import Team
from apps.tournaments.models import Tournament

PAGE_SIZES = {
    "A4_PORTRAIT": portrait(A4),
    "A4_LANDSCAPE": landscape(A4),
    "A3_LANDSCAPE": landscape(A3),
}

HEADER_BG = colors.HexColor("#111827")
ALT_ROW = colors.HexColor("#f3f4f6")
BORDER_COLOR = colors.HexColor("#9ca3af")


def _make_doc(buffer: io.BytesIO, page_format: str, title: str):
    pagesize = PAGE_SIZES.get(page_format, portrait(A4))
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=22 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="SportsWeek Manager",
    )
    return doc


def _header_footer(tournament: Tournament, doc_title: str):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    def draw(canvas, doc):
        canvas.saveState()
        w, h = doc.pagesize
        # Header band
        canvas.setFillColor(HEADER_BG)
        canvas.rect(14 * mm, h - 18 * mm, w - 28 * mm, 12 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(17 * mm, h - 11.5 * mm, f"{tournament.college_name} — {tournament.name}")
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(w - 17 * mm, h - 11.5 * mm, doc_title)

        # Footer
        canvas.setStrokeColor(BORDER_COLOR)
        canvas.setLineWidth(0.5)
        canvas.line(14 * mm, 13 * mm, w - 14 * mm, 13 * mm)
        canvas.setFillColor(colors.HexColor("#374151"))
        canvas.setFont("Helvetica", 8)
        canvas.drawString(14 * mm, 8.5 * mm, f"Generated: {now_str} | SportsWeek Manager")
        canvas.drawRightString(w - 14 * mm, 8.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return draw


def _styles():
    base = getSampleStyleSheet()
    return {
        "h2": ParagraphStyle("SW_H2", parent=base["Heading2"], fontSize=11, spaceBefore=8, spaceAfter=4, textColor=HEADER_BG),
        "body": ParagraphStyle("SW_Body", parent=base["Normal"], fontSize=9, leading=12),
        "small": ParagraphStyle("SW_Small", parent=base["Normal"], fontSize=8, leading=10),
    }


def _styled_table(data, col_widths=None):
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, 0), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def _signature_block(styles):
    sig = Table(
        [
            ["Prepared By: _______________________", "Approved By: _______________________", "Date: _______________"],
            ["Name & Signature", "Tournament Coordinator / Admin", "Official Seal"],
        ],
        colWidths=["36%", "40%", "24%"],
    )
    sig.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#4b5563")),
                ("TOPPADDING", (0, 0), (-1, 0), 18),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 2),
            ]
        )
    )
    return sig


def build_pdf_response(
    *,
    doc_type: str,
    tournament: Tournament,
    sport_category: SportCategory | None = None,
    match: Match | None = None,
    page_format: str | None = None,
) -> tuple[bytes, str]:
    """Generate the requested mandatory PDF document and return (pdf_bytes, filename)."""
    default_formats = {
        "schedule": "A4_LANDSCAPE",
        "sport_fixtures": "A4_LANDSCAPE",
        "bracket": "A3_LANDSCAPE",
        "round_robin": "A4_LANDSCAPE",
        "scoresheet": "A4_PORTRAIT",
        "team_list": "A4_PORTRAIT",
        "rankings": "A4_PORTRAIT",
        "awards": "A4_PORTRAIT",
    }
    fmt = page_format or default_formats.get(doc_type, "A4_PORTRAIT")
    titles = {
        "schedule": "Complete Tournament Schedule",
        "sport_fixtures": f"Fixtures — {sport_category.name if sport_category else 'All Sports'}",
        "bracket": f"Knockout Bracket / Tie Sheet — {sport_category.name if sport_category else ''}",
        "round_robin": f"Round-Robin Fixtures & Standings — {sport_category.name if sport_category else ''}",
        "scoresheet": f"Official Match Score Sheet — {match.match_code if match else ''}",
        "team_list": "Team Registration Lists",
        "rankings": "Points Table & Department Rankings",
        "awards": "Winners, Champions & Award Lists",
    }
    doc_title = titles.get(doc_type, "Tournament Report")
    buf = io.BytesIO()
    doc = _make_doc(buf, fmt, doc_title)
    st = _styles()
    story = [Paragraph(f"<b>{doc_title}</b>", st["h2"]), Spacer(1, 3 * mm)]

    if doc_type in ("schedule", "sport_fixtures"):
        qs = Match.objects.filter(tournament=tournament).select_related("sport_category__sport", "venue").prefetch_related("participants__registration")
        if doc_type == "sport_fixtures" and sport_category:
            qs = qs.filter(sport_category=sport_category)
        rows = [["Code", "Sport / Event", "Round", "Participant A", "Participant B", "Date", "Time", "Venue", "Status"]]
        for m in qs.order_by("scheduled_date", "start_time", "match_code"):
            parts = list(m.participants.order_by("slot"))
            pa = parts[0].display_name if len(parts) > 0 else "TBD"
            pb = parts[1].display_name if len(parts) > 1 else "TBD"
            rows.append([
                m.match_code,
                m.sport_category.name,
                m.round_label,
                pa,
                pb,
                m.scheduled_date.isoformat() if m.scheduled_date else "TBD",
                m.start_time.strftime("%H:%M") if m.start_time else "TBD",
                m.venue.name if m.venue else "TBD",
                m.status,
            ])
        story.append(_styled_table(rows))

    elif doc_type == "bracket":
        qs = Match.objects.filter(tournament=tournament).prefetch_related("participants__registration")
        if sport_category:
            qs = qs.filter(sport_category=sport_category)
        rounds: dict[int, list[Match]] = {}
        for m in qs.order_by("round_number", "match_number"):
            rounds.setdefault(m.round_number, []).append(m)
        if not rounds:
            story.append(Paragraph("No bracket matches generated yet.", st["body"]))
        else:
            sorted_r = sorted(rounds.keys())
            headers = [rounds[r][0].round_label or f"Round {r}" for r in sorted_r]
            max_len = max(len(rounds[r]) for r in sorted_r)
            grid = [headers]
            for i in range(max_len):
                row = []
                for r in sorted_r:
                    if i < len(rounds[r]):
                        m = rounds[r][i]
                        ps = list(m.participants.order_by("slot"))
                        pa = ps[0].display_name if len(ps) > 0 else "TBD"
                        pb = ps[1].display_name if len(ps) > 1 else "TBD"
                        sc_a = ps[0].score_display if len(ps) > 0 and ps[0].score_display else "-"
                        sc_b = ps[1].score_display if len(ps) > 1 and ps[1].score_display else "-"
                        row.append(f"{m.match_code}\n{pa} ({sc_a})\nvs {pb} ({sc_b})")
                    else:
                        row.append("")
                grid.append(row)
            story.append(_styled_table(grid))

    elif doc_type == "round_robin":
        st_qs = Standing.objects.select_related("sport_category", "group", "registration")
        if sport_category:
            st_qs = st_qs.filter(sport_category=sport_category)
        else:
            st_qs = st_qs.filter(sport_category__tournament=tournament)
        rows = [["Rank", "Event", "Group", "Team / Player", "P", "W", "D", "L", "SF", "SA", "Diff", "Pts"]]
        for s in st_qs.order_by("sport_category", "group", "rank"):
            rows.append([s.rank, s.sport_category.name, s.group.name if s.group else "-", s.registration.display_name, s.played, s.won, s.drawn, s.lost, s.scored, s.conceded, s.difference, s.points])
        story.append(Paragraph("<b>Standings Table</b>", st["h2"]))
        story.append(_styled_table(rows))
        story.append(Spacer(1, 5 * mm))
        m_qs = Match.objects.filter(tournament=tournament).prefetch_related("participants__registration")
        if sport_category:
            m_qs = m_qs.filter(sport_category=sport_category)
        frows = [["Code", "Round", "Participant A", "Score", "Participant B", "Date", "Venue", "Status"]]
        for m in m_qs.order_by("round_number", "scheduled_date"):
            ps = list(m.participants.order_by("slot"))
            frows.append([
                m.match_code,
                m.round_label,
                ps[0].display_name if len(ps) > 0 else "TBD",
                f"{ps[0].score_display or '-'} : {ps[1].score_display or '-'}" if len(ps) > 1 else "-",
                ps[1].display_name if len(ps) > 1 else "TBD",
                m.scheduled_date.isoformat() if m.scheduled_date else "TBD",
                m.venue.name if m.venue else "TBD",
                m.status,
            ])
        story.append(Paragraph("<b>Fixtures</b>", st["h2"]))
        story.append(_styled_table(frows))

    elif doc_type == "scoresheet":
        if not match:
            story.append(Paragraph("No match specified.", st["body"]))
        else:
            ps = list(match.participants.order_by("slot"))
            pa = ps[0].display_name if len(ps) > 0 else "TBD"
            pb = ps[1].display_name if len(ps) > 1 else "TBD"
            info = [
                ["Match Code", match.match_code, "Sport", match.sport_category.name],
                ["Round / Stage", match.round_label, "Venue", match.venue.name if match.venue else "TBD"],
                ["Date", match.scheduled_date.isoformat() if match.scheduled_date else "TBD", "Start Time", match.start_time.strftime("%H:%M") if match.start_time else "TBD"],
                ["Team / Player A", pa, "Team / Player B", pb],
                ["Score A", ps[0].score_display if ps else "", "Score B", ps[1].score_display if len(ps) > 1 else ""],
                ["Official Winner", match.official_winner.display_name if match.official_winner else "__________________", "Status", match.status],
            ]
            story.append(_styled_table(info))
            story.append(Spacer(1, 6 * mm))
            story.append(Paragraph("<b>Official Remarks / Scorer Notes</b>", st["h2"]))
            notes_box = Table([[match.notes or "\n\n\n"]], colWidths=["100%"], rowHeights=[28 * mm])
            notes_box.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 6)]))
            story.append(notes_box)

    elif doc_type == "team_list":
        teams = Team.objects.filter(tournament=tournament).select_related("department", "sport_category", "captain").prefetch_related("members__participant")
        if sport_category:
            teams = teams.filter(sport_category=sport_category)
        rows = [["Code", "Team Name", "Department", "Sport Event", "Captain", "Players", "Status"]]
        for t in teams.order_by("sport_category", "name"):
            rows.append([
                t.code,
                t.name,
                t.department.code,
                t.sport_category.name,
                t.captain.full_name if t.captain else "-",
                t.members.count(),
                t.registration_status,
            ])
        story.append(_styled_table(rows))

    elif doc_type == "rankings":
        ranks = DepartmentRanking.objects.filter(tournament=tournament).select_related("department").order_by("rank")
        rows = [["Rank", "Department", "Code", "Gold", "Silver", "Bronze", "4th", "Total Medals", "Total Points"]]
        for r in ranks:
            rows.append([r.rank, r.department.name, r.department.code, r.gold, r.silver, r.bronze, r.fourth, r.total_medals, r.total_points])
        story.append(_styled_table(rows))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(f"<b>Methodology:</b> {tournament.ranking_methodology}", st["small"]))

    elif doc_type == "awards":
        awards = Award.objects.filter(tournament=tournament).select_related("sport_category", "department", "team", "participant")
        rows = [["Award", "Type", "Sport / Event", "Recipient", "Department"]]
        for a in awards:
            recipient = a.participant.full_name if a.participant else (a.team.name if a.team else (a.department.name if a.department else "-"))
            rows.append([a.title, a.get_award_type_display(), a.sport_category.name if a.sport_category else "Overall", recipient, a.department.code if a.department else "-"])
        story.append(_styled_table(rows))

    story.append(Spacer(1, 8 * mm))
    story.append(_signature_block(st))

    cb = _header_footer(tournament, doc_title)
    doc.build(story, onFirstPage=cb, onLaterPages=cb)
    filename = f"sportsweek_{tournament.year}_{doc_type}.pdf"
    return buf.getvalue(), filename
