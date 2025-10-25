import pytesseract
from PIL import Image
import os

def extract_text_from_image(image_path):
    try:
        text = pytesseract.image_to_string(Image.open(image_path))
        return text
    except Exception as e:
        return f"OCR Error: {e}"

def extract_text_from_pdf(pdf_path):
    # Placeholder: implement PDF to image conversion if needed
    return "PDF OCR not implemented yet"
