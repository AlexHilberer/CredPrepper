"""SQL models of the data that moves from Table Storage to SQL Server (used with STORE_BACKEND=sql)."""

from django.db import models


class Provider(models.Model):
    slug = models.CharField(max_length=100, primary_key=True)
    name = models.CharField(max_length=255, db_index=True)
    website_url = models.CharField(max_length=500, blank=True)
    logo = models.CharField(max_length=500, blank=True)
    levels = models.JSONField(default=list)
    deleted_at = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "exams"


class Exam(models.Model):
    slug = models.CharField(max_length=120, primary_key=True)
    provider = models.CharField(max_length=100, db_index=True)  # no foreign key: an exam may outlive its provider row
    code = models.CharField(max_length=120, db_index=True)
    title = models.CharField(max_length=255)
    is_retired = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    official_url = models.CharField(max_length=500, blank=True)
    level = models.CharField(max_length=40, blank=True)
    last_area_id = models.IntegerField(default=0)
    counts = models.JSONField(default=dict)
    version = models.CharField(max_length=40, blank=True)
    source_hash = models.CharField(max_length=64, blank=True)
    deleted_at = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "exams"


class ExamArea(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="area_rows")
    area_id = models.IntegerField()
    name = models.CharField(max_length=255)
    position = models.IntegerField(default=0)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "area_id"], name="exam_area_unique")]


class User(models.Model):
    id = models.CharField(max_length=100, primary_key=True)
    username = models.CharField(max_length=150, unique=True)
    display_name = models.CharField(max_length=255, blank=True)
    email = models.CharField(max_length=255, blank=True)
    role = models.CharField(max_length=20, default="user")
    preferences = models.JSONField(default=dict)
    password_hash = models.CharField(max_length=255, blank=True)
    entra_oid = models.CharField(max_length=100, blank=True, db_index=True)
    last_seen_at = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "exams"


class UserMaintainedExam(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="maintained_rows")
    exam_slug = models.CharField(max_length=120)
    position = models.IntegerField(default=0)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["user", "exam_slug"], name="user_maintained_unique")]


class Panel(models.Model):
    exam = models.CharField(max_length=120)
    key = models.CharField(max_length=64)  # the panel id
    kind = models.CharField(max_length=20)
    ref = models.CharField(max_length=300, blank=True)
    title = models.CharField(max_length=255, blank=True)
    html = models.TextField(blank=True)
    markdown = models.TextField(blank=True)
    created_by = models.CharField(max_length=150, blank=True)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "key"], name="panel_unique")]


class Question(models.Model):
    exam = models.CharField(max_length=120)
    number = models.IntegerField()
    type = models.CharField(max_length=30)
    status = models.CharField(max_length=12)
    stem = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    answer_text = models.TextField(blank=True)
    payload = models.JSONField(default=dict)
    flags = models.JSONField(default=dict)
    panel_id = models.CharField(max_length=64, blank=True)
    panel_kind = models.CharField(max_length=20, blank=True)
    area_id = models.IntegerField(default=0)
    accepted = models.CharField(max_length=500, blank=True)
    deleted_at = models.CharField(max_length=40, blank=True)
    deleted_by = models.CharField(max_length=150, blank=True)
    retired = models.BooleanField(default=False)
    retired_by = models.CharField(max_length=150, blank=True)
    retired_at = models.CharField(max_length=40, blank=True)
    retired_reason = models.TextField(blank=True)
    created_by = models.CharField(max_length=150, blank=True, db_index=True)
    created_at = models.CharField(max_length=40, blank=True)
    updated_by = models.CharField(max_length=150, blank=True)
    updated_at = models.CharField(max_length=40, blank=True)
    verified_by = models.CharField(max_length=150, blank=True)
    verified_at = models.CharField(max_length=40, blank=True)
    source_pages = models.JSONField(default=list)
    source_file = models.CharField(max_length=255, blank=True)
    version = models.IntegerField(default=1)  # compare-and-swap counter behind the API's If-Match

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "number"], name="question_unique")]
        indexes = [models.Index(fields=["exam", "status"]), models.Index(fields=["exam", "area_id"])]


class Flag(models.Model):
    exam = models.CharField(max_length=120)
    number = models.IntegerField()
    flag_id = models.CharField(max_length=64)
    kind = models.CharField(max_length=30)
    reason = models.TextField(blank=True)
    user = models.CharField(max_length=100, db_index=True)
    username = models.CharField(max_length=150, blank=True)
    link = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, default="open")
    created_at = models.CharField(max_length=40, blank=True)
    resolved_by = models.CharField(max_length=150, blank=True)
    resolved_at = models.CharField(max_length=40, blank=True)
    note = models.TextField(blank=True)
    retired_question = models.BooleanField(default=False)
    seen_at = models.CharField(max_length=40, blank=True)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "number", "flag_id"], name="flag_unique")]
        indexes = [models.Index(fields=["exam", "status"])]


class Attempt(models.Model):
    exam = models.CharField(max_length=120)
    user = models.CharField(max_length=100)
    attempt_id = models.CharField(max_length=64)
    taken_at = models.CharField(max_length=40, blank=True)
    points = models.IntegerField(default=0)
    max_points = models.IntegerField(default=0)
    questions = models.IntegerField(default=0)
    time_limit = models.IntegerField(default=0)
    time_used = models.IntegerField(default=0)
    finished_by = models.CharField(max_length=30, blank=True)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "user", "attempt_id"], name="attempt_unique")]
        indexes = [models.Index(fields=["user", "exam"])]


class Export(models.Model):
    exam = models.CharField(max_length=120)
    key = models.CharField(max_length=64)
    options = models.JSONField(default=dict)
    status = models.CharField(max_length=20, default="queued")
    source_version = models.CharField(max_length=40, blank=True)
    requested_at = models.CharField(max_length=40, blank=True)
    generated_at = models.CharField(max_length=40, blank=True)
    size = models.BigIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        app_label = "exams"
        constraints = [models.UniqueConstraint(fields=["exam", "key"], name="export_unique")]
