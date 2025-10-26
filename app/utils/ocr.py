import os
import pytesseract
from PIL import Image

try:
    from pdf2image import convert_from_path  # type: ignore
    PDF2IMAGE_AVAILABLE = True
except Exception:
    PDF2IMAGE_AVAILABLE = False

# Explicit path to tesseract (Windows)
_tess = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(_tess):
    pytesseract.pytesseract.tesseract_cmd = _tess

def extract_text(path):
    """Unified OCR for image/PDF with explicit tesseract path and graceful fallbacks."""
    try:
        ext = os.path.splitext(path)[1].lower()
        if ext == '.pdf':
            if not PDF2IMAGE_AVAILABLE:
                return 'OCR Error: pdf2image not installed'
            pages = convert_from_path(path)
            return '\n'.join(pytesseract.image_to_string(p) for p in pages)
        # Image or other supported raster
        return pytesseract.image_to_string(Image.open(path))
    except Exception as e:
        return f'OCR Error: {e}'
