# Architecture and development

| Layer | Location and ownership |
|---|---|
| Presentation | `templates/` and `static/` in the application package. Extend `base.html` and reuse fields and table markup from `components.html`. The theme script switches the local palette. |
| HTTP | `routes.py` parses forms, delegates to the service and returns a response. After a successful POST it redirects to a GET page. |
| Services and rules | `service.py` coordinates use cases and `domain.py` validates record fields and defines application data types and errors. |
| Persistence | `repository.py` defines parameterized SQL and uses one connection per operation. SQLite transactions wrap writes. |
| Infrastructure | `database.py` applies migrations, `config.py` resolves settings, `web.py` builds and configures Flask, and `server.py` runs Waitress. |

To add a CRUD feature, define its data and validation rules in the domain layer and add a numbered migration for its SQLite tables. Build a repository for parameterized reads and writes, then a service that applies the rules. Register its blueprint in the factory. Use GET to render pages and POST to change data. Add a hidden input named `csrf` with `csrf_token()` to POST forms. Use Jinja's default HTML escaping for form values and records.

Run the standard-library checks with `python scripts/check.py` and the full checks with `python scripts/check.py --web` from the prepared environment. Tests exercise domain rules, SQLite restart and rollback, independent SQLite connections, HTTP protections and a native Waitress socket.
