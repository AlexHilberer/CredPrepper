import io
import zipfile
from pathlib import Path

from django.test import override_settings

from exams.imports.formats import json_format
from exams.imports.jobs import commit, processing
from exams.store import files, imports, panels, questions
from exams.store.records import Panel
from exams.tests.support import StorageTestCase

EXAMPLE = Path(json_format.__file__).with_name("example_v1.json")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20
AREAS = [
    "Implement and manage an analytics solution",
    "Ingest and transform data",
    "Monitor and optimize an analytics solution",
]


def example_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as handle:
        handle.writestr("example.json", EXAMPLE.read_text())
        for name in ("q3-policy.png", "q4-policy.png", "q6-alert.png", "q10-exhibit.jpg", "q10-answer.jpg"):
            handle.writestr(f"images/{name}", (PNG if name.endswith(".png") else JPEG) + name.encode())
    return buffer.getvalue()


@override_settings(FOUNDRY_ENDPOINT="fake")
class CommitTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=AREAS)
        for number in (1, 2, 3):
            self.add_question("dp-700", number)
        self.ann, self.boss = self.make_user("ann"), self.make_user("boss", "admin")
        imports.create_job(
            imports.ImportJob(
                id="job1", user="ann", kind="zip", exam="dp-700", status="processing", stage=processing.WAITING
            )
        )
        files.put("imports", processing.source_name("job1"), example_zip(), "application/zip")
        processing.process_document("job1")

    def accept(self, *indexes):
        for index in indexes or [row["index"] for row in imports.scan_items("job1")]:
            imports.update_item("job1", index, lambda item: setattr(item, "decision", "accepted"))

    def test_accepted_candidates_become_unverified_questions_after_the_existing_ones(self):
        self.accept()
        numbers = commit.commit("job1", self.ann)
        self.assertEqual(numbers, list(range(4, 19)))
        question = questions.get_question("dp-700", 4)
        self.assertEqual(
            (question.status, question.created_by, question.type), ("Unverified", "ann", "multiple_choice")
        )
        self.assertEqual(question.area_id, 1)

    def with_pages(self, pages=(3, 4)):
        for page in pages:
            files.put("imports", f"job1/pages/p{page:04d}.jpg", JPEG + bytes([page]), "image/jpeg")
        imports.update_item("job1", 0, lambda item: setattr(item, "pages", list(pages)))
        imports.update_job("job1", lambda job: setattr(job, "filename", "dump.pdf"))
        self.accept(0)
        commit.commit("job1", self.ann)
        return questions.get_question("dp-700", 4)

    def test_a_pdf_question_keeps_the_pages_it_was_read_from_for_the_reviewer(self):
        question = self.with_pages()
        self.assertEqual([entry["page"] for entry in question.source_pages], [3, 4])
        self.assertEqual(question.source_file, "dump.pdf")
        self.assertEqual(files.get("uploads", "sources/dp-700/4/p0003.jpg"), JPEG + bytes([3]))
        self.login(self.boss)
        shown = self.client.get("/api/questions/dp-700.4/").json()
        self.assertEqual([entry["page"] for entry in shown["source_pages"]], [3, 4])
        self.assertEqual(self.client.get(shown["source_pages"][0]["url"]).status_code, 200)
        self.login(self.ann)
        self.assertNotIn("source_pages", self.client.get("/api/questions/dp-700.4/").json())

    def test_verifying_removes_the_source_pages(self):
        self.with_pages()
        self.login(self.boss)
        self.assertEqual(
            self.client.post("/api/questions/dp-700.4/verify/", content_type="application/json").status_code, 200
        )
        self.assertEqual(files.names("uploads", "sources/dp-700/4/"), [])
        self.assertEqual(questions.get_question("dp-700", 4).source_pages, [])
        self.assertNotIn("source_pages", self.client.get("/api/questions/dp-700.4/").json())

    def test_deleting_a_rejected_question_removes_the_source_pages(self):
        self.with_pages()
        self.login(self.boss)
        self.assertEqual(self.client.delete("/api/questions/dp-700.4/").status_code, 204)
        self.assertEqual(files.names("uploads", "sources/dp-700/4/"), [])

    def test_a_question_without_pages_has_no_source(self):
        self.accept(0)
        commit.commit("job1", self.ann)
        self.assertEqual(questions.get_question("dp-700", 4).source_pages, [])

    def test_the_job_and_items_record_what_was_added(self):
        self.accept(0, 1)
        commit.commit("job1", self.ann)
        self.assertEqual(imports.get_item("job1", 0).decision, "added")
        self.assertEqual(imports.get_item("job1", 0).number, 4)
        job = imports.get_job("job1")
        self.assertEqual((job.status, job.counts["added"], job.counts["pending"]), ("review", 2, 13))

    def test_a_commit_that_died_before_marking_an_item_does_not_add_it_twice(self):
        self.accept(0)
        commit.commit("job1", self.ann)
        imports.update_item("job1", 0, lambda item: setattr(item, "decision", "accepted"))
        before = questions.next_number("dp-700")
        commit.commit("job1", self.ann)
        self.assertEqual(
            (questions.next_number("dp-700"), imports.get_item("job1", 0).decision, imports.get_item("job1", 0).number),
            (before, "added", 4),
        )

    def reworded_case(self):
        text = (
            "Contoso plans two lakehouses with bronze, silver and gold layers and keeps its source "
            "in Azure Repos. The data engineers need read and write access to every lakehouse while "
            "the analysts may only read the gold layer."
        )
        panels.save_panel(
            Panel(
                exam="dp-700",
                id="known",
                kind="case_study",
                ref="r",
                title="Contoso data platform",
                markdown=text.replace("may only read", "may read only"),
            )
        )
        imports.update_item(
            "job1",
            0,
            lambda item: item.data.update(new_panel={"kind": "case_study", "title": "Contoso", "markdown": text}),
        )
        return text

    def test_a_reworded_case_study_reuses_the_one_the_exam_has(self):
        self.reworded_case()
        self.accept(0)
        commit.commit("job1", self.ann)
        self.assertEqual(questions.get_question("dp-700", 4).panel_id, "known")
        self.assertEqual([panel.id for panel in panels.list_panels("dp-700")], ["known"])

    def test_a_reworded_scenario_reuses_the_one_the_exam_has(self):
        text = (
            "A company uses Dynamics 365 Supply Chain Management to manage inventory across three "
            "warehouses. Backorders exist on customer sales orders and must be visible to the "
            "planners before the weekly shipment run."
        )
        panels.save_panel(
            Panel(
                exam="dp-700",
                id="scen",
                kind="scenario",
                ref="s",
                title="Inventory and backorders",
                html="<p>" + text.replace("must be visible to the planners", "have to be visible to planners") + "</p>",
            )
        )
        imports.update_item(
            "job1",
            0,
            lambda item: item.data.update(
                new_panel={"kind": "scenario", "title": "Scenario: Inventory", "markdown": text}
            ),
        )
        self.accept(0)
        commit.commit("job1", self.ann)
        self.assertEqual(questions.get_question("dp-700", 4).panel_id, "scen")
        self.assertEqual([panel.id for panel in panels.list_panels("dp-700")], ["scen"])

    def test_a_different_case_study_is_still_added_as_a_new_one(self):
        self.reworded_case()
        imports.update_item(
            "job1",
            0,
            lambda item: item.data["new_panel"].update(
                markdown=(
                    "Fabrikam runs a warehouse with forty thousand products and needs nightly "
                    "replication of orders to a reporting database in another region."
                )
            ),
        )
        self.accept(0)
        commit.commit("job1", self.ann)
        self.assertNotEqual(questions.get_question("dp-700", 4).panel_id, "known")
        self.assertEqual(len(panels.list_panels("dp-700")), 2)

    def test_the_review_says_when_a_case_study_matches_an_existing_one(self):
        panels.save_panel(
            Panel(
                exam="dp-700",
                id="known2",
                kind="case_study",
                ref="r2",
                title="Contoso platform",
                markdown=(
                    "Contoso plans two lakehouses (bronze, silver, gold layers) and uses Azure Repos "
                    "for source control. Group Needs: DataEngineers read and write on all "
                    "lakehouses; DataAnalysts read the gold layer only."
                ),
            )
        )
        imports.update_job(
            "job1", lambda job: (setattr(job, "status", "processing"), setattr(job, "stage", processing.WAITING))
        )
        processing.process_document("job1")
        notes = [
            issue
            for row in imports.scan_items("job1")
            for issue in imports.get_item("job1", row["index"]).issues
            if "matches the existing" in issue
        ]
        self.assertTrue(notes)
        self.assertIn("Contoso platform", notes[0])

    def test_a_job_with_nothing_left_pending_is_done(self):
        self.accept()
        commit.commit("job1", self.ann)
        self.assertEqual(imports.get_job("job1").status, "done")

    def test_nothing_is_added_without_acceptance(self):
        self.assertEqual(commit.commit("job1", self.ann), [])
        self.assertEqual(len(questions.scan("dp-700")), 3)

    def test_each_case_study_or_scenario_is_created_once_and_linked(self):
        self.accept()
        commit.commit("job1", self.ann)
        created = panels.list_panel_summaries("dp-700")
        self.assertEqual(sorted(panel.kind for panel in created), ["case_study", "scenario"])
        linked = [questions.get_question("dp-700", number) for number in range(4, 19)]
        self.assertEqual(sum(bool(question.panel_id) for question in linked), 2)

    def test_the_retired_flag_of_the_file_is_kept_for_maintainers_only(self):
        self.accept()
        commit.commit("job1", self.boss)
        self.assertTrue(questions.get_question("dp-700", 18).retired)
        self.assertFalse(questions.get_question("dp-700", 4).retired)

    def test_a_plain_user_cannot_import_retired_questions(self):
        self.accept()
        commit.commit("job1", self.ann)
        self.assertFalse(questions.get_question("dp-700", 18).retired)

    def test_staged_images_become_permanent_uploads(self):
        self.accept()
        commit.commit("job1", self.ann)
        stem = questions.get_question("dp-700", 6).stem
        self.assertIn("/api/uploads/questions/", stem)
        self.assertNotIn("/api/imports/", stem)
        name = stem.split("/api/uploads/")[1].split(")")[0]
        self.assertTrue(files.get("uploads", name).startswith(b"\x89PNG"))

    def test_counts_and_vectors_are_refreshed_once_for_the_exam(self):
        from exams.store import catalog
        from exams.store import embeddings as vectors

        self.accept()
        commit.commit("job1", self.boss)
        counts = catalog.get_exam("dp-700").counts
        self.assertEqual((counts["questions"], counts["retired"]), (17, 1))
        self.assertIn(4, vectors.load_exam_vectors("dp-700"))

    def test_a_candidate_that_no_longer_validates_is_sent_back(self):
        imports.update_item("job1", 0, lambda item: item.data.update(stem=""))
        self.accept(0, 1)
        commit.commit("job1", self.ann)
        self.assertEqual(imports.get_item("job1", 0).decision, "pending")
        self.assertIn("commit", imports.get_item("job1", 0).errors)
        self.assertEqual(imports.get_item("job1", 1).decision, "added")

    def test_numbers_continue_when_another_question_takes_the_next_one(self):
        self.accept(0)
        original = questions.next_number
        taken = {"done": False}

        def racing(slug):
            number = original(slug)
            if not taken["done"]:
                taken["done"] = True
                self.add_question("dp-700", number)
            return number

        from unittest import mock

        with mock.patch.object(questions, "next_number", racing):
            numbers = commit.commit("job1", self.ann)
        self.assertEqual(numbers, [5])

    def test_a_failed_commit_can_be_repeated_without_duplicates(self):
        from unittest import mock

        self.accept()
        real = commit.reserve_and_create
        calls = {"count": 0}

        def failing(*args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 4:
                raise RuntimeError("storage went away")
            return real(*args, **kwargs)

        with mock.patch.object(commit, "reserve_and_create", failing), self.assertRaises(RuntimeError):
            commit.commit("job1", self.ann)
        self.assertEqual(len(questions.scan("dp-700", retired="show")), 3 + 3)
        commit.commit("job1", self.ann)
        self.assertEqual(len(questions.scan("dp-700", retired="show")), 3 + 15)
        self.assertEqual(len(panels.list_panel_summaries("dp-700")), 2)
