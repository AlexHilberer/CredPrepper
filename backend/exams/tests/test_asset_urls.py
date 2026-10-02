from io import StringIO

from django.core.management import call_command

from exams.asset_urls import rewrite
from exams.store import catalog, questions
from exams.store.records import Panel

from .support import StorageTestCase


class AssetUrlMigrationTests(StorageTestCase):
    def test_rewrite_only_changes_local_asset_paths(self):
        self.assertEqual(
            rewrite("![local](/media/a.png) https://example.test/media/b.png /api/media/c.png"),
            "![local](/api/media/a.png) https://example.test/media/b.png /api/media/c.png",
        )

    def test_migration_updates_saved_content_once(self):
        exam = self.add_exam("demo")
        exam.description = "![logo](/media/logo.png)"
        catalog.save_exam(exam)
        catalog.save_panel(Panel(exam="demo", id="panel", kind="scenario", ref="", title="Panel", html='<img src="/media/a.png">'))
        self.add_question("demo", 1, stem="![image](/media/a.png)", payload={"choices": [{"text": "![upload](/uploads/a.png)"}]})
        first = StringIO()
        call_command("migrate_asset_urls", stdout=first)
        self.assertIn("Updated 1 exams, 1 panels, 1 questions", first.getvalue())
        self.assertEqual(catalog.get_exam("demo").description, "![logo](/api/media/logo.png)")
        self.assertIn('/api/media/a.png', catalog.get_panel("demo", "panel").html)
        question = questions.get_question("demo", 1)
        self.assertIn("/api/media/a.png", question.stem)
        self.assertIn("/api/uploads/a.png", question.payload["choices"][0]["text"])
        version = catalog.get_exam("demo").version
        second = StringIO()
        call_command("migrate_asset_urls", stdout=second)
        self.assertIn("Updated 0 exams, 0 panels, 0 questions", second.getvalue())
        self.assertEqual(catalog.get_exam("demo").version, version)
