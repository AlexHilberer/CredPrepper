import io
import json
import zipfile
from pathlib import Path

from django.test import SimpleTestCase, override_settings

from exams.imports.formats import json_format
from exams.imports.jobs import processing
from exams.questions.schema.canonical import canonical
from exams.store import files, imports
from exams.tests.support import StorageTestCase

FOLDER = Path(json_format.__file__).parent
V2 = json.loads((FOLDER / "example.json").read_text())
V1 = json.loads((FOLDER / "example_v1.json").read_text())
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20


def candidates_of(document):
    meta, panels, names, raw = json_format.read_document(document)
    areas = [{"id": position, "name": name} for position, name in enumerate(names, 1)]
    return json_format.translate(raw, areas, panels, json_format.is_v2(document)), areas, panels


def one(question, **fields):
    document = {**V2, "questions": [{**question, **fields}]}
    return candidates_of(document)[0][0]


class ReadingTests(SimpleTestCase):
    def test_the_example_is_valid_and_covers_every_type(self):
        candidates, _, panels = candidates_of(V2)
        self.assertEqual([c.errors for c in candidates if c.errors], [])
        self.assertEqual(
            {question["type"] for question in V2["questions"]},
            {"choice", "dropdown", "matching", "ordering", "statements", "reveal"},
        )
        self.assertEqual({panel["kind"] for panel in panels.values()}, {"case_study", "scenario"})

    def test_it_says_the_same_as_the_older_example(self):
        new, _, _ = candidates_of(V2)
        old, _, _ = candidates_of(V1)
        for first, second in zip(new, old):
            a, b = first.data, second.data
            self.assertEqual(
                canonical(a["type"], a["stem"], a["explanation"], a["answer_text"], a["payload"]),
                canonical(b["type"], b["stem"], b["explanation"], b["answer_text"], b["payload"]),
            )
            self.assertEqual((first.retired, first.panel_key), (second.retired, second.panel_key))

    def test_a_case_study_is_carried_and_retired_and_source_links_are_kept(self):
        candidates, _, _ = candidates_of(V2)
        linked = [c for c in candidates if c.panel_key]
        self.assertEqual({c.panel_key for c in linked}, {"cs-contoso", "sc-inventory"})
        self.assertTrue(all(c.data["new_panel"]["title"] for c in linked))
        self.assertTrue(any(c.retired for c in candidates))
        self.assertEqual(candidates[1].source_url, "https://example.com/exam/q49")

    def test_notes_and_the_source_number_reach_the_reviewer(self):
        candidate = one(V2["questions"][0], notes=["Check the answer"], source_number=49)
        self.assertEqual((candidate.issues, candidate.source_number), (["Check the answer"], 49))

    def test_a_document_of_an_unknown_format_is_refused_and_the_old_ones_still_work(self):
        with self.assertRaises(Exception):
            json_format.read_document({"format": "other/v9", "questions": [{}]})
        self.assertEqual(json_format.read_document(V1)[0]["code"], "DP-700")
        self.assertEqual(json_format.read_document(V2)[0]["code"], "DP-700")


class ErrorTests(SimpleTestCase):
    def test_a_misspelled_field_is_named(self):
        question = dict(V2["questions"][0])
        question["choises"] = question.pop("choices")
        errors = one(question).errors
        self.assertIn("Unknown field", errors["choises"])
        self.assertEqual(errors["choices"], "This field is required.")

    def test_problems_use_the_paths_of_the_file(self):
        dropdown = json.loads(json.dumps(V2["questions"][3]))
        dropdown["blanks"][0]["correct"] = "not an option"
        self.assertEqual(list(one(dropdown).errors), ["blanks[0].correct"])
        choice = json.loads(json.dumps(V2["questions"][0]))
        for entry in choice["choices"]:
            entry.pop("correct", None)
        self.assertEqual(list(one(choice).errors), ["choices"])
        ordering = {**V2["questions"][7], "steps": ["only one"]}
        self.assertEqual(list(one(ordering).errors), ["steps"])

    def test_an_unknown_area_or_case_study_is_reported_by_name(self):
        errors = one(V2["questions"][0], area="Made up", case_study="nope").errors
        self.assertIn("Made up", errors["area"])
        self.assertIn("nope", errors["case_study"])

    def test_a_status_in_the_file_is_not_accepted(self):
        self.assertIn("status", one(V2["questions"][0], status="Verified").errors)

    def test_one_broken_question_does_not_stop_the_others(self):
        document = {**V2, "questions": [{"type": "choice", "text": "x"}, V2["questions"][0]]}
        broken, fine = candidates_of(document)[0]
        self.assertTrue(broken.errors)
        self.assertEqual(fine.errors, {})
        self.assertEqual(broken.data["type"], "multiple_choice")


def v2_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as handle:
        handle.writestr("example.json", json.dumps(V2))
        for name in ("q3-policy.png", "q4-policy.png", "q6-alert.png", "q10-exhibit.jpg", "q10-answer.jpg"):
            handle.writestr(f"images/{name}", (PNG if name.endswith(".png") else JPEG) + name.encode())
    return buffer.getvalue()


@override_settings(FOUNDRY_ENDPOINT="fake")
class ProcessingV2Tests(StorageTestCase):
    def test_a_v2_zip_becomes_reviewable_candidates_with_images(self):
        imports.create_job(
            imports.ImportJob(id="v2", user="ann", kind="zip", status="processing", stage=processing.WAITING)
        )
        files.put("imports", processing.source_name("v2"), v2_zip(), "application/zip")
        processing.process_document("v2")
        job = imports.get_job("v2")
        self.assertEqual((job.status, job.error, job.counts["total"], job.counts["clean"]), ("review", "", 15, 15))
        self.assertEqual(job.new_exam["areas"], V2["areas"])
        first = imports.get_item("v2", 2)
        self.assertIn("/api/imports/v2/images/", first.data["stem"])
