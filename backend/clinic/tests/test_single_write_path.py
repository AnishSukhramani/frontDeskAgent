import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = (
    re.compile(r"\.save\s*\("),
    re.compile(r"\.delete\s*\("),
    re.compile(r"\bbulk_create\s*\("),
    re.compile(r"\bbulk_update\s*\("),
    re.compile(r"\bbulk_delete\s*\("),
    re.compile(r"\bget_or_create\s*\("),
    re.compile(r"\bupdate_or_create\s*\("),
    re.compile(r"\.objects\.create\s*\("),
    re.compile(r"\.objects\.update\s*\("),
    re.compile(r"\)\.update\s*\("),
    re.compile(r"\.objects\.bulk_"),
)


def _python_files():
    for path in ROOT.rglob("*.py"):
        if "migrations" in path.parts or path.name == "writer.py" or path.name == "test_single_write_path.py":
            continue
        yield path


def test_orm_writes_stay_in_writer() -> None:
    offenders: list[str] = []
    for path in _python_files():
        for index, line in enumerate(path.read_text().splitlines(), start=1):
            if any(pattern.search(line) for pattern in PATTERNS):
                offenders.append(f"{path.relative_to(ROOT)}:{index}")
    assert offenders == []


def test_writer_holds_the_save_calls() -> None:
    source = (ROOT / "db" / "writer.py").read_text()
    assert ".save(" in source
