import json
import re
import tempfile
import zipfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import override_settings

from exams.questions import schema
from exams.questions.schema import check_question, to_internal
from exams.questions.schema.canonical import canonical
from exams.store import catalog, files, lifecycle, panels, questions
from exams.store.records import Panel, Provider, Question
from exams.tests.support import AREAS, JPEG, PNG, StorageTestCase

MEDIA_LINK = "/api/media/microsoft/rt-1/images/a.png"
UPLOAD_LINK = "/api/uploads/questions/b.jpg"

V2_QUESTIONS = [
    {
        "type": "choice",
        "text": f"Which one? ![Exhibit]({MEDIA_LINK})",
        "choices": [{"text": "one", "correct": True}, {"text": "two"}, {"text": "three", "correct": True}],
        "explanation": f"Because. ![Why]({UPLOAD_LINK})",
    },
    {
        "type": "dropdown",
        "layout": "code",
        "text": "Complete the query.",
        "template": "Readings\n| {{op1}} Previous = {{op2}}(MeterReading)",
        "blanks": [
            {"id": "op1", "options": ["evaluate", "extend"], "correct": "extend"},
            {"id": "op2", "options": ["prev", "next"], "correct": "prev"},
        ],
    },
    {
        "type": "matching",
        "text": "Which tool belongs to each stage?",
        "reuse": True,
        "items": ["Pen test", "Static analysis"],
        "targets": [
            {"label": "Pull request", "correct": "Static analysis"},
            {"label": "Delivery", "correct": "Pen test"},
        ],
    },
    {
        "type": "ordering",
        "text": "Which actions, in sequence?",
        "steps": ["Create the query.", "Create a parameter.", "Filter the table."],
        "distractors": ["Duplicate the query."],
    },
    {
        "type": "statements",
        "text": "Select Yes if true.",
        "columns": ["True", "False"],
        "statements": [{"text": "Six accounts.", "correct": "True"}, {"text": "In parallel.", "correct": "False"}],
    },
    {"type": "reveal", "text": "Which icon opens Cloud Shell?", "answer": "The `>_` button."},
]


def by_content(text):
    """The text with each stored picture link replaced by its bytes, since a load gives pictures new names."""
    return re.sub(r"/api/(media|uploads)/([^)\s]+)", lambda m: files.get(m.group(1), m.group(2)).hex()[:16], text)


def area_name(exam, question):
    return next(area["name"] for area in exam.areas if area["id"] == question.area_id)


@override_settings(FOUNDRY_ENDPOINT="fake")
class ExportPackagesTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.boss = self.make_user("boss", "admin")
        catalog.save_provider(Provider(slug="microsoft", name="Microsoft", levels=["Associate", "Expert"]))
        self.build_exam("rt-1")
        files.put("media", "microsoft/rt-1/images/a.png", PNG, "image/png")
        files.put("uploads", "questions/b.jpg", JPEG, "image/jpeg")
        self.root = Path(tempfile.mkdtemp()) / "bank"

    def build_exam(self, slug):
        exam = self.add_exam(slug, code=slug.upper(), areas=AREAS)
        exam.level, exam.description, exam.official_url = "Expert", "For admins.", "https://example.com/x"
        catalog.save_exam(exam)
        panels.save_panel(
            Panel(
                exam=slug,
                id="p1",
                kind="case_study",
                ref="r",
                title="Contoso",
                markdown=f"Overview ![Plan]({MEDIA_LINK})",
            )
        )
        for number, raw in enumerate(V2_QUESTIONS, 1):
            content = to_internal(raw)
            questions.save_question(
                Question(
                    exam=slug,
                    number=number * 3,
                    area_id=exam.areas[number % 3]["id"],
                    panel_id="p1" if number == 1 else "",
                    panel_kind="case_study" if number == 1 else "",
                    **content,
                )
            )
        lifecycle.recount(slug)

    def extra_questions(self, slug="rt-1"):
        self.add_question(slug, 40, stem="Retired one", area_id=1, retired=True)
        self.add_question(slug, 41, stem="Deleted one", area_id=1, deleted_at="2026-01-01T00:00:00")
        self.add_question(slug, 42, stem="Unverified one", area_id=1, status="Unverified")

    def export(self, *args):
        out = StringIO()
        call_command("export_packages", str(self.root), *args, stdout=out)
        return out.getvalue()

    def document(self, slug="rt-1"):
        return json.loads((self.root / "microsoft" / slug / "exam.json").read_text(encoding="utf-8"))

    def stored(self, slug):
        return {
            row["number"]: questions.get_question(slug, row["number"]) for row in questions.scan(slug, retired="show")
        }

    def forms(self, slug):
        return {
            number: canonical(q.type, by_content(q.stem), by_content(q.explanation), q.answer_text, q.payload)
            for number, q in self.stored(slug).items()
        }

    def wipe(self, slug):
        questions.delete_questions(slug)
        for panel in panels.list_panels(slug):
            panels.delete_panel(slug, panel.id)
        catalog.remove_exam(slug)
        catalog.remove_provider("microsoft")
        for container in ("media", "uploads"):
            files.delete_prefix(container, "")

    def test_the_layout_and_the_v2_document(self):
        self.export()
        document = self.document()
        self.assertEqual(
            json.loads((self.root / "providers.json").read_text()),
            {"microsoft": {"name": "Microsoft", "levels": ["Associate", "Expert"]}},
        )
        self.assertEqual(document["format"], schema.FORMAT)
        self.assertEqual(document["exam"]["code"], "RT-1")
        self.assertEqual((document["exam"]["level"], document["exam"]["description"]), ("Expert", "For admins."))
        self.assertEqual(document["areas"], AREAS)
        self.assertEqual([q["source_number"] for q in document["questions"]], [3, 6, 9, 12, 15, 18])
        self.assertEqual(document["case_studies"][0]["title"], "Contoso")
        self.assertEqual(document["questions"][0]["case_study"], "p1")
        self.assertEqual({q["type"] for q in document["questions"]}, set(schema.TYPES))
        for question in document["questions"]:
            self.assertEqual(check_question(question), {})

    def test_pictures_are_copied_by_content_and_links_rewritten(self):
        self.export()
        document = self.document()
        folder = self.root / "microsoft" / "rt-1"
        names = sorted(path.name for path in (folder / "images").iterdir())
        self.assertEqual(len(names), 2)
        first = document["questions"][0]
        self.assertNotIn("/api/", json.dumps(document))
        link = first["text"].split("(")[1].rstrip(")")
        self.assertTrue(link.startswith("images/") and link.endswith(".png"))
        self.assertEqual((folder / link).read_bytes(), PNG)
        self.assertIn(link, document["case_studies"][0]["text"])
        self.assertEqual(len(names), len(set(names)))

    def test_deleted_are_skipped_retired_and_unverified_follow_the_flags(self):
        self.extra_questions()
        out = self.export()
        numbers = [q["source_number"] for q in self.document()["questions"]]
        self.assertEqual(numbers, [3, 6, 9, 12, 15, 18, 42])
        unverified = self.document()["questions"][-1]
        self.assertTrue(unverified["notes"])
        self.assertIn("1 left out", out)
        self.export("--include-retired")
        retired = [q for q in self.document()["questions"] if q.get("retired")]
        self.assertEqual([q["source_number"] for q in retired], [40])
        self.export("--only-verified", "--include-retired")
        self.assertNotIn(42, [q["source_number"] for q in self.document()["questions"]])

    def test_two_exports_are_byte_identical_and_the_zip_too(self):
        def snapshot():
            return {
                path.relative_to(self.root).as_posix(): path.read_bytes()
                for path in sorted(self.root.rglob("*"))
                if path.is_file()
            }

        self.export("--zip")
        first, zipped = snapshot(), self.root.with_suffix(".zip").read_bytes()
        self.export("--zip")
        self.assertEqual(snapshot(), first)
        self.assertEqual(self.root.with_suffix(".zip").read_bytes(), zipped)
        with zipfile.ZipFile(self.root.with_suffix(".zip")) as archive:
            self.assertEqual(archive.namelist(), sorted(first))

    def test_filters_pick_exams_and_unknown_ones_fail(self):
        self.build_exam("rt-2")
        self.export("--exam", "rt-2")
        self.assertEqual([p.name for p in (self.root / "microsoft").iterdir()], ["rt-2"])
        self.export("--exam", "rt-1")
        self.assertEqual(sorted(p.name for p in (self.root / "microsoft").iterdir()), ["rt-1", "rt-2"])
        with self.assertRaises(CommandError):
            self.export("--exam", "nope")
        with self.assertRaises(CommandError):
            self.export("--provider", "other")

    def test_a_round_trip_into_an_empty_store_loses_nothing(self):
        self.extra_questions()
        before = self.forms("rt-1")
        old = self.stored("rt-1")
        area_name_before = {n: area_name(catalog.get_exam("rt-1"), q) for n, q in old.items()}
        self.export("--include-retired")
        self.wipe("rt-1")
        self.assertEqual(catalog.list_exams(include_deleted=True), [])
        out = StringIO()
        call_command(
            "upload_packages", str(self.root), "--inline", "--auto-approve", "--no-match", "--admin", "boss", stdout=out
        )
        exam = catalog.get_exam("rt-1")
        self.assertEqual([a["name"] for a in exam.areas], AREAS)
        self.assertEqual(
            (exam.level, exam.description, exam.official_url), ("Expert", "For admins.", "https://example.com/x")
        )
        new = self.stored("rt-1")
        # the deleted question was not exported, so it is the only one missing
        self.assertEqual(sorted(new), [3, 6, 9, 12, 15, 18, 40, 42])
        self.assertEqual(len(new), len(old))
        after = self.forms("rt-1")
        for number in new:
            self.assertEqual(after[number], before[number], number)
        self.assertTrue(new[40].retired)
        self.assertEqual({n: area_name(exam, q) for n, q in new.items()}, {n: area_name_before[n] for n in new})
        panel = panels.get_panel("rt-1", new[3].panel_id)
        self.assertEqual((panel.kind, panel.title), ("case_study", "Contoso"))
        self.assertEqual(len(panels.list_panels("rt-1")), 1)
        for text in (new[3].stem, new[3].explanation, panel.markdown):
            link = [part for part in text.split("(") if part.startswith("/api/uploads/")][0].split(")")[0]
            self.assertIn(files.get("uploads", link.removeprefix("/api/uploads/")), (PNG, JPEG))
        png_link = new[3].stem.split("(")[1].rstrip(")")
        self.assertEqual(files.get("uploads", png_link.removeprefix("/api/uploads/")), PNG)
        jpeg_link = new[3].explanation.split("(")[1].rstrip(")")
        self.assertEqual(files.get("uploads", jpeg_link.removeprefix("/api/uploads/")), JPEG)

    def test_source_url_survives_the_round_trip_and_is_absent_without_one(self):
        self.change_question("rt-1", 3, source_url="https://example.com/q/3")
        self.export()
        exported = {q["source_number"]: q for q in self.document()["questions"]}
        self.assertEqual(exported[3]["source_url"], "https://example.com/q/3")
        self.assertTrue(all("source_url" not in q for number, q in exported.items() if number != 3))
        self.wipe("rt-1")
        call_command(
            "upload_packages",
            str(self.root),
            "--inline",
            "--auto-approve",
            "--no-match",
            "--admin",
            "boss",
            stdout=StringIO(),
        )
        self.assertEqual(self.stored("rt-1")[3].source_url, "https://example.com/q/3")
        self.assertEqual(self.stored("rt-1")[6].source_url, "")
        again = Path(tempfile.mkdtemp()) / "bank"
        call_command("export_packages", str(again), stdout=StringIO())
        second = json.loads((again / "microsoft" / "rt-1" / "exam.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {q["source_number"]: q.get("source_url") for q in second["questions"]},
            {q["source_number"]: q.get("source_url") for q in self.document()["questions"]},
        )

    def test_a_stored_question_without_the_field_still_loads(self):
        document = questions.get_question("rt-1", 3).to_dict()
        del document["source_url"]
        self.assertEqual(Question.from_dict(document).source_url, "")
