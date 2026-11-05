from collections import Counter

from django.core.management.base import BaseCommand

from exams.store import exports as export_store


class Command(BaseCommand):
    help = "Print how many PDF exports are in each state and why the failed ones failed (read-only)"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=15, help="How many different failure reasons to show")

    def handle(self, limit=15, **options):
        records = export_store.all_exports().values()
        self.stdout.write(
            "States: "
            + ", ".join(
                f"{state} {count}" for state, count in sorted(Counter(record.status for record in records).items())
            )
        )
        reasons = Counter()
        examples = {}
        for record in records:
            if record.status == "failed":
                reason = record.error.strip().splitlines()[0][:160] if record.error.strip() else "(no message)"
                reasons[reason] += 1
                examples.setdefault(reason, f"{record.exam}/{record.key}")
        for reason, count in reasons.most_common(limit):
            self.stdout.write(f"{count:4d}  {reason}  e.g. {examples[reason]}")
