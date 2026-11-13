from unittest import mock

from django.test import SimpleTestCase

from exams.ai import backoff


class JitterTests(SimpleTestCase):
    def test_the_wait_is_never_shorter_than_asked(self):
        for _ in range(200):
            self.assertGreaterEqual(backoff.with_jitter(8, 60), 8)

    def test_the_jitter_adds_at_most_half_the_wait(self):
        for _ in range(200):
            self.assertLessEqual(backoff.with_jitter(8, 60), 12)

    def test_the_cap_still_holds(self):
        for _ in range(200):
            self.assertLessEqual(backoff.with_jitter(60, 60), 60)

    def test_two_callers_rarely_wait_exactly_alike(self):
        self.assertGreater(len({backoff.with_jitter(8, 60) for _ in range(20)}), 1)

    def test_no_jitter_when_the_random_part_is_zero(self):
        with mock.patch.object(backoff.random, "uniform", return_value=0):
            self.assertEqual(backoff.with_jitter(8, 60), 8)
