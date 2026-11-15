
from exams.store import catalog, panels, questions
from exams.store.records import Panel
from exams.tests.support import StorageTestCase, json_patch

CASE = (
    "Contoso plans two lakehouses with bronze, silver and gold layers and keeps its source in Azure "
    "Repos. The data engineers need read and write access to every lakehouse while the analysts may "
    "read the gold layer only."
)


class PanelAdminTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["One"])
        panels.save_panel(Panel(exam="dp-700", id="p1", kind="case_study", ref="r1", title="Contoso", markdown=CASE))
        panels.save_panel(
            Panel(
                exam="dp-700", id="p2", kind="scenario", ref="r2", title="Inventory", html="<p>Stock <b>levels</b></p>"
            )
        )
        self.add_question("dp-700", 1, panel_id="p1")
        self.add_question("dp-700", 2, panel_id="p1")
        self.admin, self.user = self.make_user("boss", "admin"), self.make_user("ann")
        self.login(self.admin)

    def test_each_panel_lists_its_questions_with_what_is_needed_to_find_them(self):
        self.add_question(
            "dp-700",
            3,
            panel_id="p1",
            status="Verified",
            area_id=1,
            stem="**Which** lakehouse role should the analysts get?",
            retired=True,
        )
        self.add_question("dp-700", 4, panel_id="p2", stem="Stock question", deleted_at="2026-01-01T00:00:00Z")
        data = {panel["id"]: panel for panel in self.client.get("/api/exams/dp-700/panels/").json()}
        listed = data["p1"]["question_list"]
        self.assertEqual([item["number"] for item in listed], [1, 2, 3])
        self.assertEqual(data["p1"]["questions"], 3)
        self.assertEqual(
            listed[2],
            {
                "id": "dp-700.3",
                "number": 3,
                "status": "Verified",
                "retired": True,
                "area": "One",
                "preview": "Which lakehouse role should the analysts get?",
            },
        )
        self.assertEqual(data["p2"]["question_list"], [])

    def test_an_edit_answers_with_the_questions_too(self):
        answer = json_patch(self.client, "/api/exams/dp-700/panels/p1/", {"title": "Contoso 2", "text": "New text"}).json()
        self.assertEqual([item["number"] for item in answer["question_list"]], [1, 2])

    def test_changing_the_kind_of_a_panel_updates_its_questions(self):
        self.change_question("dp-700", 1, panel_kind="case_study")
        json_patch(self.client, "/api/exams/dp-700/panels/p1/", {"title": "Contoso", "text": "Text", "kind": "scenario"})
        self.assertEqual(questions.get_question("dp-700", 1).panel_kind, "scenario")
        self.assertEqual(questions.get_question("dp-700", 2).panel_kind, "scenario")
        self.assertEqual(catalog.get_exam("dp-700").counts["scenario"], 2)

    def test_changing_the_kind_also_reaches_retired_and_deleted_questions_and_outdates_the_pdfs(self):
        self.add_question("dp-700", 3, panel_id="p1", panel_kind="case_study", retired=True)
        self.add_question("dp-700", 4, panel_id="p1", panel_kind="case_study", deleted_at="2026-01-01T00:00:00Z")
        before = catalog.get_exam("dp-700").version
        json_patch(self.client, "/api/exams/dp-700/panels/p1/", {"title": "Contoso", "text": "Text", "kind": "scenario"})
        self.assertEqual([questions.get_question("dp-700", n).panel_kind for n in (3, 4)], ["scenario", "scenario"])
        exam = catalog.get_exam("dp-700")
        self.assertNotEqual(exam.version, before)
        self.assertEqual((exam.counts["questions"], exam.counts["retired"]), (2, 1))

    def test_the_exam_list_says_which_exams_have_case_studies_or_scenarios(self):
        self.change_question("dp-700", 1, panel_kind="case_study")
        self.add_exam("plain-100", areas=["One"])
        self.add_question("plain-100", 1)
        by_slug = {item["slug"]: item for item in self.client.get("/api/exams/").json()}
        self.assertEqual((by_slug["dp-700"]["has_panels"], by_slug["plain-100"]["has_panels"]), (True, False))

    def test_the_admin_sees_every_panel_with_its_questions(self):
        data = self.client.get("/api/exams/dp-700/panels/").json()
        self.assertEqual(
            [(panel["title"], panel["kind"], panel["questions"]) for panel in data],
            [("Contoso", "case_study", 2), ("Inventory", "scenario", 0)],
        )
        self.assertEqual(data[1]["text"], "<p>Stock <b>levels</b></p>")
        self.assertTrue(data[1]["is_html"])

    def test_editing_keeps_the_id_so_the_questions_stay_linked_and_outdates_the_pdfs(self):
        before = catalog.get_exam("dp-700").version
        response = json_patch(
            self.client,
            "/api/exams/dp-700/panels/p2/",
            {"title": "Inventory and backorders", "text": "Stock levels and **backorders**."},
        )
        self.assertEqual(
            (response.status_code, response.json()["title"], response.json()["is_html"]),
            (200, "Inventory and backorders", False),
        )
        stored = panels.get_panel("dp-700", "p2")
        self.assertEqual(
            (stored.id, stored.html, stored.markdown, stored.ref), ("p2", "", "Stock levels and **backorders**.", "r2")
        )
        self.assertEqual(questions.get_question("dp-700", 1).panel_id, "p1")
        self.assertNotEqual(catalog.get_exam("dp-700").version, before)

    def test_a_blank_title_or_text_or_an_unknown_kind_is_refused(self):
        for bad in (
            {"title": " ", "text": "x"},
            {"title": "T", "text": ""},
            {"title": "T", "text": "x", "kind": "essay"},
        ):
            self.assertEqual(json_patch(self.client, "/api/exams/dp-700/panels/p1/", bad).status_code, 400, bad)
        self.assertEqual(panels.get_panel("dp-700", "p1").title, "Contoso")
        self.assertEqual(
            json_patch(self.client, "/api/exams/dp-700/panels/nope/", {"title": "T", "text": "x"}).status_code, 404
        )
        self.assertEqual(
            json_patch(self.client, "/api/exams/dp-700/panels/a%5Cb/", {"title": "T", "text": "x"}).status_code, 404
        )

    def test_the_maintainer_of_the_exam_can_use_it_and_nobody_else_but_admins(self):
        self.add_exam("other", areas=["One"])
        for outsider in (self.user, self.make_user("keeper", "maintainer", maintained=["other"])):
            self.logout(), self.login(outsider)
            self.assertEqual(self.client.get("/api/exams/dp-700/panels/").status_code, 403, outsider.username)
            self.assertEqual(
                json_patch(self.client, "/api/exams/dp-700/panels/p1/", {"title": "T", "text": "x"}).status_code,
                403,
                outsider.username,
            )
        self.logout(), self.login(self.make_user("owner", "maintainer", maintained=["dp-700"]))
        self.assertEqual(self.client.get("/api/exams/dp-700/panels/").status_code, 200)
        self.assertEqual(
            json_patch(
                self.client, "/api/exams/dp-700/panels/p1/", {"title": "Contoso data platform", "text": CASE}
            ).status_code,
            200,
        )
