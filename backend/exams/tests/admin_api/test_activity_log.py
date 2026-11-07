from exams.store import exports, flags, imports
from exams.store.records import ExportRecord, Flag
from exams.tests.support import StorageTestCase


class ActivityLogTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["One"])
        self.admin, self.ann = (
            self.make_user("boss", "admin", display_name="Boss"),
            self.make_user("ann", display_name="Ann"),
        )
        for number, minute in ((1, "00"), (2, "05"), (3, "09")):
            self.add_question(
                "dp-700", number, created_by="ann", created_at=f"2026-11-03T10:{minute}:00+00:00", status="Unverified"
            )
        self.add_question("dp-700", 4, created_by="ann", created_at="2026-11-03T12:00:00+00:00", status="Unverified")
        self.add_question(
            "dp-700",
            5,
            created_by="ann",
            created_at="2026-11-03T08:00:00+00:00",
            verified_by="boss",
            verified_at="2026-11-03T13:00:00+00:00",
        )
        imports.create_job(
            imports.ImportJob(
                id="j1",
                user="ann",
                kind="pdf",
                filename="dump.pdf",
                exam="dp-700",
                status="review",
                counts={"added": 2},
            )
        )
        flags.save_flag(
            Flag(
                exam="dp-700",
                number=2,
                id="f1",
                kind="wrong_answer",
                reason="x",
                user="local-ann",
                username="ann",
                created_at="2026-11-03T14:00:00+00:00",
            )
        )
        exports.save_export(
            ExportRecord(exam="dp-700", key="k1", options={}, status="ready", generated_at="2026-11-03T15:00:00+00:00")
        )
        exports.save_export(
            ExportRecord(exam="dp-700", key="k2", options={}, status="ready", generated_at="2026-11-03T15:02:00+00:00")
        )
        self.login(self.admin)

    def log(self, query=""):
        response = self.client.get(f"/api/admin/activity/{query}")
        return response.status_code, response.json()

    def test_what_people_did_is_listed_newest_first_with_links(self):
        status, body = self.log()
        self.assertEqual(status, 200)
        by_kind = {}
        for entry in body["results"]:
            by_kind.setdefault(entry["kind"], []).append(entry)
        self.assertEqual(
            [entry["text"] for entry in by_kind["added"]],
            ["Ann added 1 question to DP-700", "Ann added 3 questions to DP-700", "Ann added 1 question to DP-700"],
        )
        self.assertEqual(by_kind["added"][0]["link"], "/review?kind=unverified&exam=dp-700")
        self.assertEqual(by_kind["verified"][0]["text"], "Boss verified question #5 of DP-700")
        self.assertEqual(by_kind["verified"][0]["link"], "/microsoft/dp-700/questions/dp-700.5/edit")
        self.assertEqual([entry["text"] for entry in by_kind["import"]], ["Ann uploaded dump.pdf for DP-700"])
        self.assertEqual(
            (by_kind["flagged"][0]["text"], by_kind["flagged"][0]["link"]),
            ("Ann flagged question #2 of DP-700 (wrong answer)", "/review?kind=flags&exam=dp-700"),
        )
        times = [entry["when"] for entry in body["results"]]
        self.assertEqual(times, sorted(times, reverse=True))

    def test_an_entry_keeps_its_id_while_more_questions_join_it(self):
        first = {entry["id"] for entry in self.log()[1]["results"] if entry["kind"] == "added"}
        self.add_question("dp-700", 6, created_by="ann", created_at="2026-11-03T10:12:00+00:00", status="Unverified")
        second = {entry["id"] for entry in self.log()[1]["results"] if entry["kind"] == "added"}
        self.assertEqual(first, second)

    def test_pdf_builds_are_opt_in_and_grouped(self):
        self.assertNotIn("pdfs", {entry["kind"] for entry in self.log()[1]["results"]})
        pdfs = [entry for entry in self.log("?kind=pdfs")[1]["results"]]
        self.assertEqual(
            [(entry["text"], entry["link"]) for entry in pdfs], [("2 PDFs of DP-700 built", "/admin?tab=pdfs")]
        )

    def test_the_list_can_be_limited_and_bad_input_is_refused(self):
        self.assertEqual(len(self.log("?limit=2")[1]["results"]), 2)
        self.assertEqual(self.log("?kind=nope")[0], 400)
        self.assertEqual(self.log("?limit=many")[0], 400)

    def test_only_admins_can_read_it(self):
        for user in (self.ann, self.make_user("keeper", "maintainer", maintained=["dp-700"])):
            self.logout(), self.login(user)
            self.assertEqual(self.log()[0], 403, user.username)
