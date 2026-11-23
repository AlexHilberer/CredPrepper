from exams.questions import verification
from exams.store import flags as flag_store
from exams.store import questions
from exams.store.records import STATUS_UNVERIFIED, STATUS_VERIFIED
from exams.tests.support import StorageTestCase, json_post

SOURCE = [{"url": "https://learn.microsoft.com/x", "title": "t", "quote": "q"}]
FLAG = {"kind": "wrong_answer", "reason": "Option B is not correct any more."}


class ReviewOverviewTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.add_exam("dp-700", areas=["Ingest", "Store"])
        self.add_exam("dp-800", areas=["Ingest"])
        self.add_exam("ac-1", provider="acme", areas=["Ingest"])
        self.keeper, self.reader, self.boss = self.make_staff("dp-700")
        self.add_question("dp-700", 1, area_id=1, type="multiple_choice", status=STATUS_UNVERIFIED)
        self.add_question("dp-700", 2, area_id=1, type="multiple_choice", status=STATUS_VERIFIED)
        self.add_question("dp-700", 3, area_id=1, type="multiple_choice", status=STATUS_VERIFIED, retired=True)
        self.add_question("dp-700", 4, area_id=0, type="multiple_choice", status=STATUS_VERIFIED)
        self.add_question("dp-700", 5, area_id=2, type="answer_reveal", status=STATUS_VERIFIED)
        self.add_question("dp-700", 6, area_id=1, type="multiple_choice", status=STATUS_VERIFIED)
        self.add_question("ac-1", 1, area_id=1, type="multiple_choice", status=STATUS_VERIFIED)
        self.check(2, "outdated")
        self.check(6, "ok")

    def check(self, number, verdict, exam="dp-700"):
        verification.save_result(
            questions.get_question(exam, number),
            {"verdict": verdict, "sources": SOURCE},
            run_id="r",
            model="m",
            seconds=1,
            may_apply=False,
        )

    def overview(self, query="", user=None):
        self.as_user(user or self.boss)
        return self.client.get("/api/review/overview/?" + query)

    def body(self, query="", user=None):
        return self.overview(query, user).json()

    def test_only_maintainers_and_admins_may_read_it_and_only_for_their_exams(self):
        self.as_user(self.reader)
        self.assertEqual(self.client.get("/api/review/overview/").status_code, 403)
        self.assertEqual(self.overview(user=self.keeper).status_code, 200)
        self.assertEqual(self.overview("exam=dp-700", self.keeper).status_code, 200)
        self.assertEqual(self.overview("exam=dp-800", self.keeper).status_code, 403)
        self.assertEqual(self.overview("exam=dp-800").status_code, 200)

    def test_counts_are_those_of_every_preset_for_the_scope(self):
        expected = {"unverified": 1, "problems": 2, "retired": 1, "unchecked": 3, "findings": 1, "all": 5}
        self.assertEqual(self.body("exam=dp-700")["counts"], expected)
        self.assertEqual(self.body("exam=dp-800")["counts"], dict.fromkeys(expected, 0))
        self.assertEqual(self.body(user=self.keeper)["counts"], expected)

    def test_filters_narrow_the_counts_and_bad_ones_are_refused(self):
        narrowed = self.body("exam=dp-700&area=1&type=multiple_choice")["counts"]
        self.assertEqual((narrowed["all"], narrowed["problems"], narrowed["findings"]), (3, 0, 1))
        self.assertEqual(self.body("exam=dp-700&verdict=ok")["counts"]["all"], 1)
        for bad in ("verdict=nope", "type=nope", "area=x"):
            self.assertEqual(self.overview(bad).status_code, 400, bad)

    def test_verifier_numbers_match_browse_with_and_without_the_ok_verdict(self):
        for query in (
            "exam=dp-700",
            "exam=dp-700&area=1",
            "exam=dp-700&type=answer_reveal",
            "area=1&type=multiple_choice",
        ):
            verifier = self.body(query)["verifier"]
            counts = self.body(query)["counts"]
            every = self.client.get(f"/api/questions/browse/?preset=all&page_size=1&{query}").json()
            ok = self.client.get(f"/api/questions/browse/?preset=all&page_size=1&verdict=ok&{query}").json()
            self.assertEqual(
                verifier,
                {
                    "findings": counts["findings"],
                    "unchecked": counts["unchecked"],
                    "ok": ok["count"],
                    "all": every["count"],
                },
                query,
            )
        self.assertEqual(self.body("exam=dp-700&verdict=outdated")["verifier"]["all"], 5)

    def test_checks_and_areas_equal_the_separate_endpoints(self):
        body = self.body("exam=dp-700")
        self.assertEqual(body["checks"], self.client.get("/api/exams/dp-700/checks/").json())
        self.assertEqual(body["areas"], self.client.get("/api/exams/dp-700/areas/").json())
        self.assertEqual(body["checks"]["summary"], {"outdated": 1, "ok": 1})
        self.assertEqual(body["areas"]["without_area"], 1)

    def test_checks_and_areas_ignore_the_filters(self):
        plain = self.body("exam=dp-700")
        narrowed = self.body("exam=dp-700&area=2&verdict=ok")
        self.assertEqual((narrowed["checks"], narrowed["areas"]), (plain["checks"], plain["areas"]))

    def test_without_an_exam_there_are_no_checks_or_areas(self):
        body = self.body()
        self.assertEqual((body["checks"], body["areas"]), (None, None))

    def test_an_exam_that_cannot_be_checked_has_no_checks_but_has_areas(self):
        body = self.body("exam=ac-1")
        self.assertIsNone(body["checks"])
        self.assertEqual(body["areas"]["areas"][0]["count"], 1)
        self.assertEqual(body["verifier"], {"findings": 0, "unchecked": 0, "ok": 0, "all": 1})

    def test_flag_counts_cover_all_maintained_exams_whatever_the_scope(self):
        self.as_user(self.reader)
        for number in (2, 4):
            json_post(self.client, f"/api/questions/dp-700.{number}/flags/", FLAG)
        self.assertTrue(flag_store.list_open("dp-700"))
        for query in ("", "exam=dp-700"):
            body = self.body(query, self.keeper)
            self.assertEqual(body["flag_review_count"], 2)
            self.assertEqual(body["flag_exams"], [{"slug": "dp-700", "code": "DP-700", "count": 2}])
        self.as_user(self.keeper)
        self.assertEqual(self.client.get("/api/auth/badges/").json()["flag_review_count"], 2)
        review = self.client.get("/api/review/flags/").json()
        self.assertEqual(review["exams"], self.body(user=self.keeper)["flag_exams"])
