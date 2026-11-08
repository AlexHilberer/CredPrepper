# Documentation

Every folder with code has its own README. This page is the map, and the rules for writing one.

## How to write a folder README

Write for a person who has never seen the repository and has no other notes. Check every statement against the code before writing it. Sections, in this order (leave out those that do not apply):

1. `## Purpose`: what the folder is for and who uses it, in one paragraph.
2. `## Where it fits`: its layer, what it may import and what imports it.
3. `## Files`: a table `| File | What it does |` with one row for every source file in the folder. The first column holds the bare file name; a sub-folder without its own README is listed with a trailing slash (`data/`). `docs/check_readmes.py` fails when a file is missing from the table or a listed name does not exist.
4. `## How it works`: the main flows and rules; a Mermaid diagram only where a flow is hard to follow in words.
5. `## Interfaces`: endpoints, tables, blob containers, queue messages, settings and environment variables the folder owns.
6. `## Tests`: where they are and the command that runs them.
7. `## Gotchas`: pitfalls and failed attempts that belong to this folder.

Keep it to 40 to 150 lines, in plain sentence-case English. Do not put a README in a folder whose files the code scans (`backend/exams/ai/prompts`, the data folders); describe such a folder in its parent's README.

Check the READMEs after changing files: `python3 docs/check_readmes.py`.

## Index

(filled in at the end)
