"""Run in the PDF stack container with evidence mounted at /evidence."""

import sys
from pathlib import Path
from io import BytesIO
from pypdf import PdfReader
from app.documents.quotation import pdf
from app.documents.ingest import pages

q = {
    "reference": "GE-2027-001",
    "version": 1,
    "valid_until": "2027-02-10 18:00 IST",
    "public_snapshot": {
        "synthetic": True,
        "status": "Proposed",
        "venue": "Morampudi Convention Hall",
        "date": "2027-02-14",
        "guests": 500,
        "selling_paise": 45000000,
        "services": [
            "Traditional Andhra vegetarian meals",
            "Traditional floral decoration",
            "Photography and videography",
            "Additional arrangements",
        ],
        "terms": {
            "exclusions": "Services outside the stated package",
            "taxes": "Pending final tax confirmation",
            "payment": "Advance subject to agreed terms",
            "cancellation": "Subject to final contract",
        },
    },
}
out = pdf(q)
path = Path(sys.argv[1])
path.write_bytes(out)
r = PdfReader(BytesIO(out))
text = " ".join(p.extract_text() for p in r.pages)
assert (
    "4,50,000" in text
    and "GE-2027-001" in text
    and "3,50,000" not in text
    and "22.22" not in text
    and "వివాహ" in text
)
assert pages(out)[0]["ocr"] is False
print(
    "PASS: searchable Telugu and English quotation, correct customer allocations, no internal cost; pages:",
    len(r.pages),
)
