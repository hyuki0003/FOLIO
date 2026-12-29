"""Validate the manuscript inputs accepted by both export and independent review."""

from pathlib import Path

INPUTS = {
    "sections": {".tex"},
    "figures": {".tex", ".pdf", ".png", ".jpg", ".jpeg", ".eps"},
    "tables": {".tex", ".csv", ".tsv", ".dat"},
    "styles": {".cls", ".sty", ".bst", ".bbx", ".cbx", ".def"},
}


def source_path(paper: Path, name: str) -> Path:
    """Only regular manuscript inputs in their canonical relative locations are eligible."""
    rel = Path(name)
    if (not name or rel.is_absolute() or rel.as_posix() != name or "\\" in name or ":" in name
            or any(part.startswith(".") for part in rel.parts) or not name.isprintable()):
        raise ValueError(f"Invalid source path {name!r}")
    if len(rel.parts) == 1:
        allowed = name in {"main.tex", "references.bib"} or rel.suffix.lower() in {".cls", ".sty", ".bst"}
    else:
        allowed = rel.suffix.lower() in INPUTS.get(rel.parts[0], set())
    path = paper / rel
    if (not allowed or paper.is_symlink() or any((paper / item).is_symlink() for item in [rel, *rel.parents])
            or not path.resolve().is_relative_to(paper.resolve()) or not path.is_file()):
        raise ValueError(f"Not a regular manuscript source {name!r}")
    return path
