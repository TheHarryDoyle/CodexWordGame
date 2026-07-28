import importlib.util
import unittest
from datetime import date
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "import_khan_progress.py"
SPEC = importlib.util.spec_from_file_location("khan_progress_import", SCRIPT_PATH)
khan_progress_import = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(khan_progress_import)


class KhanProgressImportTests(unittest.TestCase):
    def test_normalizes_current_khan_progress_table_rows(self):
        rows = khan_progress_import.normalize_dom_rows(
            [
                {
                    "cells": [
                        "Graphs of exponential functions\nAlgebra 2",
                        "Jun 26, 2026 at 6:54 PM",
                        "Proficient",
                        "",
                        "4/4",
                        "27",
                    ]
                }
            ]
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["local_date"], "2026-06-26")
        self.assertEqual(rows[0]["minutes"], 27)
        self.assertEqual(rows[0]["course"], "Algebra 2")
        self.assertEqual(rows[0]["activity"], "Graphs of exponential functions")

    def test_import_text_filters_target_date_and_zero_minutes(self):
        rows = khan_progress_import.normalize_dom_rows(
            [
                {
                    "cells": [
                        "Graphs of exponential functions\nAlgebra 2",
                        "Jun 26, 2026 at 6:54 PM",
                        "Proficient",
                        "",
                        "4/4",
                        "27",
                    ]
                },
                {
                    "cells": [
                        "Graphing exponential functions\nAlgebra 2",
                        "Jun 26, 2026 at 7:26 PM",
                        "\u2013",
                        "",
                        "\u2013",
                        "0",
                    ]
                },
                {
                    "cells": [
                        "Unit circle introduction\nTrigonometry",
                        "Jun 25, 2026 at 8:00 PM",
                        "",
                        "",
                        "",
                        "15",
                    ]
                },
            ]
        )
        text = khan_progress_import.import_text_for_date(rows, date(2026, 6, 26))
        self.assertEqual(
            text,
            "2026-06-26 | 27 min | Algebra 2 | Graphs of exponential functions (Proficient, 4/4)",
        )

    def test_parse_khan_date_supports_progress_timestamp(self):
        self.assertEqual(
            khan_progress_import.parse_khan_date("Jun 26, 2026 at 6:54 PM"),
            date(2026, 6, 26),
        )


if __name__ == "__main__":
    unittest.main()
