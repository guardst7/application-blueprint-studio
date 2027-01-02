# Dependencies and licenses

The generated requirements file pins runtime dependencies. SQLAlchemy Core uses Python's standard-library SQLite client. The dependencies are installed separately in the project's virtual environment. Their distributions provide the authoritative license text.

| Package | License | Role |
|---|---|---|
| Flask | BSD-3-Clause | HTTP routing, forms and sessions |
| Waitress | ZPL-2.1 | WSGI server |
| Jinja2 | BSD-3-Clause | Server-rendered HTML |
| Werkzeug | BSD-3-Clause | WSGI and HTTP support for Flask |
| MarkupSafe | BSD-3-Clause | HTML escaping |
| ItsDangerous | BSD-3-Clause | Flask session signatures |
| Click | BSD-3-Clause | Flask command-line dependency |
| Blinker | MIT | Flask signal dependency |

| SQLAlchemy | MIT | SQLite query construction and migrations |
| greenlet | MIT AND PSF-2.0 | SQLAlchemy dependency on applicable platforms |
| typing-extensions | PSF-2.0 | SQLAlchemy type support |
| tzdata | Apache-2.0 | IANA reporting timezone data where the host lacks it |

See the generated `LICENSE` for the selected application license. Python and its bundled components carry their own notices.
