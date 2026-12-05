import sys
from env_support import ROOT, settings

sys.path.insert(0, str(ROOT / "backend"))
from app.rag.retriever import index_pages
import psycopg

with psycopg.connect(settings()["DATABASE_URL"]) as db:
    b, doc = db.execute(
        "select d.business_id,d.id from dealpilot.documents d join dealpilot.businesses b on b.id=d.business_id where b.code='GODAVARI_EVENTS' and b.synthetic and d.synthetic and d.code='RJM_V001-BROCHURE' and approved"
    ).fetchone()
    print(
        "Indexed",
        index_pages(
            db,
            b,
            doc,
            [
                "Morampudi Convention Hall permits outside catering, includes six guest rooms and has parking capacity for 80 vehicles. This approved synthetic venue profile is from section 16.2."
            ],
            "en",
        ),
        "page chunks",
    )
