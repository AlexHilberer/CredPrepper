from django.conf import settings
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    class Role(models.TextChoices):
        USER = "user"
        MAINTAINER = "maintainer"
        ADMIN = "admin"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)
    preferences = models.JSONField(default=dict, blank=True)
    entra_oid = models.CharField(max_length=64, unique=True, null=True, blank=True)

    def __str__(self):
        return f"{self.user} ({self.role})"


class Provider(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    website_url = models.URLField(max_length=500, blank=True)
    logo = models.FileField(upload_to="providers/", blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Exam(models.Model):
    provider = models.ForeignKey(Provider, on_delete=models.CASCADE, related_name="exams")
    slug = models.SlugField(max_length=120, unique=True)
    code = models.CharField(max_length=120)
    title = models.CharField(max_length=255)
    is_retired = models.BooleanField(default=False)
    description = models.TextField(blank=True, help_text="Markdown shown on the exam landing page.")
    official_url = models.URLField(max_length=500, blank=True, help_text="The provider's page for this exam.")
    maintainers = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="maintained_exams")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} – {self.title}"


class Area(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="areas")
    name = models.CharField(max_length=255)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "name"]
        constraints = [models.UniqueConstraint(fields=["exam", "name"], name="unique_area_name")]

    def __str__(self):
        return self.name


class ContextPanel(models.Model):
    class Kind(models.TextChoices):
        SCENARIO = "scenario"
        CASE_STUDY = "case_study"

    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="panels")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    ref = models.CharField(max_length=200)
    title = models.CharField(max_length=255)
    html = models.TextField(blank=True)
    markdown = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["exam", "ref"], name="unique_panel_ref")]

    def __str__(self):
        return f"{self.exam.code} {self.ref}"


class Question(models.Model):
    class Type(models.TextChoices):
        MULTIPLE_CHOICE = "multiple_choice"
        DROPDOWN = "dropdown"
        DRAG_DROP = "drag_drop"
        STATEMENTS = "statements"
        ANSWER_REVEAL = "answer_reveal"

    class Status(models.TextChoices):
        VERIFIED = "Verified"
        UNVERIFIED = "Unverified"

    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="questions")
    number = models.PositiveIntegerField()
    type = models.CharField(max_length=20, choices=Type.choices)
    status = models.CharField(max_length=40, choices=Status.choices, default=Status.VERIFIED)
    stem = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    answer_text = models.TextField(blank=True)
    payload = models.JSONField(default=dict)
    flags = models.JSONField(default=dict)
    panel = models.ForeignKey(ContextPanel, null=True, blank=True, on_delete=models.SET_NULL)
    area = models.ForeignKey(Area, null=True, blank=True, on_delete=models.SET_NULL, related_name="questions")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["exam", "number"], name="unique_question_number")]

    def __str__(self):
        return f"{self.exam.code} Q{self.number}"
