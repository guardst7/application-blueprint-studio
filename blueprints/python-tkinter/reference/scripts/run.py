"""Start the independent app directly from its source layout."""

import importlib
from project_tools import TARGET, from_source

from_source()
module, function = TARGET.split(":", 1)
raise SystemExit(getattr(importlib.import_module(module), function)())
