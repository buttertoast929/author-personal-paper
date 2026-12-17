"""Verified reference list used by generated papers and BibTeX export."""

from __future__ import annotations

import html
from dataclasses import dataclass


@dataclass(frozen=True)
class Reference:
    key: str
    authors_apa: str
    authors_bibtex: str
    year: int
    title: str
    kind: str  # article | book | techreport
    journal: str | None = None
    volume: str | None = None
    issue: str | None = None
    pages: str | None = None
    publisher: str | None = None
    doi: str | None = None
    url: str | None = None


REFERENCES: tuple[Reference, ...] = (
    Reference(
        key="anderson2001new",
        authors_apa="Anderson, M. J.",
        authors_bibtex="Anderson, Marti J.",
        year=2001,
        title="A new method for non-parametric multivariate analysis of variance",
        kind="article",
        journal="Austral Ecology",
        volume="26",
        issue="1",
        pages="32–46",
        doi="10.1111/j.1442-9993.2001.01070.pp.x",
    ),
    Reference(
        key="argamon2007mining",
        authors_apa="Argamon, S., Koppel, M., Pennebaker, J. W., & Schler, J.",
        authors_bibtex="Argamon, Shlomo and Koppel, Moshe and Pennebaker, James W. and Schler, Jonathan",
        year=2007,
        title="Mining the blogosphere: Age, gender and the varieties of self-expression",
        kind="article",
        journal="First Monday",
        volume="12",
        issue="9",
        doi="10.5210/fm.v12i9.2003",
    ),
    Reference(
        key="boyd2015shakespeare",
        authors_apa="Boyd, R. L., & Pennebaker, J. W.",
        authors_bibtex="Boyd, Ryan L. and Pennebaker, James W.",
        year=2015,
        title=(
            "Did Shakespeare write Double Falsehood? Identifying individuals by "
            "creating psychological signatures with text analysis"
        ),
        kind="article",
        journal="Psychological Science",
        volume="26",
        issue="5",
        pages="570–582",
        doi="10.1177/0956797614566658",
    ),
    Reference(
        key="boyd2022liwc22",
        authors_apa="Boyd, R. L., Ashokkumar, A., Seraj, S., & Pennebaker, J. W.",
        authors_bibtex="Boyd, Ryan L. and Ashokkumar, Ashwini and Seraj, Sarah and Pennebaker, James W.",
        year=2022,
        title="The development and psychometric properties of LIWC-22",
        kind="techreport",
        publisher="University of Texas at Austin",
        url=(
            "https://www.liwc.app/static/documents/"
            "LIWC-22%20Manual%20-%20Development%20and%20Psychometrics.pdf"
        ),
    ),
    Reference(
        key="burrows2002delta",
        authors_apa="Burrows, J. F.",
        authors_bibtex="Burrows, John F.",
        year=2002,
        title="'Delta': A measure of stylistic difference and a guide to likely authorship",
        kind="article",
        journal="Literary and Linguistic Computing",
        volume="17",
        issue="3",
        pages="267–287",
        doi="10.1093/llc/17.3.267",
    ),
    Reference(
        key="goldberg1990alternative",
        authors_apa="Goldberg, L. R.",
        authors_bibtex="Goldberg, Lewis R.",
        year=1990,
        title="An alternative 'description of personality': The Big-Five factor structure",
        kind="article",
        journal="Journal of Personality and Social Psychology",
        volume="59",
        issue="6",
        pages="1216–1229",
        doi="10.1037/0022-3514.59.6.1216",
    ),
    Reference(
        key="koppel2009computational",
        authors_apa="Koppel, M., Schler, J., & Argamon, S.",
        authors_bibtex="Koppel, Moshe and Schler, Jonathan and Argamon, Shlomo",
        year=2009,
        title="Computational methods in authorship attribution",
        kind="article",
        journal="Journal of the American Society for Information Science and Technology",
        volume="60",
        issue="1",
        pages="9–26",
        doi="10.1002/asi.20961",
    ),
    Reference(
        key="kosinski2013private",
        authors_apa="Kosinski, M., Stillwell, D., & Graepel, T.",
        authors_bibtex="Kosinski, Michal and Stillwell, David and Graepel, Thore",
        year=2013,
        title=(
            "Private traits and attributes are predictable from digital records of "
            "human behavior"
        ),
        kind="article",
        journal="Proceedings of the National Academy of Sciences",
        volume="110",
        issue="15",
        pages="5802–5805",
        doi="10.1073/pnas.1218772110",
    ),
    Reference(
        key="mccrae1987validation",
        authors_apa="McCrae, R. R., & Costa, P. T., Jr.",
        authors_bibtex="McCrae, Robert R. and Costa, Jr, Paul T.",
        year=1987,
        title=(
            "Validation of the five-factor model of personality across instruments "
            "and observers"
        ),
        kind="article",
        journal="Journal of Personality and Social Psychology",
        volume="52",
        issue="1",
        pages="81–90",
        doi="10.1037/0022-3514.52.1.81",
    ),
    Reference(
        key="monroe2008fightin",
        authors_apa="Monroe, B. L., Colaresi, M. P., & Quinn, K. M.",
        authors_bibtex="Monroe, Burt L. and Colaresi, Michael P. and Quinn, Kevin M.",
        year=2008,
        title=(
            "Fightin' words: Lexical feature selection and evaluation for identifying "
            "the content of political conflict"
        ),
        kind="article",
        journal="Political Analysis",
        volume="16",
        issue="4",
        pages="372–403",
        doi="10.1093/pan/mpn018",
    ),
    Reference(
        key="mosteller1964inference",
        authors_apa="Mosteller, F., & Wallace, D. L.",
        authors_bibtex="Mosteller, Frederick and Wallace, David L.",
        year=1964,
        title="Inference and disputed authorship: The Federalist",
        kind="book",
        publisher="Addison-Wesley",
    ),
    Reference(
        key="park2015automatic",
        authors_apa=(
            "Park, G., Schwartz, H. A., Eichstaedt, J. C., Kern, M. L., Kosinski, M., "
            "Stillwell, D. J., Ungar, L. H., & Seligman, M. E. P."
        ),
        authors_bibtex=(
            "Park, Gregory and Schwartz, H. Andrew and Eichstaedt, Johannes C. and "
            "Kern, Margaret L. and Kosinski, Michal and Stillwell, David J. and "
            "Ungar, Lyle H. and Seligman, Martin E. P."
        ),
        year=2015,
        title="Automatic personality assessment through social media language",
        kind="article",
        journal="Journal of Personality and Social Psychology",
        volume="108",
        issue="6",
        pages="934–952",
        doi="10.1037/pspp0000020",
    ),
    Reference(
        key="pennebaker1999linguistic",
        authors_apa="Pennebaker, J. W., & King, L. A.",
        authors_bibtex="Pennebaker, James W. and King, Laura A.",
        year=1999,
        title="Linguistic styles: Language use as an individual difference",
        kind="article",
        journal="Journal of Personality and Social Psychology",
        volume="77",
        issue="6",
        pages="1296–1312",
        doi="10.1037/0022-3514.77.6.1296",
    ),
    Reference(
        key="pennebaker2003psychological",
        authors_apa="Pennebaker, J. W., Mehl, M. R., & Niederhoffer, K. G.",
        authors_bibtex="Pennebaker, James W. and Mehl, Matthias R. and Niederhoffer, Kate G.",
        year=2003,
        title="Psychological aspects of natural language use: Our words, our selves",
        kind="article",
        journal="Annual Review of Psychology",
        volume="54",
        pages="547–577",
        doi="10.1146/annurev.psych.54.101601.145041",
    ),
    Reference(
        key="schwartz2013personality",
        authors_apa=(
            "Schwartz, H. A., Eichstaedt, J. C., Kern, M. L., Dziurzynski, L., "
            "Ramones, S. M., Agrawal, M., Shah, A., Kosinski, M., Stillwell, D., "
            "Seligman, M. E. P., & Ungar, L. H."
        ),
        authors_bibtex=(
            "Schwartz, H. Andrew and Eichstaedt, Johannes C. and Kern, Margaret L. and "
            "Dziurzynski, Lukasz and Ramones, Stephanie M. and Agrawal, Megha and "
            "Shah, Achal and Kosinski, Michal and Stillwell, David and "
            "Seligman, Martin E. P. and Ungar, Lyle H."
        ),
        year=2013,
        title=(
            "Personality, gender, and age in the language of social media: The "
            "open-vocabulary approach"
        ),
        kind="article",
        journal="PLoS ONE",
        volume="8",
        issue="9",
        pages="e73791",
        doi="10.1371/journal.pone.0073791",
    ),
    Reference(
        key="stamatatos2009survey",
        authors_apa="Stamatatos, E.",
        authors_bibtex="Stamatatos, Efstathios",
        year=2009,
        title="A survey of modern authorship attribution methods",
        kind="article",
        journal="Journal of the American Society for Information Science and Technology",
        volume="60",
        issue="3",
        pages="538–556",
        doi="10.1002/asi.21001",
    ),
    Reference(
        key="tausczik2010psychological",
        authors_apa="Tausczik, Y. R., & Pennebaker, J. W.",
        authors_bibtex="Tausczik, Yla R. and Pennebaker, James W.",
        year=2010,
        title=(
            "The psychological meaning of words: LIWC and computerized text "
            "analysis methods"
        ),
        kind="article",
        journal="Journal of Language and Social Psychology",
        volume="29",
        issue="1",
        pages="24–54",
        doi="10.1177/0261927X09351676",
    ),
    Reference(
        key="youyou2015computer",
        authors_apa="Youyou, W., Kosinski, M., & Stillwell, D.",
        authors_bibtex="Youyou, Wu and Kosinski, Michal and Stillwell, David",
        year=2015,
        title=(
            "Computer-based personality judgments are more accurate than those made "
            "by humans"
        ),
        kind="article",
        journal="Proceedings of the National Academy of Sciences",
        volume="112",
        issue="4",
        pages="1036–1040",
        doi="10.1073/pnas.1418680112",
    ),
)

REFERENCE_BY_KEY: dict[str, Reference] = {ref.key: ref for ref in REFERENCES}


def _doi_url(ref: Reference) -> str | None:
    if ref.doi:
        return f"https://doi.org/{ref.doi}"
    return ref.url


def format_reference_md(ref: Reference) -> str:
    """Format one reference in APA-like style with Markdown italics/links."""

    parts = f"{ref.authors_apa} ({ref.year}). {ref.title}."
    if ref.kind == "article":
        journal = f"*{ref.journal}*"
        if ref.volume:
            journal += f", *{ref.volume}*"
        if ref.issue:
            journal += f"({ref.issue})"
        if ref.pages:
            journal += f", {ref.pages}"
        parts = f"{ref.authors_apa} ({ref.year}). {ref.title}. {journal}."
    elif ref.kind == "book":
        parts = f"{ref.authors_apa} ({ref.year}). *{ref.title}*. {ref.publisher}."
    elif ref.kind == "techreport":
        parts = (
            f"{ref.authors_apa} ({ref.year}). *{ref.title}* [Technical report]. "
            f"{ref.publisher}."
        )
    url = _doi_url(ref)
    if url:
        parts += f" {url}"
    return parts


def format_reference_html(ref: Reference) -> str:
    title = html.escape(ref.title)
    authors = html.escape(ref.authors_apa)
    url = _doi_url(ref)
    link = (
        f'<a href="{html.escape(url, quote=True)}">{html.escape(url)}</a>' if url else ""
    )
    if ref.kind == "article":
        journal = f"<em>{html.escape(ref.journal or '')}</em>"
        volume = f", <em>{html.escape(ref.volume)}</em>" if ref.volume else ""
        issue = f"({html.escape(ref.issue)})" if ref.issue else ""
        pages = f", {html.escape(ref.pages)}" if ref.pages else ""
        body = f"{journal}{volume}{issue}{pages}."
        return f"{authors} ({ref.year}). {title}. {body}{' ' + link if link else ''}"
    if ref.kind == "book":
        return (
            f"{authors} ({ref.year}). <em>{title}</em>. "
            f"{html.escape(ref.publisher or '')}.{' ' + link if link else ''}"
        )
    if ref.kind == "techreport":
        return (
            f"{authors} ({ref.year}). <em>{title}</em> [Technical report]. "
            f"{html.escape(ref.publisher or '')}.{' ' + link if link else ''}"
        )
    raise ValueError(f"unknown reference kind: {ref.kind!r}")


def to_bibtex(ref: Reference) -> str:
    entry_type = {"article": "article", "book": "book", "techreport": "techreport"}[ref.kind]
    fields: list[tuple[str, str | None]] = [
        ("author", ref.authors_bibtex),
        ("title", ref.title),
        ("year", str(ref.year)),
    ]
    if ref.kind == "article":
        fields.extend(
            [
                ("journal", ref.journal),
                ("volume", ref.volume),
                ("number", ref.issue),
                ("pages", ref.pages),
            ]
        )
    else:
        fields.append(("publisher", ref.publisher))
        if ref.kind == "techreport":
            fields.append(("type", "Technical report"))
    if ref.doi:
        fields.append(("doi", ref.doi))
    if ref.url:
        fields.append(("url", ref.url))
    lines = [f"@{entry_type}{{{ref.key},"]
    for name, value in fields:
        if value:
            lines.append(f"  {name} = {{{value}}},")
    lines.append("}")
    return "\n".join(lines)


def all_references_bibtex() -> str:
    header = (
        "% References for papers generated by Author Persona Lab.\n"
        "% Entries were checked against Crossref/OpenAlex metadata where applicable.\n\n"
    )
    return header + "\n\n".join(to_bibtex(ref) for ref in REFERENCES) + "\n"
