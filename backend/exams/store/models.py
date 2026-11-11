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
