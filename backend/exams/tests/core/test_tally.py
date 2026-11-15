from django.test import SimpleTestCase

from exams.core.clock import utc_now
from exams.core.tally import count_by, has_duplicates
from exams.store.tables import number_key


class TallyTests(SimpleTestCase):
    def test_rows_are_counted_by_a_key(self):
        rows = [{"area": 1}, {"area": 2}, {"area": 1}]
        self.assertEqual(count_by(rows, "area"), {1: 2, 2: 1})
        self.assertEqual(count_by([], "area"), {})

    def test_names_repeat_regardless_of_case(self):
        self.assertTrue(has_duplicates(["Compute", "compute"]))
        self.assertFalse(has_duplicates(["Compute", "Storage"]))

    def test_the_clock_is_timezone_aware_and_keys_are_zero_padded(self):
        self.assertIsNotNone(utc_now().tzinfo)
        self.assertEqual(number_key(42), "000042")
