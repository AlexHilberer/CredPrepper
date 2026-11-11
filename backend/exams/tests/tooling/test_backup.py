from datetime import datetime, timezone
from io import StringIO
from unittest import mock

from azure.data.tables import EdmType, EntityProperty
from django.core.management import call_command
from django.test import SimpleTestCase

from exams.backup import export, layout, restore
from exams.backup.target import backup_container
from exams.store import clients, files, panels, questions
from exams.store import embeddings as embedding_store
from exams.store.records import Panel
from exams.tests.support import StorageTestCase, table_only


class LayoutTests(SimpleTestCase):
    def test_every_kind_of_value_survives_a_line_of_text(self):
        entity = {
            "PartitionKey": "p",
            "RowKey": "1",
            "text": "Grüße ✓",
            "n": 3,
            "x": 0.5,
            "flag": True,
            "vec": b"\x00\x01\xfe",
            "big": EntityProperty(2**40, EdmType.INT64),
            "when": datetime(2026, 11, 3, tzinfo=timezone.utc),
        }
        back = layout.entity_of_line(layout.entity_line(entity))
        self.assertEqual(
            {key: back[key] for key in ("PartitionKey", "text", "n", "x", "flag", "vec", "when")},
            {key: entity[key] for key in ("PartitionKey", "text", "n", "x", "flag", "vec", "when")},
        )
        self.assertEqual((back["big"].value, back["big"].edm_type), (2**40, EdmType.INT64))

    def test_exports_are_only_backed_up_together(self):
        self.assertNotIn("exports", layout.tables_of(False))
        self.assertNotIn("imports", layout.tables_of(True))
        self.assertIn("exports", layout.tables_of(True))
        self.assertEqual(layout.containers_of(False), ["media", "uploads"])
        self.assertIn("exports", layout.containers_of(True))

    def test_only_timestamps_are_backup_names(self):
        self.assertTrue(layout.is_stamp(layout.new_stamp()))
        for text in ("latest.json", "blobs", "2026-11-03", ""):
            self.assertFalse(layout.is_stamp(text))


@table_only
class BackupTests(StorageTestCase):
    def setUp(self):
        super().setUp()
        self.import_fixtures()
        panels.save_panel(
            Panel(exam="demo-100", id="p1", kind="scenario", ref="r", title="Series", markdown="Text of the series")
        )
        embedding_store.save_row("demo-100", 1, [0.25, 0.5], [0.75, 1.0], "hash", "model")
        files.put("media", "microsoft/demo-100/images/a.png", b"\x89PNG-a", "image/png")
        files.put("uploads", "questions/b.png", b"\x89PNG-bb", "image/png")
        self.target = backup_container()
        self.lines = []

    def say(self, text):
        self.lines.append(text)

    def everything(self):
        found = {}
        for name in layout.tables_of(False):
            found[name] = sorted(
                (entity["PartitionKey"], entity["RowKey"], layout.entity_line(entity))
                for entity in clients.table(name).query_entities("PartitionKey ne ''")
            )
        return found

    def wipe(self):
        for name in layout.tables_of(True):
            table = clients.table(name)
            for entity in list(table.query_entities("PartitionKey ne ''", select=["PartitionKey", "RowKey"])):
                table.delete_entity(entity["PartitionKey"], entity["RowKey"])
        for container_name in layout.containers_of(True):
            for blob in list(clients.container(container_name).list_blobs()):
                clients.container(container_name).delete_blob(blob.name)

    def test_a_backup_holds_every_table_and_image_and_points_to_itself_as_the_latest(self):
        manifest = export.backup(self.target, say=self.say)
        self.assertEqual(
            manifest["tables"]["questions"]["rows"],
            len(list(clients.table("questions").query_entities("PartitionKey ne ''"))),
        )
        self.assertGreater(manifest["tables"]["exams"]["rows"], 0)
        self.assertEqual({image["name"] for image in manifest["images"]["media"]}, {"microsoft/demo-100/images/a.png"})
        names = {blob.name for blob in self.target.list_blobs()}
        self.assertIn(f"{manifest['stamp']}/tables/questions.jsonl.gz", names)
        self.assertIn("blobs/uploads/questions/b.png", names)
        self.assertEqual(restore.read_json(self.target, "latest.json"), {"backup": manifest["stamp"]})
        self.assertNotIn(f"{manifest['stamp']}/tables/exports.jsonl.gz", names)

    def test_a_restore_brings_back_exactly_what_was_there(self):
        before = self.everything()
        manifest = export.backup(self.target, say=self.say)
        self.wipe()
        self.assertTrue(restore.is_empty())
        restore.restore(self.target, "latest", say=self.say)
        self.assertEqual(self.everything(), before)
        self.assertEqual(files.get("media", "microsoft/demo-100/images/a.png"), b"\x89PNG-a")
        self.assertEqual(files.get("uploads", "questions/b.png"), b"\x89PNG-bb")
        vectors = embedding_store.load_exam_vectors("demo-100")[1]
        self.assertEqual([round(value, 2) for value in vectors[0]], [0.25, 0.5])
        self.assertTrue(questions.get_question("demo-100", 1).stem)
        self.assertEqual(manifest["stamp"], restore.chosen_backup(self.target, "latest"))

    def test_a_system_that_holds_data_is_not_overwritten_unless_asked(self):
        export.backup(self.target, say=self.say)
        with self.assertRaisesRegex(restore.RestoreRefused, "already holds data"):
            restore.restore(self.target, "latest", say=self.say)
        restore.restore(self.target, "latest", overwrite=True, say=self.say)

    def test_a_second_backup_copies_no_image_again_and_old_backups_are_pruned(self):
        stamps = iter(["20261101T020000Z", "20261102T020000Z", "20261103T020000Z"])
        with mock.patch.object(layout, "new_stamp", lambda: next(stamps)):
            for _ in range(3):
                self.lines.clear()
                export.backup(self.target, keep=2, say=self.say)
        self.assertIn("  media: 1 files, 0 copied", self.lines)
        kept = {
            blob.name.split("/", 1)[0]
            for blob in self.target.list_blobs()
            if layout.is_stamp(blob.name.split("/", 1)[0])
        }
        self.assertEqual(kept, {"20261102T020000Z", "20261103T020000Z"})
        self.assertTrue(any(blob.name.startswith("blobs/media/") for blob in self.target.list_blobs()))

    def test_a_named_backup_can_be_restored_and_a_wrong_name_is_refused(self):
        with mock.patch.object(layout, "new_stamp", lambda: "20261101T020000Z"):
            export.backup(self.target, say=self.say)
        self.wipe()
        restore.restore(self.target, "20261101T020000Z", say=self.say)
        self.assertFalse(restore.is_empty())
        with self.assertRaises(restore.RestoreRefused):
            restore.chosen_backup(self.target, "../etc")

    def test_a_damaged_backup_is_noticed(self):
        manifest = export.backup(self.target, say=self.say)
        manifest["tables"]["exams"]["rows"] += 1
        export.upload_json(self.target, f"{manifest['stamp']}/manifest.json", manifest)
        self.wipe()
        with self.assertRaisesRegex(restore.RestoreRefused, "damaged"):
            restore.restore(self.target, "latest", say=self.say)

    def test_the_commands_do_the_same(self):
        before = self.everything()
        out = StringIO()
        call_command("backup_data", stdout=out)
        self.assertRegex(out.getvalue(), r"Backup \d{8}T\d{6}Z is complete")
        self.wipe()
        call_command("restore_data", stdout=out)
        self.assertEqual(self.everything(), before)
        from django.core.management import CommandError

        with self.assertRaises(CommandError):
            call_command("restore_data", stdout=out)
