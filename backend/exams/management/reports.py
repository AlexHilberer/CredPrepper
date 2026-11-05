def report_counts(command, label, counts):
    command.stdout.write(
        command.style.SUCCESS(
            f"{label}: {counts['changed']} changed, {counts['unchanged']} already up to date, {counts['skipped']} skipped"
        )
    )
