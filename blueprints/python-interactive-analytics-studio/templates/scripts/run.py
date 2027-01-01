"""Launch from the source tree, independent of the working directory."""

from pathlib import Path
import sys

if not (3, 12) <= sys.version_info[:2] <= (3, 13):
    raise SystemExit("Use CPython 3.12 or 3.13 with Tcl/Tk.")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from {{ project.identifier | identifier }}.bootstrap import main
except ModuleNotFoundError as error:
    raise SystemExit(f"Missing {error.name}. Install the pinned requirements and Tcl/Tk as described in README.md.") from error

main()
