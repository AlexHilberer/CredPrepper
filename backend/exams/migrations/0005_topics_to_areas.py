from django.db import migrations
from django.db.models import Min


def topics_to_areas(apps, schema_editor):
    Area = apps.get_model("exams", "Area")
    Question = apps.get_model("exams", "Question")
    rows = Question.objects.exclude(topic="").values("exam_id", "topic").annotate(first_number=Min("number")).order_by("exam_id", "first_number")
    positions = {}
    for row in rows:
        position = positions.get(row["exam_id"], 0)
        positions[row["exam_id"]] = position + 1
        area = Area.objects.create(exam_id=row["exam_id"], name=row["topic"], position=position)
        Question.objects.filter(exam_id=row["exam_id"], topic=row["topic"]).update(area=area)


def areas_to_topics(apps, schema_editor):
    Question = apps.get_model("exams", "Question")
    for question in Question.objects.exclude(area=None).select_related("area"):
        question.topic = question.area.name
        question.save(update_fields=["topic"])


class Migration(migrations.Migration):
    dependencies = [("exams", "0004_add_areas_and_submission_fields")]

    operations = [migrations.RunPython(topics_to_areas, areas_to_topics)]
