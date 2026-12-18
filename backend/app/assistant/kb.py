# ruff: noqa: E501
"""The knowledge base: the user manual and admin guide, split into small pieces and searched by words (TF-IDF)."""

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.assistant.screens import SCREENS

KB_DIR = Path(__file__).parent / "kb"
STOP = set("a an the is are was were be to of in on at for and or i you my me do does how what when where why can could should it this that with from as by if not no yes your our we they he she please tell about want need get make let us new".split())


@dataclass(frozen=True)
class Chunk:
    source: str
    title: str
    text: str
    admin_only: bool = False
    tokens: tuple[str, ...] = ()


def tokens(text: str) -> list[str]:
    out = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in STOP or len(word) < 2:
            continue
        for suffix in ("ing", "ed", "s"):
            if word.endswith(suffix) and not word.endswith("ss") and len(word) - len(suffix) >= 3:
                word = word[: -len(suffix)]
                break
        out.append(word)
    return out


def _split(source: str, text: str, admin_only: bool) -> list[Chunk]:
    chunks: list[Chunk] = []
    section = source
    sub = ""
    for block in re.split(r"\n(?=#{1,3} )", text):
        lines = block.strip().splitlines()
        if not lines:
            continue
        head = re.sub(r"^\d+\.\s*", "", lines[0].lstrip("# ").strip()) if lines[0].startswith("#") else ""
        if head:
            section, sub = (head, "") if lines[0].startswith(("# ", "## ")) else (section, head)
        body = lines[1:] if head else lines
        pieces, current = [], []
        for line in body:
            if line.startswith(("|", "- ", "* ")) and current:
                pieces.append("\n".join(current))
                current = []
            current.append(line)
        if current:
            pieces.append("\n".join(current))
        for piece in pieces:
            piece = piece.strip()
            if len(piece) < 25 or set(piece) <= set("|-: "):
                continue
            title = f"{section} > {sub}" if sub else section
            chunks.append(Chunk(source, title, piece, admin_only, tuple(tokens(title + " " + piece))))
    return chunks


@lru_cache(maxsize=1)
def load() -> tuple[tuple[Chunk, ...], dict[str, float]]:
    chunks: list[Chunk] = []
    for name, admin in (("user-manual", False), ("admin-guide", True)):
        path = KB_DIR / f"{name}.md"
        if path.exists():
            chunks += _split(name, path.read_text(encoding="utf-8"), admin)
    for s in SCREENS:  # one chunk per page, so "where do I..." questions find the page
        text = f"{s.label} page ({s.route}). {s.what} Who sees it: {s.who}."
        chunks.append(Chunk("screens", f"Page: {s.label}", text, False, tuple(tokens(s.label + " " + text + " " + " ".join(s.words)))))
    df: dict[str, int] = {}
    for c in chunks:
        for t in set(c.tokens):
            df[t] = df.get(t, 0) + 1
    n = max(len(chunks), 1)
    idf = {t: math.log(1 + n / d) for t, d in df.items()}
    return tuple(chunks), idf


def search(question: str, *, admin: bool, limit: int = 6, role: str | None = None) -> list[Chunk]:
    return [c for c, _ in search_scored(question, admin=admin, limit=limit, role=role)]


# The manual's per-role sections and who may read them.
ROLE_SECTIONS = {"Branch Manager": ("branch_manager", "hr_manager", "super_admin"), "HR Manager": ("hr_manager", "super_admin"), "Super Admin": ("super_admin",)}


def search_scored(question: str, *, admin: bool, limit: int = 6, role: str | None = None) -> list[tuple[Chunk, float]]:
    chunks, idf = load()
    q = tokens(question)
    if not q:
        return []
    scored = []
    for c in chunks:
        if c.admin_only and not admin:
            continue
        section = c.title.split(" > ")[0]
        if role and section in ROLE_SECTIONS and role not in ROLE_SECTIONS[section]:
            continue  # another role's section: not for this person
        counts: dict[str, int] = {}
        for t in c.tokens:
            counts[t] = counts.get(t, 0) + 1
        score = sum(idf.get(t, 0.0) * (1 + math.log(counts[t])) for t in set(q) if t in counts)
        if score > 0:
            head = set(tokens(c.text[:45]))  # the bold label at the start of a row names its topic: a match there counts double
            score *= 1 + 0.7 * len(set(tokens(c.title)) & set(q)) + 2.0 * len(head & set(q))
            scored.append((score / math.sqrt(len(c.tokens) + 20), c))
    scored.sort(key=lambda x: -x[0])
    return [(c, s) for s, c in scored[:limit]]
