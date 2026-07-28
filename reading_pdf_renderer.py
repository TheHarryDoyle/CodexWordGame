class ReadingPdfRenderer:
    """Optional PyMuPDF-backed renderer for page-aware in-Hub PDF reading."""

    MAX_OUTLINE_ITEMS = 500
    MAX_OUTLINE_TITLE_CHARS = 180
    MAX_EXCERPT_CHARS = 4800
    MAX_EXCERPT_PAGES = 6

    def __init__(self):
        self._fitz = None
        self._import_error = ""
        self._checked = False

    def _module(self):
        if not self._checked:
            self._checked = True
            try:
                import fitz  # PyMuPDF
            except Exception as exc:
                self._import_error = str(exc)
                self._fitz = None
            else:
                self._configure_mupdf_messages(fitz)
                self._fitz = fitz
                self._import_error = ""
        return self._fitz

    @staticmethod
    def _configure_mupdf_messages(fitz):
        tools = getattr(fitz, "TOOLS", None)
        if tools is None:
            return
        for name in ("mupdf_display_errors", "mupdf_display_warnings"):
            display = getattr(tools, name, None)
            if callable(display):
                try:
                    display(False)
                except Exception:
                    pass

    def available(self):
        return self._module() is not None

    def availability_message(self):
        if self.available():
            return "Page-aware PDF renderer is available."
        detail = f" ({self._import_error})" if self._import_error else ""
        return f"Install PyMuPDF to enable page-aware in-Hub reading{detail}."

    def info(self, path):
        fitz = self._module()
        if fitz is None:
            return {
                "renderer_available": False,
                "page_count": 0,
                "outline": [],
                "message": self.availability_message(),
            }
        with fitz.open(path) as document:
            page_count = int(document.page_count)
            return {
                "renderer_available": True,
                "page_count": page_count,
                "outline": self._outline(document, page_count),
                "message": "Page-aware PDF reader ready.",
            }

    @classmethod
    def _outline(cls, document, page_count):
        try:
            raw_outline = document.get_toc(simple=True)
        except Exception:
            return []
        outline = []
        for row in raw_outline:
            if not isinstance(row, (list, tuple)) or len(row) < 3:
                continue
            try:
                level = max(1, min(12, int(row[0])))
                page = int(row[2])
            except (TypeError, ValueError):
                continue
            title = " ".join(str(row[1] or "").split())[: cls.MAX_OUTLINE_TITLE_CHARS]
            if not title or page < 1 or page > page_count:
                continue
            outline.append(
                {
                    "order": len(outline) + 1,
                    "level": level,
                    "title": title,
                    "page": page,
                }
            )
            if len(outline) >= cls.MAX_OUTLINE_ITEMS:
                break
        return outline

    @staticmethod
    def section_at_page(outline, page_number):
        try:
            page_number = max(1, int(page_number))
        except (TypeError, ValueError):
            return {}
        selected = {}
        for entry in outline or []:
            try:
                entry_page = int(entry.get("page", 0))
                entry_level = int(entry.get("level", 1))
            except (AttributeError, TypeError, ValueError):
                continue
            if entry_page < 1 or entry_page > page_number:
                continue
            if not selected or entry_page > int(selected.get("page", 0)):
                selected = dict(entry)
                continue
            if entry_page == int(selected.get("page", 0)) and entry_level <= int(
                selected.get("level", 1)
            ):
                selected = dict(entry)
        return selected

    def render_page_png(self, path, page_number, zoom=1.65):
        fitz = self._module()
        if fitz is None:
            raise RuntimeError(self.availability_message())
        page_number = int(page_number)
        with fitz.open(path) as document:
            if page_number < 1 or page_number > document.page_count:
                raise ValueError("PDF page is out of range.")
            page = document.load_page(page_number - 1)
            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(float(zoom), float(zoom)),
                alpha=False,
            )
            return pixmap.tobytes("png")

    def extract_text_range(
        self,
        path,
        start_page,
        end_page,
        max_chars=MAX_EXCERPT_CHARS,
        max_pages=MAX_EXCERPT_PAGES,
    ):
        """Return a bounded excerpt from the pages linked to one reading session."""
        fitz = self._module()
        if fitz is None:
            raise RuntimeError(self.availability_message())
        max_chars = max(500, min(int(max_chars), self.MAX_EXCERPT_CHARS))
        max_pages = max(1, min(int(max_pages), self.MAX_EXCERPT_PAGES))
        with fitz.open(path) as document:
            page_count = int(document.page_count)
            if page_count < 1:
                return {
                    "text": "",
                    "included_pages": [],
                    "start_page": 0,
                    "end_page": 0,
                    "truncated": False,
                }
            try:
                start_page = int(start_page)
            except (TypeError, ValueError):
                start_page = int(end_page or 1)
            try:
                end_page = int(end_page)
            except (TypeError, ValueError):
                end_page = start_page
            start_page = max(1, min(start_page, page_count))
            end_page = max(1, min(end_page, page_count))
            if start_page > end_page:
                start_page, end_page = end_page, start_page

            page_numbers = list(range(start_page, end_page + 1))
            truncated = len(page_numbers) > max_pages
            if truncated:
                if max_pages == 1:
                    page_numbers = [end_page]
                else:
                    page_numbers = [start_page, *range(end_page - max_pages + 2, end_page + 1)]

            chunks = []
            included_pages = []
            for page_number in page_numbers:
                try:
                    page = document.load_page(page_number - 1)
                    try:
                        page_text = page.get_text("text", sort=True)
                    except TypeError:
                        page_text = page.get_text("text")
                except Exception:
                    continue
                page_text = str(page_text or "").strip()
                if not page_text:
                    continue
                chunk = f"[PDF page {page_number}]\n{page_text}"
                separator = "\n\n" if chunks else ""
                remaining = max_chars - len("".join(chunks)) - len(separator)
                if remaining <= 0:
                    truncated = True
                    break
                if len(chunk) > remaining:
                    chunk = chunk[:remaining].rstrip()
                    truncated = True
                chunks.extend([separator, chunk])
                included_pages.append(page_number)
                if len(chunk) >= remaining:
                    break
            return {
                "text": "".join(chunks).strip(),
                "included_pages": included_pages,
                "start_page": start_page,
                "end_page": end_page,
                "truncated": truncated,
            }
