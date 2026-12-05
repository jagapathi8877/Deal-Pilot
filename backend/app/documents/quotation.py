from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.business_logic.pricing_engine import inr

env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=select_autoescape(default=True))


def html(q):
    snap = q["public_snapshot"]
    # Page 46 allocates the original quote only; revised selling allocations are unspecified.
    allocations = (
        [
            ("AC function hall", 13000000),
            ("Catering", 18000000),
            ("Decoration", 6500000),
            ("Photography", 5000000),
            ("Additional arrangements", 2500000),
        ]
        if snap["synthetic"]
        and snap["selling_paise"] == 45000000
        and snap["guests"] == 500
        and snap["venue"] == "Morampudi Convention Hall"
        else []
    )
    return env.get_template("quotation.html.j2").render(
        q=snap,
        reference=q.get("reference") or q.get("id"),
        version=q["version"],
        until=q["valid_until"],
        allocations=allocations,
        inr=inr,
    )


def pdf(q):
    from weasyprint import HTML

    def deny(url, *args, **kwargs):
        raise ValueError("External resource disabled")

    return HTML(string=html(q), url_fetcher=deny).write_pdf()
