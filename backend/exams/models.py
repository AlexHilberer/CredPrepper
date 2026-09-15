from django.db import models


class Provider(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=100)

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
    question_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} – {self.title}"


class ContextPanel(models.Model):
    class Kind(models.TextChoices):
        SCENARIO = "scenario"
        CASE_STUDY = "case_study"

    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name="panels")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    ref = models.CharField(max_length=200)
    title = models.CharField(max_length=255)
    html = models.TextField()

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
    topic = models.CharField(max_length=255, blank=True)
    stem = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    answer_text = models.TextField(blank=True)
    payload = models.JSONField(default=dict)
    flags = models.JSONField(default=dict)
    panel = models.ForeignKey(ContextPanel, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["exam", "number"], name="unique_question_number")]

    def __str__(self):
        return f"{self.exam.code} Q{self.number}"
