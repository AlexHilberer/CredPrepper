from exams.store import flags as flag_store
from exams.tests.support import StorageTestCase, json_post

GOOD = {"kind": "wrong_answer", "reason": "Option B is not correct any more.", "link": ""}


class FlagConversationTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        self.keeper = self.make_user("keeper", "maintainer", maintained=["demo-100"])
        self.outsider = self.make_user("outsider", "maintainer", maintained=["other-200"])
        self.reader = self.make_user("reader")
        self.second = self.make_user("second")
        self.as_user(self.reader)
        self.flag_id = json_post(self.client, "/api/questions/demo-100.2/flags/", GOOD).json()["id"]
        self.url = f"/api/flags/demo-100/{self.flag_id}/"

    def send(self, user, method, path, body=None):
        self.as_user(user)
        return getattr(self.client, method)(self.url + path, body or {}, content_type="application/json")

    def test_the_owner_and_the_maintainers_of_the_exam_can_open_it_nobody_else(self):
        for user, status in [(self.reader, 200), (self.keeper, 200), (self.second, 403), (self.outsider, 403)]:
            with self.subTest(user=user.username):
                self.assertEqual(self.send(user, "get", "").status_code, status)

    def test_the_detail_has_the_question_the_conversation_and_what_the_viewer_may_do(self):
        mine = self.send(self.reader, "get", "").json()
        self.assertEqual(
            (mine["question"]["number"], mine["flag"]["reason"], mine["flag"]["messages"]), (2, GOOD["reason"], [])
        )
        self.assertEqual((mine["is_owner"], mine["can_edit"], mine["can_reply"]), (True, True, True))
        self.assertNotIn("username", mine["flag"])
        theirs = self.send(self.keeper, "get", "").json()
        self.assertEqual(
            (theirs["is_owner"], theirs["can_edit"], theirs["can_reply"], theirs["flag"]["username"]),
            (False, False, True, "reader"),
        )

    def test_both_sides_write_and_the_roles_are_kept(self):
        self.assertEqual(
            self.send(self.keeper, "post", "messages/", {"text": "Which service do you mean?"}).status_code, 201
        )
        answer = self.send(self.reader, "post", "messages/", {"text": "Azure AI Foundry."})
        self.assertEqual(answer.status_code, 201)
        thread = self.send(self.reader, "get", "").json()["flag"]["messages"]
        self.assertEqual(
            [(item["role"], item["username"], item["text"]) for item in thread],
            [("maintainer", "keeper", "Which service do you mean?"), ("user", "reader", "Azure AI Foundry.")],
        )

    def test_strangers_cannot_write_and_empty_or_oversized_texts_are_refused(self):
        self.assertEqual(self.send(self.second, "post", "messages/", {"text": "Hello"}).status_code, 403)
        self.assertEqual(self.send(self.reader, "post", "messages/", {"text": "  "}).status_code, 400)
        self.assertEqual(self.send(self.reader, "post", "messages/", {"text": "x" * 2001}).status_code, 400)
        self.assertEqual(self.send(self.reader, "post", "messages/", {"text": 5}).status_code, 400)

    def test_a_maintainer_message_is_new_for_the_owner_until_they_open_the_flag(self):
        self.send(self.keeper, "post", "messages/", {"text": "Please add a link."})
        self.assertEqual(self.send(self.reader, "get", "").status_code, 200)
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/flags/mine/").json()["unseen"], 0)
        self.send(self.keeper, "post", "messages/", {"text": "And the page."})
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/flags/mine/").json()["unseen"], 1)
        self.send(self.reader, "get", "")
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/flags/mine/").json()["unseen"], 0)

    def test_the_owner_edits_an_open_flag_but_not_the_kind_and_nobody_else_does(self):
        edited = self.send(
            self.reader,
            "patch",
            "",
            {"reason": "Option B was retired in October.", "link": "https://learn.microsoft.com/x", "kind": "other"},
        )
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(
            (edited.json()["reason"], edited.json()["kind"], bool(edited.json()["edited_at"])),
            ("Option B was retired in October.", "wrong_answer", True),
        )
        self.assertEqual(self.send(self.reader, "patch", "", {"reason": "short"}).status_code, 400)
        self.assertEqual(
            self.send(self.keeper, "patch", "", {"reason": "Maintainers cannot rewrite appeals."}).status_code, 403
        )

    def test_an_answered_flag_is_closed_for_edits_and_messages_and_keeps_the_answer_in_the_conversation(self):
        self.as_user(self.keeper)
        done = json_post(
            self.client, f"{self.url}resolve/", {"decision": "deny", "note": "The answer is still correct."}
        )
        self.assertEqual(done.status_code, 200)
        self.assertEqual(
            self.send(self.reader, "patch", "", {"reason": "Please look again, it changed."}).status_code, 403
        )
        self.assertEqual(self.send(self.reader, "post", "messages/", {"text": "But it changed!"}).status_code, 409)
        detail = self.send(self.reader, "get", "").json()
        self.assertEqual((detail["can_edit"], detail["can_reply"]), (False, False))
        self.assertEqual(
            [(item["role"], item["text"]) for item in detail["flag"]["messages"]],
            [("maintainer", "The answer is still correct.")],
        )

    def test_an_older_flag_with_only_a_note_shows_the_note_as_a_message(self):
        flag = flag_store.get_flag("demo-100", self.flag_id)

        def old_answer(stored):
            stored.status, stored.note, stored.resolved_by, stored.resolved_at = (
                "denied",
                "Older answer.",
                "keeper",
                "2026-01-01T00:00:00+00:00",
            )

        flag_store.update_flag(flag, old_answer)
        thread = self.send(self.reader, "get", "").json()["flag"]["messages"]
        self.assertEqual(
            [(item["role"], item["username"], item["text"]) for item in thread],
            [("maintainer", "keeper", "Older answer.")],
        )
