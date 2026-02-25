from pathlib import Path
import fitz  # PyMuPDF


def get_page_info(path: Path) -> dict:
    """Return page count and per-page dimensions in PDF points."""
    doc = fitz.open(str(path))
    pages = []
    for page in doc:
        rect = page.rect
        pages.append({
            "width": round(rect.width, 2),
            "height": round(rect.height, 2),
        })
    doc.close()
    return {"page_count": len(pages), "pages": pages}


def render_page(path: Path, page_num: int, dpi: int = 150) -> bytes:
    """Render a single 0-indexed page to PNG bytes at the given DPI."""
    doc = fitz.open(str(path))
    if page_num < 0 or page_num >= len(doc):
        doc.close()
        raise ValueError(f"Page {page_num} out of range (0..{len(doc) - 1})")
    page = doc[page_num]
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    png_bytes = pix.tobytes("png")
    doc.close()
    return png_bytes
