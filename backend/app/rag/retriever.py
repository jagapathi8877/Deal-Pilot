import json
from functools import lru_cache

from app.config import ROOT


@lru_cache
def encoder():
    import torch

    torch.set_num_threads(min(torch.get_num_threads(), 4))
    from sentence_transformers import SentenceTransformer

    cfg = json.loads((ROOT / "SETUP/embedding-model.json").read_text())
    base = ROOT / "work/model-cache/models--intfloat--multilingual-e5-small/snapshots" / cfg["revision"]
    return SentenceTransformer(str(base), device="cpu", local_files_only=True), cfg["revision"]


def vector(text, kind):
    model, revision = encoder()
    v = model.encode([kind + ": " + text], normalize_embeddings=True)[0]
    if len(v) != 384:
        raise ValueError("Unexpected E5 dimension")
    return str(v.tolist()), revision


def index_pages(db, b, doc, pages, language):
    model, _ = encoder()
    position = 0
    # Reindex the reviewed revision atomically.
    db.execute("delete from dealpilot.document_chunks where business_id=%s and document_id=%s", (b, doc))
    for page, body in enumerate(pages, 1):
        tokens = model.tokenizer.encode(body, add_special_tokens=False)
        for start in range(0, len(tokens), 310):
            chunk = model.tokenizer.decode(tokens[start : start + 350], skip_special_tokens=True)
            embedding, rev = vector(chunk, "passage")
            position += 1
            db.execute(
                "insert into dealpilot.document_chunks values(%s,%s,%s,%s,%s,%s,%s,%s::extensions.vector)",
                (b, doc, position, page, language, chunk, rev, embedding),
            )
    return position


def retrieve(db, ctx, text):
    embedding, rev = vector(text, "query")
    return db.execute(
        """
    select d.title,c.page,c.body,1-(c.embedding <=> %s::vector) as score from document_chunks c
    join documents d on (d.business_id,d.id)=(c.business_id,c.document_id)
    where d.business_id=%s and d.approved and (d.audience='customer' or %s) and c.model_revision=%s
    and not exists(select from documents newer where newer.business_id=d.business_id and newer.code=d.code and newer.revision>d.revision)
    and 1-(c.embedding <=> %s::vector)>=0.77 order by score desc limit 3
    """,
        (embedding, ctx.business, ctx.role in ("owner", "staff"), rev, embedding),
    ).fetchall()
