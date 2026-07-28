import unittest

from reading_pdf_renderer import ReadingPdfRenderer


class ReadingPdfRendererTests(unittest.TestCase):
    def test_configure_mupdf_messages_disables_terminal_noise(self):
        calls = []

        class FakeTools:
            @staticmethod
            def mupdf_display_errors(value):
                calls.append(("errors", value))

            @staticmethod
            def mupdf_display_warnings(value):
                calls.append(("warnings", value))

        class FakeFitz:
            TOOLS = FakeTools()

        ReadingPdfRenderer._configure_mupdf_messages(FakeFitz)

        self.assertEqual(calls, [("errors", False), ("warnings", False)])

    def test_configure_mupdf_messages_is_best_effort(self):
        class FakeTools:
            @staticmethod
            def mupdf_display_errors(value):
                raise RuntimeError("unavailable")

        class FakeFitz:
            TOOLS = FakeTools()

        ReadingPdfRenderer._configure_mupdf_messages(FakeFitz)

    def test_info_exposes_sanitized_pdf_outline(self):
        class FakeDocument:
            page_count = 20

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            @staticmethod
            def get_toc(simple=True):
                return [
                    [1, "  Preface\n", 1],
                    [1, "Chapter 1", 5],
                    [2, "Section 1.1", 7],
                    [2, "", 8],
                    [1, "Outside", 99],
                ]

        class FakeFitz:
            @staticmethod
            def open(_path):
                return FakeDocument()

        renderer = ReadingPdfRenderer()
        renderer._fitz = FakeFitz()
        renderer._checked = True

        info = renderer.info("book.pdf")

        self.assertEqual(info["page_count"], 20)
        self.assertEqual(
            info["outline"],
            [
                {"order": 1, "level": 1, "title": "Preface", "page": 1},
                {"order": 2, "level": 1, "title": "Chapter 1", "page": 5},
                {"order": 3, "level": 2, "title": "Section 1.1", "page": 7},
            ],
        )

    def test_section_at_page_uses_nearest_shallow_bookmark(self):
        outline = [
            {"order": 1, "level": 1, "title": "Preface", "page": 1},
            {"order": 2, "level": 1, "title": "Chapter 1", "page": 5},
            {"order": 3, "level": 2, "title": "Section 1.1", "page": 7},
            {"order": 4, "level": 3, "title": "Example", "page": 7},
            {"order": 5, "level": 1, "title": "Chapter 2", "page": 12},
        ]

        self.assertEqual(
            ReadingPdfRenderer.section_at_page(outline, 7)["title"],
            "Section 1.1",
        )
        self.assertEqual(
            ReadingPdfRenderer.section_at_page(outline, 11)["title"],
            "Section 1.1",
        )
        self.assertEqual(
            ReadingPdfRenderer.section_at_page(outline, 12)["title"],
            "Chapter 2",
        )

    def test_extract_text_range_keeps_first_and_latest_pages_with_hard_caps(self):
        class FakePage:
            def __init__(self, page_number):
                self.page_number = page_number

            def get_text(self, _kind, sort=True):
                return f"Text from page {self.page_number}."

        class FakeDocument:
            page_count = 10

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            @staticmethod
            def load_page(index):
                return FakePage(index + 1)

        class FakeFitz:
            @staticmethod
            def open(_path):
                return FakeDocument()

        renderer = ReadingPdfRenderer()
        renderer._fitz = FakeFitz()
        renderer._checked = True

        excerpt = renderer.extract_text_range(
            "book.pdf",
            1,
            10,
            max_chars=1000,
            max_pages=3,
        )

        self.assertEqual(excerpt["included_pages"], [1, 9, 10])
        self.assertTrue(excerpt["truncated"])
        self.assertIn("[PDF page 1]", excerpt["text"])
        self.assertIn("[PDF page 10]", excerpt["text"])
        self.assertNotIn("[PDF page 2]", excerpt["text"])


if __name__ == "__main__":
    unittest.main()
