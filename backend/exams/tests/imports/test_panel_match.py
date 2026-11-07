from django.test import SimpleTestCase

from exams.core.boilerplate import words
from exams.imports.matching import panel_match
from exams.store.records import Panel

TEXT = (
    "Contoso plans two lakehouses with bronze, silver and gold layers and keeps its source in Azure "
    "Repos. The data engineers need read and write access to every lakehouse while the analysts may "
    "only read the gold layer."
)


def known(*texts):
    return [
        (Panel(exam="e", id=f"p{index}", kind="case_study", ref="r", title=f"Panel {index}"), words(text))
        for index, text in enumerate(texts)
    ]


class PanelMatchTests(SimpleTestCase):
    def test_a_reworded_or_reformatted_text_finds_its_panel(self):
        found = panel_match.find(
            known(
                "Something unrelated about warehouses and nightly replication of orders to a "
                "reporting database elsewhere.",
                TEXT,
            ),
            TEXT.replace("may only read", "may read only").upper(),
        )
        self.assertEqual(found.id, "p1")

    def test_other_text_and_empty_text_find_nothing(self):
        self.assertIsNone(
            panel_match.find(
                known(TEXT),
                "Fabrikam runs a warehouse with forty thousand products and replicates orders "
                "each night to a database in another region.",
            )
        )
        self.assertIsNone(panel_match.find(known(TEXT), ""))
        self.assertIsNone(panel_match.find(known(TEXT), None))

    def test_html_in_the_stored_panel_does_not_matter(self):
        self.assertEqual(panel_match.find(known("<p>" + TEXT.replace(". ", ".</p><p>") + "</p>"), TEXT).id, "p0")
