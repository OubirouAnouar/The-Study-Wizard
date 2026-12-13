import pymupdf
import pytest


@pytest.fixture
def pdf():
    def make(*pages):
        with pymupdf.open() as doc:
            for text in pages:
                page = doc.new_page()
                page.insert_textbox(page.rect + (36, 36, -36, -36), text, fontsize=10)
            return doc.tobytes()
    return make
