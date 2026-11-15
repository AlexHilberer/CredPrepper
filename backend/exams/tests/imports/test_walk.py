from django.test import SimpleTestCase

from exams.imports.walk import walk_strings


class WalkStringsTests(SimpleTestCase):
    def test_every_string_in_nested_values_is_changed_and_the_rest_kept(self):
        value = {"a": "x", "b": ["y", {"c": "z", "d": 3}], "e": None}
        self.assertEqual(walk_strings(value, str.upper), {"a": "X", "b": ["Y", {"c": "Z", "d": 3}], "e": None})
        self.assertEqual(value["a"], "x")
