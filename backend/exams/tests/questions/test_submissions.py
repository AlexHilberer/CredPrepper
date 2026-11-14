from exams.store import catalog, questions
from exams.store import panels as panel_store
from exams.store.records import Panel
from exams.tests.support import StorageTestCase

PAYLOADS = {
    "multiple_choice": {"choices": [{"text": "Yes"}, {"text": "No"}, {"text": "Maybe"}], "answers": ["A", "C"]},
    "dropdown": {
        "template": "az {{verb}} --name {{name}}",
        "templateMode": "code",
        "blanks": [
            {"id": "verb", "label": "", "options": ["create", "delete"], "answer": "create"},
            {"id": "name", "label": "", "options": ["vm1", "vm2"], "answer": "vm2"},
        ],
    },
    "drag_drop": {
        "items": ["Standard", "Intra-class", "Inter-class"],
        "slots": [
            {"id": "all", "label": "All products", "answer": "Standard"},
            {"id": "crayons", "label": "Crayons", "answer": "Intra-class"},
        ],
        "reuse": False,
    },
    "statements": {"statements": [{"text": "Sky is blue", "answer": "Yes"}, {"text": "Grass is red", "answer": "No"}]},
    "answer_reveal": {},
}


class SubmissionTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.user = self.make_user("tester")
        self.login(self.user)
        self.area_id_value = self.area_id("Compute")
        other = self.add_exam("other", "OTHER", areas=["One", "Two", "Elsewhere"])
        self.other_area_id = other.areas[2]["id"]
        panel_store.save_panel(Panel(exam="other", id="otherpanel", kind="scenario", ref="x", title="Elsewhere"))

    def mine(self):
        return next(
            question
            for question in (questions.get_question("demo-100", row["number"]) for row in questions.scan("demo-100"))
            if question.created_by == "tester"
        )

    def submission(self, question_type="multiple_choice", **overrides):
        body = {
            "type": question_type,
            "area_id": self.area_id_value,
            "stem": "What is it?",
            "explanation": "See [docs](https://example.com).",
            "answer_text": "",
            "payload": PAYLOADS[question_type],
        }
        if question_type == "answer_reveal":
            body["answer_text"] = "![answer](/uploads/questions/a.png)"
        return {**body, **overrides}

    def post(self, body):
        return self.client.post("/api/exams/demo-100/questions/", body, content_type="application/json")

    def errors(self, body):
        response = self.post(body)
        self.assertEqual(response.status_code, 400, response.content)
        return response.json()

    def test_every_question_type_can_be_submitted(self):
        for number, question_type in enumerate(PAYLOADS, start=4):
            response = self.post(self.submission(question_type))
            self.assertEqual(response.status_code, 201, (question_type, response.content))
            self.assertEqual((response.json()["number"], response.json()["status"]), (number, "Unverified"))

    def test_submission_is_unverified_and_owned_even_if_client_says_otherwise(self):
        self.post(self.submission(status="Verified", created_by="someone-else", number=1))
        question = self.mine()
        self.assertEqual((question.status, question.number, question.area_id), ("Unverified", 4, self.area_id_value))

    def test_multiple_choice_gets_labels_and_full_payload(self):
        self.post(self.submission())
        payload = self.mine().payload
        self.assertEqual(
            payload["choices"],
            [{"label": "A", "text": "Yes"}, {"label": "B", "text": "No"}, {"label": "C", "text": "Maybe"}],
        )
        self.assertEqual((payload["answers"], payload["blanks"], payload["template"]), (["A", "C"], [], ""))

    def test_submitted_question_is_returned_by_the_question_list(self):
        self.post(self.submission("statements"))
        results = self.client.get("/api/exams/demo-100/questions/?page_size=50").json()["results"]
        self.assertEqual(results[-1]["payload"]["columns"], ["Yes", "No"])
        self.assertEqual(self.client.get("/api/exams/demo-100/questions/?verified_only=1").json()["count"], 3)
        self.assertEqual(
            catalog.get_exam("demo-100").counts,
            {"questions": 4, "Verified": 3, "Unverified": 1, "case_study": 2, "scenario": 0, "retired": 0},
        )

    def test_common_fields_are_required(self):
        errors = self.errors(self.submission(stem=" ", area_id=None, type="essay"))
        self.assertEqual(set(errors), {"stem", "area_id", "type"})

    def test_area_and_panel_must_belong_to_the_exam(self):
        errors = self.errors(self.submission(area_id=self.other_area_id, panel_id="otherpanel"))
        self.assertEqual(set(errors), {"area_id", "panel_id"})

    def test_existing_panel_can_be_attached(self):
        panel = panel_store.list_panels("demo-100")[0]
        self.post(self.submission(panel_id=panel.id))
        self.assertEqual((self.mine().panel_id, self.mine().panel_kind), (panel.id, panel.kind))

    def test_new_case_study_is_created_with_the_question(self):
        response = self.post(
            self.submission(
                new_panel={"kind": "case_study", "title": "Contoso", "markdown": "Contoso has **two** offices."}
            )
        )
        self.assertEqual(response.json()["panel"]["markdown"], "Contoso has **two** offices.")
        panel = panel_store.get_panel("demo-100", self.mine().panel_id)
        self.assertEqual((panel.kind, panel.title, panel.created_by), ("case_study", "Contoso", "tester"))

    def test_new_panel_needs_kind_title_and_text(self):
        errors = self.errors(self.submission(new_panel={"kind": "essay", "title": "", "markdown": ""}))
        self.assertEqual(set(errors), {"new_panel.kind", "new_panel.title", "new_panel.markdown"})

    def test_multiple_choice_rules(self):
        errors = self.errors(self.submission(payload={"choices": [{"text": "Only one"}], "answers": ["B"]}))
        self.assertEqual(set(errors), {"payload.choices", "payload.answers"})
        self.assertIn(
            "payload.answers",
            self.errors(self.submission(payload={"choices": [{"text": "a"}, {"text": "b"}], "answers": []})),
        )
        self.assertIn(
            "payload.choices.1.text",
            self.errors(self.submission(payload={"choices": [{"text": "a"}, {"text": " "}], "answers": ["A"]})),
        )

    def test_dropdown_rules(self):
        bad_blank = {"id": "verb", "label": "", "options": ["create", "create"], "answer": "update"}
        errors = self.errors(self.submission("dropdown", payload={**PAYLOADS["dropdown"], "blanks": [bad_blank]}))
        self.assertEqual(set(errors), {"payload.blanks.0.options", "payload.blanks.0.answer"})
        bad_id = {
            "blanks": [{"id": "has space", "label": "", "options": ["x", "y"], "answer": "x"}],
            "template": "",
            "templateMode": "",
        }
        self.assertIn("payload.blanks.0.id", self.errors(self.submission("dropdown", payload=bad_id)))
        bad_mode = {**PAYLOADS["dropdown"], "templateMode": "html"}
        self.assertIn("payload.templateMode", self.errors(self.submission("dropdown", payload=bad_mode)))

    def test_unknown_double_braces_stay_literal_code(self):
        payload = {**PAYLOADS["dropdown"], "template": "run: ${{ github.ref }} az {{verb}} --name {{name}}"}
        self.assertEqual(self.post(self.submission("dropdown", payload=payload)).status_code, 201)

    def test_a_blank_inside_literal_braces_counts_as_a_blank(self):
        payload = {**PAYLOADS["dropdown"], "template": "ref: ${{ {{verb}} }} {{verb}} {{name}}"}
        self.assertIn("payload.template", self.errors(self.submission("dropdown", payload=payload)))

    def test_a_defined_placeholder_may_appear_only_once(self):
        payload = {**PAYLOADS["dropdown"], "template": "az {{verb}} {{verb}} --name {{name}}"}
        self.assertIn("payload.template", self.errors(self.submission("dropdown", payload=payload)))

    def test_drag_drop_rules(self):
        slots = [
            {"id": "all", "label": "All", "answer": "Standard"},
            {"id": "all", "label": "Again", "answer": "Standard"},
        ]
        errors = self.errors(
            self.submission("drag_drop", payload={"items": ["Standard"], "slots": slots, "reuse": False})
        )
        self.assertEqual(set(errors), {"payload.items", "payload.slots.1.id", "payload.slots"})
        unknown_item = {**PAYLOADS["drag_drop"], "slots": [{"id": "all", "label": "All", "answer": "Premium"}]}
        self.assertIn("payload.slots.0.answer", self.errors(self.submission("drag_drop", payload=unknown_item)))

    def test_statements_rules(self):
        errors = self.errors(self.submission("statements", payload={"statements": [{"text": "", "answer": "Maybe"}]}))
        self.assertEqual(set(errors), {"payload.statements.0.text", "payload.statements.0.answer"})

    def test_answer_reveal_needs_answer(self):
        self.assertIn("answer_text", self.errors(self.submission("answer_reveal", answer_text="")))

    def test_anonymous_users_cannot_submit(self):
        self.logout()
        self.assertEqual(self.post(self.submission()).status_code, 403)
