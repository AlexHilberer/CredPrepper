from .store.records import PANEL_KINDS, STATUS_UNVERIFIED, STATUS_VERIFIED, full_payload
from .uploads import upload_url

NO_CONTEXT = "none"
NO_AREA = "none"


def provider_data(provider, exams):
    return {
        "slug": provider.slug,
        "name": provider.name,
        "website_url": provider.website_url,
        "logo_url": upload_url(provider.logo),
        "levels": provider.levels,
        "exam_count": len(exams),
        "question_count": sum(exam.counts["questions"] for exam in exams),
    }


def exam_summary(exam):
    return {
        "slug": exam.slug,
        "code": exam.code,
        "title": exam.title,
        "question_count": exam.counts["questions"],
        "is_retired": exam.is_retired,
        "level": exam.level,
        "has_panels": exam.counts.get("case_study", 0) + exam.counts.get("scenario", 0) > 0,
    }


def exam_with_provider(exam, provider_name):
    return {**exam_summary(exam), "provider": exam.provider, "provider_name": provider_name}


def count_by(rows, key):
    counts = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return counts


def exam_filter_list(exams, counts, with_areas=True):
    """The exams that have results, as `{slug, code, count[, areas]}`, ordered by code."""
    return [
        {
            "slug": slug,
            "code": exams[slug].code,
            "count": counts[slug],
            **(
                {"areas": [{"id": area["id"], "name": area["name"]} for area in exams[slug].areas]}
                if with_areas
                else {}
            ),
        }
        for slug in sorted(counts, key=lambda slug: exams[slug].code)
    ]


def exam_detail(exam, provider, provider_exams, rows, panels, permissions, verified_only):
    scoped = [row for row in rows if not verified_only or row["status"] == STATUS_VERIFIED]
    area_counts = count_by(scoped, "area_id")
    areas = [{"id": area["id"], "name": area["name"], "count": area_counts.get(area["id"], 0)} for area in exam.areas]
    if area_counts.get(0):
        areas.append({"id": NO_AREA, "name": "", "count": area_counts[0]})
    kind_counts = count_by(scoped, "panel_kind")
    status_counts = count_by(rows, "status")
    return {
        "slug": exam.slug,
        "code": exam.code,
        "title": exam.title,
        "description": exam.description,
        "official_url": exam.official_url,
        "question_count": len(scoped),
        "retired_count": exam.counts.get("retired", 0),
        "is_retired": exam.is_retired,
        "level": exam.level,
        "version": exam.version,
        "provider": provider_data(provider, provider_exams),
        "areas": areas,
        "contexts": [
            {"kind": kind, "count": kind_counts.get("" if kind == NO_CONTEXT else kind, 0)}
            for kind in [*PANEL_KINDS, NO_CONTEXT]
        ],
        "type_counts": count_by(scoped, "type"),
        "status_counts": {status: status_counts.get(status, 0) for status in (STATUS_VERIFIED, STATUS_UNVERIFIED)},
        "panels": [
            {"id": panel.id, "kind": panel.kind, "title": panel.title}
            for panel in sorted(panels, key=lambda panel: (panel.kind, panel.title))
        ],
        "can_maintain": permissions.can_maintain(exam.slug),
    }


def panel_data(panel):
    return {"id": panel.id, "kind": panel.kind, "title": panel.title, "html": panel.html, "markdown": panel.markdown}


def question_data(question, exam, panels_by_id, permissions):
    panel = panels_by_id.get(question.panel_id)
    area = next((area for area in exam.areas if area["id"] == question.area_id), None)
    can_maintain = permissions.can_maintain(exam.slug)
    sees_people = can_maintain or bool(question.created_by) and question.created_by == permissions.user.username
    return {
        "id": question.id,
        "version": getattr(question, "version", ""),
        "number": question.number,
        "type": question.type,
        "status": question.status,
        "area": area["name"] if area else None,
        "area_id": area["id"] if area else None,
        "stem": question.stem,
        "explanation": question.explanation,
        "answer_text": question.answer_text,
        "retired": question.retired,
        "retired_reason": question.retired_reason or None,
        "payload": full_payload(question.payload),
        "flags": question.flags,
        "panel": panel_data(panel) if panel else None,
        "created_by": question.created_by or None if sees_people else None,
        "verified_by": question.verified_by or None if sees_people else None,
        "verified_at": question.verified_at or None,
        "can_edit": permissions.can_edit_question(question),
        "can_delete": can_maintain,
        "can_verify": can_maintain,
        **(
            {"source_pages": question.source_pages, "source_file": question.source_file}
            if can_maintain and question.source_pages
            else {}
        ),
    }
