import json
from pathlib import Path

from exams.store import catalog

INFO_FILE = Path(__file__).parent / "data" / "exam_info.json"
FIELDS = ("description", "official_url", "level")


class InfoError(Exception):
    pass


def load_info(path=INFO_FILE):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_entry(slug, entry, provider):
    if entry.get("official_url") and not entry["official_url"].startswith("https://"):
        raise InfoError(f"{slug}: the official page must be an https address")
    if entry.get("level") and entry["level"] not in provider.levels:
        raise InfoError(f"{slug}: level {entry['level']!r} is not one of {provider.slug}'s levels {provider.levels}")


def apply_info(info, overwrite=False, write=lambda text: None):
    """Fill provider levels and exam description, official page and level; fields with a value are kept
    unless `overwrite`.
    """
    counts = {"changed": 0, "unchanged": 0, "skipped": 0}
    for slug, entry in info.get("providers", {}).items():
        provider = catalog.get_provider(slug, include_deleted=True)
        if provider is None:
            write(f"skipped provider {slug}: not found")
            continue
        if entry.get("levels") and (overwrite or not provider.levels):
            provider.levels = list(entry["levels"])
            catalog.save_provider(provider)
    for slug, entry in info.get("exams", {}).items():
        exam = catalog.get_exam(slug, include_deleted=True)
        provider = exam and catalog.get_provider(exam.provider, include_deleted=True)
        if exam is None or provider is None:
            counts["skipped"] += 1
            write(f"skipped {slug}: not found")
            continue
        check_entry(slug, entry, provider)
        changed = False
        for name in FIELDS:
            value = entry.get(name) or ""
            if value and getattr(exam, name) != value and (overwrite or not getattr(exam, name)):
                setattr(exam, name, value)
                changed = True
        if changed:
            catalog.save_exam(exam)
        counts["changed" if changed else "unchanged"] += 1
    return counts
