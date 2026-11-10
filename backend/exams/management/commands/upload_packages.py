import json
import tempfile
import zipfile
from pathlib import Path
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError

from exams.imports.jobs import auto_approve, commit, processing
from exams.store import catalog, files, imports, users
from exams.store.records import Provider


def packages_of(folder):
    """[(provider slug, exam slug, folder)] of every upload package below `folder`."""
    return sorted(
        (path.parent.parent.name, path.parent.name, path.parent) for path in Path(folder).glob("*/*/exam.json")
    )


def zip_of(package):
    handle = tempfile.TemporaryFile()
    with zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(package.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(package).as_posix())
    handle.seek(0)
    return handle.read()


def ensure_providers(folder):
    """Create the providers named in providers.json with their levels."""
    path = Path(folder) / "providers.json"
    for slug, entry in (json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}).items():
        provider = catalog.get_provider(slug, include_deleted=True)
        if provider is None:
            catalog.save_provider(Provider(slug=slug, name=entry.get("name") or slug, levels=entry.get("levels", [])))


class Command(BaseCommand):
    help = "Load upload packages (<provider>/<exam>/exam.json plus images/) through the import pipeline as an admin"

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--provider")
        parser.add_argument("--exam")
        parser.add_argument("--admin", help="Username of the admin the jobs belong to (default: the first admin)")
        parser.add_argument("--auto-approve", action="store_true")
        parser.add_argument("--replace", action="store_true", help="Reload exams that already exist")
        parser.add_argument("--no-match", action="store_true", help="Skip the duplicate check")
        parser.add_argument("--inline", action="store_true", help="Process here instead of through the queue")

    def handle(
        self,
        folder,
        provider=None,
        exam=None,
        admin=None,
        auto_approve=False,
        replace=False,
        no_match=False,
        inline=False,
        **options,
    ):
        if not Path(folder).is_dir():
            raise CommandError(f"Folder not found: {folder}")
        admin_user = (
            users.find_user(admin)
            if admin
            else next((user for user in users.list_users() if user.role == "admin"), None)
        )
        if admin_user is None or admin_user.role != "admin":
            raise CommandError("No admin user found; pass --admin or create one.")
        ensure_providers(folder)
        started = []
        for provider_slug, exam_slug, package in packages_of(folder):
            if (provider and provider != provider_slug) or (exam and exam != exam_slug):
                continue
            existing = catalog.get_exam(exam_slug, include_deleted=True)
            if existing and not replace:
                self.stdout.write(f"{exam_slug}: exists, skipped (use --replace)")
                continue
            job = imports.create_job(
                imports.ImportJob(
                    id=uuid4().hex[:16],
                    user=admin_user.username,
                    kind="zip",
                    filename=f"{exam_slug}.zip",
                    status="processing",
                    stage=processing.WAITING,
                    exam=exam_slug if existing else "",
                    new_exam={} if existing else {"provider": provider_slug},
                    mode="replace" if existing else "add",
                    auto_approve=auto_approve,
                    committer=admin_user.username if auto_approve else "",
                    no_match=no_match,
                )
            )
            files.put("imports", processing.source_name(job.id), zip_of(package), "application/zip")
            started.append((exam_slug, job.id))
            if inline:
                self.run_inline(job.id, admin_user.username)
            else:
                imports.enqueue(job.id)
            self.stdout.write(f"{exam_slug}: job {job.id}")
        self.stdout.write(f"{len(started)} packages started")

    def run_inline(self, job_id, username):
        processing.process_document(job_id)
        job = imports.get_job(job_id)
        if job.auto_approve and job.status == "review":
            auto_approve.run(job_id, username)
            commit.run_commit(job_id)
