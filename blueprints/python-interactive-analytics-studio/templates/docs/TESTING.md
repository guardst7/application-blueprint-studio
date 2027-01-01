# Verification

Run `python scripts/verify_demo.py` with the pinned requirements installed. The unittest suite exercises deterministic calculations, real SQLite integration, CSV interchange, boundary rules and stale results. `python scripts/verify_demo.py --native` drives live Tk widgets and Matplotlib events. On Windows, add `--screens PATH` to save window captures. Run from an interactive desktop.

For routine review, launch at approximately 1440×900 and 1024×768. Verify readable axes/ticks, navigation and keyboard actions. Test zero/single/multiple generated palettes again after style changes. `python scripts/measure_queries.py` compares cold and warm full-scope reads for two deterministic dataset sizes and reports Python allocation peaks. Use the output with the declared interpreter, hardware and dataset sizes.
