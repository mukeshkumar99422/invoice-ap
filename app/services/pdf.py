import pymupdf


def extract_text(pdf_bytes: bytes, max_pages: int = 5) -> str:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        parts = [doc[i].get_text() for i in range(min(len(doc), max_pages))]
    return "\n".join(parts).strip()


def render_pages(pdf_bytes: bytes, max_pages: int, dpi: int = 130) -> list[bytes]:
    images: list[bytes] = []
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        for i in range(min(len(doc), max_pages)):
            images.append(doc[i].get_pixmap(dpi=dpi).tobytes("png"))
    return images
