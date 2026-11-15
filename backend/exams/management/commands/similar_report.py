from django.core.management.base import BaseCommand, CommandError

from exams.ai import embeddings
from exams.store import embeddings as store
from exams.store import questions


class Command(BaseCommand):
    help = "Print the most similar question pairs of an exam to calibrate the threshold (read-only)"

    def add_arguments(self, parser):
        parser.add_argument("--exam", required=True)
        parser.add_argument("--top", type=int, default=20)

    def handle(self, exam, top=20, **options):
        vectors = store.load_exam_vectors(exam)
        shown = {row["number"] for row in questions.scan(exam, retired="show")}
        numbers = sorted(number for number in vectors if number in shown)
        if not numbers:
            raise CommandError(f"{exam} has no stored vectors; run embed_questions first.")
        pairs = sorted(
            (
                (embeddings.dot(vectors[first][0], vectors[second][0]), first, second)
                for index, first in enumerate(numbers)
                for second in numbers[index + 1 :]
            ),
            reverse=True,
        )[:top]
        stems = {
            number: question.stem
            for (_, number), question in questions.fetch(
                (exam, number) for pair in pairs for number in pair[1:]
            ).items()
        }
        for score, first, second in pairs:
            self.stdout.write(
                f"{score:.4f}  #{first}  #{second}  "
                f"{' '.join(stems.get(first, '').split())[:70]!r}  |  {' '.join(stems.get(second, '').split())[:70]!r}"
            )
