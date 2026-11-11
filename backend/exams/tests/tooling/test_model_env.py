import os
from unittest import mock

from django.test import SimpleTestCase

from config.settings import model_env


class ModelEnvTests(SimpleTestCase):
    def test_model_variable_wins_over_foundry_variable(self):
        with mock.patch.dict(os.environ, {"MODEL_ENDPOINT": "agent", "FOUNDRY_ENDPOINT": "app"}):
            self.assertEqual(model_env("ENDPOINT"), "agent")

    def test_foundry_variable_is_the_fallback(self):
        with mock.patch.dict(os.environ, {"FOUNDRY_ENDPOINT": "app"}, clear=True):
            self.assertEqual(model_env("ENDPOINT"), "app")

    def test_default_when_neither_is_set(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(model_env("PDF_DEPLOYMENT", "pdf"), "pdf")
