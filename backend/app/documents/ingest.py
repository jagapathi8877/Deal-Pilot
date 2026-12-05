from io import BytesIO

from pypdf import PdfReader


def pages(content):
    if len(content) > 20 * 1024**2:
        raise ValueError("PDF exceeds the document size limit")
    reader = PdfReader(BytesIO(content))
    if reader.is_encrypted or len(reader.pages) > 60:
        raise ValueError("Unsupported PDF")
    result = []
    for n, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        ocr = not text.strip()
        if ocr:
            import pytesseract
            from pdf2image import convert_from_bytes

            image = convert_from_bytes(content, first_page=n, last_page=n, dpi=180, timeout=20)[0]
            text = pytesseract.image_to_string(image, lang="eng+tel", timeout=20)
        result.append({"page": n, "body": text, "requires_review": True, "ocr": ocr})
    return result
