from collections import Counter

from django.core.management.base import BaseCommand

from exams.store import checks


class Command(BaseCommand):
    help = "Summarise the stored verifier checks of an exam: verdicts, time per question and the answer differences"

    def add_arguments(self, parser):
        parser.add_argument("exam", help="Exam slug")

    def handle(self, exam, **options):
        found = checks.list_checks(exam)
        verdicts = Counter(check.verdict for check in found)
        seconds = sum(check.seconds for check in found) / len(found) if found else 0.0
        self.stdout.write(
            f"{exam}: checked {len(found)}, " + ", ".join(f"{name} {count}" for name, count in sorted(verdicts.items()))
        )
        self.stdout.write(f"average {seconds:.1f} s per question")
        for check in found:
            if check.verdict in ("answer_differs", "outdated"):
                links = ", ".join(source["url"] for source in check.sources[:2])
                self.stdout.write(f"  #{check.number} {check.verdict}: {check.proposed_answer[:80]} ({links})")
