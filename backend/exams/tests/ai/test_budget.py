from datetime import datetime, timezone
from unittest import mock

from django.test import SimpleTestCase, override_settings

from exams.ai import budget, foundry, llm
from exams.tests.ai.test_llm import SCHEMA
from exams.tests.support import http_error

BLOCK = {"x-ms-budget-cause": "budget_exceeded"}


def utc(year, month, day, hour=12):
    return datetime(year, month, day, hour, tzinfo=timezone.utc)


class RecogniseTests(SimpleTestCase):
    def test_the_header_marks_a_budget_block(self):
        self.assertTrue(budget.is_budget_block(http_error(429, headers=BLOCK)))

    def test_the_message_marks_a_budget_block_without_the_header(self):
        self.assertTrue(budget.is_budget_block(http_error(429), "Budget exceeded for cost control 'x'"))

    def test_an_ordinary_throttle_or_other_status_is_not_one(self):
        self.assertFalse(budget.is_budget_block(http_error(429, "5"), "Too many requests"))
        self.assertFalse(budget.is_budget_block(http_error(403, headers=BLOCK)))


@override_settings(FOUNDRY_ENDPOINT="https://f.example", FOUNDRY_API_KEY="k", FOUNDRY_CHAT_TOKENS_PER_MINUTE=10_000_000)
class CallTests(SimpleTestCase):
    def test_a_chat_call_stops_at_once_and_is_not_an_llm_error(self):
        with (
            mock.patch("urllib.request.urlopen", side_effect=http_error(429, headers=BLOCK)) as call,
            mock.patch("time.sleep") as sleep,
        ):
            with self.assertRaises(budget.BudgetExhausted) as caught:
                llm.chat("system", [llm.text_part("hi")], SCHEMA)
        self.assertEqual(call.call_count, 1)
        sleep.assert_not_called()
        self.assertNotIsInstance(caught.exception, llm.LlmError)
        self.assertIn("continues automatically on", str(caught.exception))

    def test_an_ordinary_429_is_still_retried(self):
        with mock.patch("urllib.request.urlopen", side_effect=http_error(429, "1")) as call, mock.patch("time.sleep"):
            with self.assertRaises(llm.LlmError):
                llm.chat("system", [llm.text_part("hi")], SCHEMA)
        self.assertEqual(call.call_count, llm.ATTEMPTS)

    def test_an_embedding_call_raises_an_error_that_best_effort_callers_tolerate(self):
        with mock.patch("urllib.request.urlopen", side_effect=http_error(429, headers=BLOCK)) as call:
            with self.assertRaises(foundry.EmbeddingUnavailable) as caught:
                foundry.embed_texts(["a"])
        self.assertEqual(call.call_count, 1)
        self.assertIsInstance(caught.exception, budget.BudgetExhausted)


class ResetTests(SimpleTestCase):
    def setUp(self):
        patcher = mock.patch("exams.ai.budget.setting", return_value=20)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_before_the_reset_day_the_next_reset_is_this_month(self):
        self.assertEqual(budget.next_reset(utc(2026, 11, 19)), utc(2026, 11, 20, 0))
        self.assertEqual(budget.last_reset(utc(2026, 11, 19)), utc(2026, 10, 20, 0))

    def test_on_and_after_the_reset_day_the_next_reset_is_next_month(self):
        self.assertEqual(budget.next_reset(utc(2026, 11, 20, 1)), utc(2026, 12, 20, 0))
        self.assertEqual(budget.last_reset(utc(2026, 11, 25)), utc(2026, 11, 20, 0))

    def test_the_year_boundaries(self):
        self.assertEqual(budget.next_reset(utc(2026, 12, 25)), utc(2027, 1, 20, 0))
        self.assertEqual(budget.last_reset(utc(2027, 1, 5)), utc(2026, 12, 20, 0))

    def test_a_day_beyond_the_month_end_uses_the_last_day(self):
        with mock.patch("exams.ai.budget.setting", return_value=31):
            self.assertEqual(budget.next_reset(utc(2027, 2, 1)), utc(2027, 2, 28, 0))
            self.assertEqual(budget.next_reset(utc(2026, 11, 1)), utc(2026, 11, 30, 0))

    def test_the_message_names_the_date(self):
        self.assertIn("20 Dec 2026", budget.message_for(utc(2026, 11, 25)))
