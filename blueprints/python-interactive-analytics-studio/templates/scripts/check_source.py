"""Compile a freshly generated project without writing caches or installing packages."""

from pathlib import Path

root = Path(__file__).resolve().parents[1]
for folder in ("src", "scripts", "tests"):
    for path in (root / folder).rglob("*.py"):
        compile(path.read_bytes(), str(path.relative_to(root)), "exec")
print("Generated Python source compiles.")
