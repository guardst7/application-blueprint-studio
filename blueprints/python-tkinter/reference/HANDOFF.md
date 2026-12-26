# Developer handoff

Start with `README.md` and `DESIGN.md`. The source launch and packaged smoke commands take disposable data directories. The project owns its SQLite file and does not require a separate database server. Extend record behavior in `store.py`, add forms and navigation in the desktop layer, and publish a documented migration when persisted data changes.
