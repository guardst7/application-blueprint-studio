# Runtime licenses and dependency review

`requirements-runtime.txt` pins the wheel environment for CPython 3.12 and 3.13. Matplotlib supplies TkAgg and plotting primitives. SQLAlchemy Core supplies parameter binding, typed portable expressions and connection handling. NumPy supports chart data and quantiles. tzdata supplies the Chicago reporting zone on systems without a zoneinfo database. All remaining pins are transitive for the released wheel set.

| Distribution | Pin | Package license |
| --- | --- | --- |
| Matplotlib | 3.10.9 | Matplotlib license based on PSF |
| SQLAlchemy | 2.0.51 | MIT |
| NumPy | 2.4.6 | BSD-3-Clause and bundled 0BSD, MIT, Zlib and CC0 terms |
| contourpy | 1.4.0 | BSD-3-Clause |
| cycler | 0.12.1 | BSD-3-Clause |
| fonttools | 4.69.1 | MIT, with external notices |
| greenlet | 3.5.6 | MIT and PSF-2.0 |
| kiwisolver | 1.5.1 | BSD-3-Clause |
| packaging | 26.4 | Apache-2.0 or BSD-2-Clause |
| Pillow | 13.0.0 | MIT-CMU and wheel-specific notices |
| pyparsing | 3.3.4 | MIT |
| python-dateutil | 2.9.0.post0 | Apache-2.0 or BSD-3-Clause |
| six | 1.17.0 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 | Apache-2.0, with separate IANA zone data notices |

Python, Tcl/Tk and SQLite are supplied by the operating system or the selected CPython distribution. Consult their notices when distributing a runtime. The source launcher ships no third-party wheels. If shipping binaries, preserve each wheel's complete license and the bundled native library and font notices.

The release uses Python-only package pins with explicit wheel installation, without network activity at runtime. The release review used wheel metadata and `pip-audit --no-deps --disable-pip`. The Pillow ImageMath advisory has no fix version in the queried feed. This application accepts CSV input and only uses Pillow transitively for chart rendering and to encode controlled native test captures. There is no image import path, TIFF processing, or ImageMath use. Track the advisory when updating the pins. [Pillow advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)

Wheel-only resolution succeeded for CPython 3.12 on Windows x64 and Linux x86-64 using compatible manylinux tags. Windows CPython 3.13 x64 was used for the native release checks. A wheel download establishes dependency availability and does not replace execution on its target platform. [Matplotlib dependencies](https://matplotlib.org/3.10.9/install/dependencies.html), [SQLAlchemy installation and dependencies](https://docs.sqlalchemy.org/en/20/intro.html), [CPython license](https://docs.python.org/3/license.html), [SQLite license](https://www.sqlite.org/copyright.html)
