from exams.store.clients import table
from exams.store.documents import decode, encode
from exams.store.records import Panel
from exams.store.tables import delete_partition, delete_row, get_record, list_records

PANELS = "panels"
FETCH_SIZE = 40
PANEL_COLUMNS = ("kind", "title", "ref")


def list_panels(exam_slug):
    return list_records(PANELS, exam_slug, Panel)


def list_panel_summaries(exam_slug):
    """Panels without their texts (id, kind, title, ref); rows stored before the light columns existed
    are read in full.
    """
    rows = table(PANELS).query_entities(
        "PartitionKey eq @partition", parameters={"partition": exam_slug}, select=["RowKey", *PANEL_COLUMNS]
    )
    return [
        Panel(exam=exam_slug, id=row["RowKey"], kind=row["kind"], ref=row["ref"], title=row["title"])
        if "title" in row
        else get_panel(exam_slug, row["RowKey"])
        for row in rows
    ]


def get_panels(exam_slug, panel_ids):
    found, ids = {}, sorted(panel_ids)
    for start in range(0, len(ids), FETCH_SIZE):
        group = ids[start : start + FETCH_SIZE]
        parameters = {"partition": exam_slug, **{f"r{index}": panel_id for index, panel_id in enumerate(group)}}
        wanted = " or ".join(f"RowKey eq @r{index}" for index in range(len(group)))
        for row in table(PANELS).query_entities(f"PartitionKey eq @partition and ( {wanted} )", parameters=parameters):
            panel = Panel.from_dict(decode(row))
            found[panel.id] = panel
    return found


def get_panel(exam_slug, panel_id):
    return get_record(PANELS, exam_slug, panel_id, Panel)


def delete_panel(exam_slug, panel_id):
    delete_row(PANELS, exam_slug, panel_id)


def save_panel(panel):
    columns = {name: getattr(panel, name) for name in PANEL_COLUMNS}
    table(PANELS).upsert_entity(encode(panel.exam, panel.id, panel.to_dict(), columns), mode="replace")


def delete_panels(exam_slug):
    delete_partition(PANELS, exam_slug)
