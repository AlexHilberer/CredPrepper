from io import StringIO

from django.core.management import call_command

from exams.store import exports as export_store
from exams.store.records import ExportRecord
from exams.tests.support import StorageTestCase


class ReportExportsTests(StorageTestCase):
    def test_the_report_counts_states_and_groups_failure_reasons(self):
        for key, status, error in (
            ("a", "failed", "Backend error 504\nmore"),
            ("b", "failed", "Backend error 504"),
            ("c", "failed", ""),
            ("d", "ready", ""),
        ):
            export_store.save_export(ExportRecord(exam="demo-100", key=key, options={}, status=status, error=error))
        out = StringIO()
        call_command("report_exports", stdout=out)
        text = out.getvalue()
        self.assertIn("States: failed 3, ready 1", text)
        self.assertIn("2  Backend error 504", text)
        self.assertIn("1  (no message)", text)
