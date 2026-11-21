"""Export endpoints — CSV and ReportLab PDF for screened candidates."""

import csv
from datetime import datetime, timezone
import io
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Candidate, Job, User
from app.security import get_current_user

router = APIRouter()


def sanitize_csv_cell(value: Optional[str]) -> str:
    """Sanitize against CSV formula injection (CWE-1236).

    Prefix cells starting with =, +, -, @, \\t, \\r with a single quote.
    """
    if value is None:
        return ""
    val_str = str(value).strip()
    if val_str and val_str[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val_str}"
    return val_str


def _slugify(text: str) -> str:
    """Convert job title into safe slug."""
    clean = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "_", clean) or "job"


def _get_job_and_filtered_candidates(
    job_id: int,
    current_user: User,
    db: Session,
    q: Optional[str] = None,
    recommendation: Optional[str] = None,
    min_score: Optional[float] = None,
    has_ml_work: Optional[bool] = None,
    sort_by: str = "score",
    order: str = "desc",
) -> tuple[Job, list[dict]]:
    """Helper to verify ownership, apply filters, and prepare structured candidate dicts."""
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.user_id == current_user.id)
    )
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job opening not found or access denied",
        )

    query = select(Candidate).where(Candidate.job_id == job_id)

    if recommendation:
        query = query.where(
            (Candidate.hr_override_status == recommendation)
            | ((Candidate.hr_override_status.is_(None)) & (Candidate.recommendation == recommendation))
        )

    if min_score is not None:
        query = query.where(Candidate.score >= min_score)

    if sort_by == "created_at":
        query = query.order_by(Candidate.created_at.desc() if order == "desc" else Candidate.created_at.asc())
    elif sort_by == "score":
        if order == "desc":
            query = query.order_by(desc(Candidate.score).nulls_last())
        else:
            query = query.order_by(Candidate.score.asc().nulls_last())

    candidates = db.scalars(query).all()

    items: list[dict] = []
    q_lower = q.lower().strip() if q else None

    for c in candidates:
        r_json = c.result_json or {}
        cand_name = r_json.get("candidate_name") or c.filename
        cand_email = r_json.get("candidate_email") or ""
        cand_phone = r_json.get("candidate_phone") or ""
        years_exp = r_json.get("years_of_experience")
        breakdown = r_json.get("score_breakdown", {})
        matched_skills = breakdown.get("matched_skills", r_json.get("skills_found", []))
        missing_skills = breakdown.get("missing_skills", r_json.get("missing_skills", []))
        has_ml = bool(r_json.get("has_ml_work")) or bool(r_json.get("ml_projects"))

        # Education string
        edu_list = r_json.get("education", [])
        if edu_list and isinstance(edu_list, list) and isinstance(edu_list[0], dict):
            edu_summary = f"{edu_list[0].get('degree', '')} at {edu_list[0].get('institution', '')}".strip()
        else:
            edu_summary = r_json.get("education_summary", "")

        if has_ml_work is not None and has_ml != has_ml_work:
            continue

        if q_lower:
            text_to_match = f"{c.filename} {cand_name} {cand_email} {' '.join(matched_skills)}".lower()
            if q_lower not in text_to_match:
                continue

        items.append({
            "id": c.id,
            "filename": c.filename,
            "name": cand_name,
            "email": cand_email,
            "phone": cand_phone,
            "score": c.score,
            "ai_verdict": c.recommendation or "Pending",
            "hr_verdict": c.hr_override_status or "",
            "hr_notes": c.hr_notes or "",
            "years_of_experience": f"{years_exp:.1f}" if isinstance(years_exp, (int, float)) else "N/A",
            "years_exp_num": float(years_exp) if isinstance(years_exp, (int, float)) else 0.0,
            "matched_skills_count": len(matched_skills),
            "education": edu_summary,
            "top_skills": ", ".join(matched_skills[:5]),
            "has_ml_work": "Yes" if has_ml else "No",
            "summary": r_json.get("summary") or "",
            "key_strengths": r_json.get("key_strengths", []),
            "created_at": c.created_at,
        })

    if sort_by == "score":
        if order == "desc":
            items.sort(
                key=lambda x: (
                    -float(x["score"]) if x["score"] is not None else float("inf"),
                    -float(x["matched_skills_count"]),
                    -float(x["years_exp_num"]),
                    x["name"].lower(),
                )
            )
        else:
            items.sort(
                key=lambda x: (
                    float(x["score"]) if x["score"] is not None else float("inf"),
                    float(x["matched_skills_count"]),
                    float(x["years_exp_num"]),
                    x["name"].lower(),
                )
            )
    elif sort_by == "name":
        items.sort(
            key=lambda x: x["name"].lower(),
            reverse=(order == "desc"),
        )

    return job, items


# ── CSV Export ──────────────────────────────────────────────────────────────

@router.get(
    "/jobs/{job_id}/export.csv",
    summary="Export candidate screening results as CSV",
)
@router.get(
    "/jobs/{job_id}/export/csv",
    include_in_schema=False,
)
def export_candidates_csv(
    job_id: int,
    q: Optional[str] = Query(None, description="Search candidate name, email, or skill"),
    recommendation: Optional[str] = Query(None, description="Filter by recommendation status"),
    min_score: Optional[float] = Query(None, ge=0, le=100, description="Minimum overall score"),
    has_ml_work: Optional[bool] = Query(None, description="Filter candidates with ML experience"),
    sort_by: str = Query("score", pattern="^(score|created_at|name)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Stream or generate UTF-8 with BOM CSV of candidates for a job opening."""
    job, candidates = _get_job_and_filtered_candidates(
        job_id=job_id,
        current_user=current_user,
        db=db,
        q=q,
        recommendation=recommendation,
        min_score=min_score,
        has_ml_work=has_ml_work,
        sort_by=sort_by,
        order=order,
    )

    output = io.StringIO()
    # Write UTF-8 BOM so Excel opens with proper encoding
    output.write("\ufeff")

    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

    # Headers exactly matching requirements
    headers = [
        "Rank",
        "Name",
        "Email",
        "Phone",
        "Score",
        "AI Verdict",
        "HR Verdict",
        "Experience (yrs)",
        "Education",
        "Top Skills",
        "ML Work",
        "Reviewer Notes",
    ]
    writer.writerow(headers)

    for idx, c in enumerate(candidates, start=1):
        score_val = f"{c['score']:.0f}" if c["score"] is not None else "N/A"
        writer.writerow([
            idx,
            sanitize_csv_cell(c["name"]),
            sanitize_csv_cell(c["email"]),
            sanitize_csv_cell(c["phone"]),
            score_val,
            sanitize_csv_cell(c["ai_verdict"]),
            sanitize_csv_cell(c["hr_verdict"]),
            sanitize_csv_cell(c["years_of_experience"]),
            sanitize_csv_cell(c["education"]),
            sanitize_csv_cell(c["top_skills"]),
            c["has_ml_work"],
            sanitize_csv_cell(c["hr_notes"]),
        ])

    csv_data = output.getvalue()
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slug = _slugify(job.title)
    filename = f"cv-screening_{slug}_{date_str}.csv"

    return Response(
        content=csv_data.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )


# ── PDF Export ──────────────────────────────────────────────────────────────

@router.get(
    "/jobs/{job_id}/export.pdf",
    summary="Export candidate screening executive summary as PDF",
)
@router.get(
    "/jobs/{job_id}/export/pdf",
    include_in_schema=False,
)
def export_candidates_pdf(
    job_id: int,
    q: Optional[str] = Query(None, description="Search candidate name, email, or skill"),
    recommendation: Optional[str] = Query(None, description="Filter by recommendation status"),
    min_score: Optional[float] = Query(None, ge=0, le=100, description="Minimum overall score"),
    has_ml_work: Optional[bool] = Query(None, description="Filter candidates with ML experience"),
    sort_by: str = Query("score", pattern="^(score|created_at|name)$"),
    order: str = Query("desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    """Generate quiet, editorial PDF executive summary with ReportLab."""
    job, candidates = _get_job_and_filtered_candidates(
        job_id=job_id,
        current_user=current_user,
        db=db,
        q=q,
        recommendation=recommendation,
        min_score=min_score,
        has_ml_work=has_ml_work,
        sort_by=sort_by,
        order=order,
    )

    pdf_buf = io.BytesIO()
    doc = SimpleDocTemplate(
        pdf_buf,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    # Palette
    accent_green = colors.HexColor("#1F5D50")
    ink_text = colors.HexColor("#1A1A17")
    muted_ink = colors.HexColor("#6E6B65")
    bg_warm = colors.HexColor("#FAF8F5")
    bg_box = colors.HexColor("#F4F1EA")
    border_hairline = colors.HexColor("#E6E1D8")

    # Styles
    base_styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=ink_text,
        spaceAfter=4,
    )

    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=muted_ink,
        spaceAfter=14,
    )

    section_style = ParagraphStyle(
        "SectionHeading",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=ink_text,
        spaceBefore=10,
        spaceAfter=6,
    )

    body_style = ParagraphStyle(
        "DocBody",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=ink_text,
    )

    small_style = ParagraphStyle(
        "DocSmall",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=muted_ink,
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=base_styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=muted_ink,
    )

    story = []

    # 1. Header
    date_str = datetime.now(timezone.utc).strftime("%B %d, %Y")
    story.append(Paragraph("Candidate Screening Summary", title_style))
    story.append(
        Paragraph(
            f"<b>Role:</b> {job.title} &nbsp;|&nbsp; <b>Date:</b> {date_str} &nbsp;|&nbsp; <b>Total Screened:</b> {len(candidates)}",
            subtitle_style,
        )
    )

    # 2. Metric Strip
    shortlist_cnt = sum(1 for c in candidates if (c["hr_verdict"] or c["ai_verdict"]) == "Shortlist")
    maybe_cnt = sum(1 for c in candidates if (c["hr_verdict"] or c["ai_verdict"]) == "Maybe")
    reject_cnt = sum(1 for c in candidates if (c["hr_verdict"] or c["ai_verdict"]) == "Reject")
    scores = [c["score"] for c in candidates if c["score"] is not None]
    avg_score = f"{sum(scores) / len(scores):.1f}" if scores else "0.0"

    metric_data = [
        [
            Paragraph(f"<b>{len(candidates)}</b><br/><font color='#6E6B65'>Candidates</font>", body_style),
            Paragraph(f"<b>{shortlist_cnt}</b><br/><font color='#1F5D50'>Shortlist</font>", body_style),
            Paragraph(f"<b>{maybe_cnt}</b><br/><font color='#B45309'>Maybe</font>", body_style),
            Paragraph(f"<b>{reject_cnt}</b><br/><font color='#B91C1C'>Reject</font>", body_style),
            Paragraph(f"<b>{avg_score}</b><br/><font color='#6E6B65'>Avg Score</font>", body_style),
        ]
    ]

    metric_table = Table(metric_data, colWidths=[108, 108, 108, 108, 108])
    metric_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg_box),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.5, border_hairline),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, border_hairline),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(metric_table)
    story.append(Spacer(1, 14))

    # 3. Top Candidate Highlight (if candidates exist)
    if candidates and candidates[0]["score"] is not None:
        top = candidates[0]
        verdict = top["hr_verdict"] or top["ai_verdict"]
        top_strengths = ", ".join(top["key_strengths"][:3]) if top["key_strengths"] else "Strong alignment with role"
        top_summary = top["summary"] or "No detailed AI summary recorded."
        
        highlight_data = [
            [
                Paragraph(
                    f"<b>Top Ranked Candidate: {top['name']}</b> &nbsp;•&nbsp; <b>Score: {top['score']:.0f}/100</b> ({verdict})<br/>"
                    f"<font color='#6E6B65'>Experience: {top['years_of_experience']} yrs &nbsp;|&nbsp; Top Skills: {top['top_skills']}</font><br/>"
                    f"<b>Key Strengths:</b> {top_strengths}<br/>"
                    f"<b>Summary:</b> {top_summary}",
                    body_style,
                )
            ]
        ]
        highlight_table = Table(highlight_data, colWidths=[540])
        highlight_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), bg_warm),
                ("BOX", (0, 0), (-1, -1), 1, accent_green),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ])
        )
        story.append(highlight_table)
        story.append(Spacer(1, 14))

    # 4. Candidates Table
    story.append(Paragraph("Candidate Rankings", section_style))

    if not candidates:
        story.append(
            Paragraph("No candidates match the selected filters.", body_style)
        )
    else:
        table_rows = [
            [
                Paragraph("#", table_header_style),
                Paragraph("Candidate", table_header_style),
                Paragraph("Score", table_header_style),
                Paragraph("AI Verdict", table_header_style),
                Paragraph("HR Status", table_header_style),
                Paragraph("Exp", table_header_style),
                Paragraph("Top Skills", table_header_style),
            ]
        ]

        for idx, c in enumerate(candidates, start=1):
            sc = f"{c['score']:.0f}" if c["score"] is not None else "-"
            hr_tag = f"{c['hr_verdict']} (edited)" if c["hr_verdict"] else "-"
            cand_label = f"<b>{c['name']}</b>"
            if c["email"]:
                cand_label += f"<br/><font color='#6E6B65'>{c['email']}</font>"

            table_rows.append([
                Paragraph(str(idx), body_style),
                Paragraph(cand_label, body_style),
                Paragraph(f"<b>{sc}</b>", body_style),
                Paragraph(c["ai_verdict"], body_style),
                Paragraph(hr_tag, small_style),
                Paragraph(c["years_of_experience"], body_style),
                Paragraph(c["top_skills"], small_style),
            ])

        cand_table = Table(
            table_rows,
            colWidths=[24, 150, 42, 64, 76, 36, 148],
            repeatRows=1,
        )
        cand_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), bg_box),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, border_hairline),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, border_hairline),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(cand_table)

    doc.build(story)
    pdf_bytes = pdf_buf.getvalue()

    date_file = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    slug = _slugify(job.title)
    filename = f"cv-screening_{slug}_{date_file}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )
