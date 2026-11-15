def count_by(rows, key):
    counts = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return counts


def has_duplicates(names):
    """Whether two names are the same ignoring case."""
    return len({name.lower() for name in names}) != len(names)
