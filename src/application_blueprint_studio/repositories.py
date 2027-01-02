"""Independent SQLite stores, versioned migration and operational history."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from functools import lru_cache
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
from time import monotonic

from .domain import StudioError, canonical, digest, utc_now
from .filesystem import SOURCE_ROOT, checked_path, file_lock, no_replace

IDENTITIES = {"application": 0x41425341, "blueprints": 0x41425342}
RESOURCES = Path(__file__).resolve().parent / "resources"
TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}
ContentCheck = Callable[[sqlite3.Connection], None]


def resource(group: str) -> Path:
    """Locate bundled contract files or their canonical source-checkout directory."""
    path = RESOURCES / group
    if not path.is_dir() and SOURCE_ROOT:
        parent = "db" if group == "migrations" else "docs"
        path = SOURCE_ROOT / parent / group
    return path


def statements(script: str) -> Iterator[str]:
    """Split SQLite script statements without implicitly committing the transaction."""
    start = 0
    for index, character in enumerate(script):
        if character == ";" and sqlite3.complete_statement(script[start:index + 1]):
            yield script[start:index + 1]
            start = index + 1
    remainder = script[start:].strip()
    if any(line.strip() and not line.strip().startswith("--") for line in remainder.splitlines()):
        raise StudioError(5, "migration-sql", "Migration has an incomplete statement.")


@contextmanager
def sqlite_errors() -> Iterator[None]:
    """Translate SQLite errors while keeping raw SQL and values out of results."""
    try:
        yield
    except sqlite3.Error as exc:
        code = getattr(exc, "sqlite_errorcode", -1) & 255
        if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            raise StudioError(4, "database-busy", "Database is busy. Retry after the other operation finishes.") from exc
        raise StudioError(5, "database-error", "SQLite operation failed. Run database check and recover from a verified backup if needed.") from exc


@lru_cache(maxsize=1)
def permits_untrusted_schema() -> bool:
    """Detect SQLite builds that permit built-in JSON checks with trusted_schema off."""
    # Older supported builds may classify JSON functions as non-innocuous. ABS
    # uses no registered application functions or loadable SQLite extensions.
    with closing(sqlite3.connect(":memory:")) as connection:
        sql = "CREATE TABLE capability (value TEXT CHECK(json_valid(value))) STRICT"
        connection.execute("PRAGMA trusted_schema=OFF")
        try:
            connection.execute(sql)
            return True
        except sqlite3.OperationalError:
            connection.execute("PRAGMA trusted_schema=ON")
            try:
                connection.execute(sql)
            except sqlite3.OperationalError as exc:
                raise StudioError(3, "sqlite-features", "SQLite must provide built-in JSON and STRICT tables.") from exc
            return False


class Database:
    """Manage one store. Connections and maintenance locks are scoped to the calling thread."""

    def __init__(self, directory: Path, name: str, check_content: ContentCheck | None = None,
                 migration_root: Path | None = None) -> None:
        self.directory = directory
        self.name = name
        self.identity = IDENTITIES[name]
        self.path = directory / f"{name}.db"
        self.lock = directory / f".{name}.maintenance"
        self.check_content = check_content
        self.migration_root = migration_root or resource("migrations") / name

    def _scripts(self) -> list[tuple[int, str, str, str]]:
        files = sorted(self.migration_root.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        scripts = []
        for index, path in enumerate(files, 1):
            if int(path.name[:4]) != index:
                raise StudioError(5, "migration-order", "Bundled migration numbers are not contiguous.")
            raw = path.read_bytes()
            scripts.append((index, path.stem, digest(raw), raw.decode("utf-8")))
        if not scripts:
            raise StudioError(5, "migration-files", "Bundled migration SQL is missing.")
        return scripts

    @staticmethod
    def _open(path: Path, mode: str) -> sqlite3.Connection:
        if sqlite3.sqlite_version_info < (3, 38, 0):
            raise StudioError(3, "sqlite-version", "SQLite 3.38 or later is required.")
        checked_path(path, missing=mode == "rwc")
        if path.exists() and (not stat.S_ISREG(path.lstat().st_mode) or path.lstat().st_nlink != 1):
            raise StudioError(5, "database-path", "Choose a regular database file without hard links.")
        for extension in ("-wal", "-shm", "-journal"):
            sidecar = path.with_name(path.name + extension)
            checked_path(sidecar, missing=True)
            if sidecar.exists() and (not stat.S_ISREG(sidecar.lstat().st_mode) or sidecar.lstat().st_nlink != 1):
                raise StudioError(5, "database-path", "Database journal paths must be regular unlinked files.")
        connection = sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True,
                                     timeout=5, isolation_level=None)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys=ON")
            if permits_untrusted_schema():
                connection.execute("PRAGMA trusted_schema=OFF")
            if connection.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise StudioError(3, "sqlite-features", "SQLite foreign keys are unavailable.")
            return connection
        except BaseException:
            connection.close()
            raise

    def _version(self, connection: sqlite3.Connection, *, current: bool = True) -> int:
        scripts = self._scripts()
        identity = connection.execute("PRAGMA application_id").fetchone()[0]
        if identity != self.identity:
            raise StudioError(5, "wrong-database", f"This file is not the {self.name} database.")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version < 1 or version > len(scripts) or (current and version != len(scripts)):
            raise StudioError(3, "database-version", "Database schema is unsupported or needs explicit migration.")
        rows = connection.execute("SELECT version,name,sql_sha256 FROM schema_migrations ORDER BY version")
        if [tuple(row) for row in rows] != [script[:3] for script in scripts[:version]]:
            raise StudioError(5, "migration-checksum", "Database migration records do not match the bundled SQL.")
        return version

    @staticmethod
    def _integrity(connection: sqlite3.Connection) -> None:
        if ([tuple(row) for row in connection.execute("PRAGMA integrity_check")] != [("ok",)]
                or connection.execute("PRAGMA foreign_key_check").fetchone() is not None):
            raise StudioError(5, "database-integrity", "Database integrity or foreign key checks failed.")

    def _validate(self, connection: sqlite3.Connection, *, current: bool = True) -> int:
        version = self._version(connection, current=current)
        sql = "SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type,name"
        with closing(sqlite3.connect(":memory:")) as expected:
            for _, _, _, migration in self._scripts()[:version]:
                for statement in statements(migration):
                    expected.execute(statement)
            if [tuple(row) for row in connection.execute(sql)] != expected.execute(sql).fetchall():
                raise StudioError(5, "database-schema", "Database objects differ from the approved migration schema.")
        self._integrity(connection)
        if self.check_content:
            self.check_content(connection)
        return version

    @contextmanager
    def connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        """Open a short read snapshot or write transaction under the maintenance lock."""
        if not self.path.exists():
            raise StudioError(3, "database-missing", f"Initialize or restore {self.name}.db first.")
        with sqlite_errors(), file_lock(self.lock, exclusive=False, create=False), closing(
            self._open(self.path, "rw" if write else "ro")
        ) as connection:
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            self._version(connection)
            yield connection
            connection.commit()

    def check(self, *, full: bool = True) -> dict:
        """Report the installed schema and, by default, verify all stored content."""
        with self.connect() as connection:
            version = self._validate(connection) if full else self._version(connection)
            return {"database": self.name, "schema_version": version, "path": str(self.path)}

    @contextmanager
    def _maintenance(self) -> Iterator[None]:
        checked_path(self.directory, missing=True)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with sqlite_errors(), file_lock(self.lock, exclusive=True):
            yield

    @staticmethod
    @contextmanager
    def _temporary(parent: Path) -> Iterator[Path]:
        fd, filename = tempfile.mkstemp(prefix=".abs-database-", suffix=".tmp", dir=parent)
        os.close(fd)
        temporary = Path(filename)
        try:
            yield temporary
        finally:
            for suffix in ("", "-wal", "-shm", "-journal"):
                temporary.with_name(temporary.name + suffix).unlink(missing_ok=True)

    def _apply(self, connection: sqlite3.Connection, previous: int) -> int:
        for number, name, checksum, sql in self._scripts()[previous:]:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                for statement in statements(sql):
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations VALUES (?,?,?,?)",
                                   (number, name, utc_now(), checksum))
                connection.execute(f"PRAGMA application_id={self.identity}")
                connection.execute(f"PRAGMA user_version={number}")
                self._integrity(connection)
            previous = number
        return previous

    def initialize(self) -> dict:
        """Build a new database via migrations and publish it without overwrite."""
        with self._maintenance(), self._temporary(self.directory) as temp:
            if self.path.exists() or self.path.is_symlink():
                raise StudioError(4, "database-exists", f"{self.name}.db already exists. Use explicit restore if needed.")
            if any(self.path.with_name(self.path.name + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
                raise StudioError(5, "database-journal", "Recover or archive orphaned database journals before initialization.")
            with closing(self._open(temp, "rw")) as connection:
                version = self._apply(connection, 0)
                self._validate(connection)
                if connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                    raise StudioError(3, "sqlite-wal", "This filesystem does not support SQLite WAL.")
            no_replace(temp, self.path)
        return {"path": str(self.path), "schema_version": version}

    def _copy(self, source: sqlite3.Connection, target: Path, *, current: bool = True) -> None:
        expires = monotonic() + 5

        def progress(status: int, _remaining: int, _total: int) -> None:
            nonlocal expires
            if status == sqlite3.SQLITE_OK:
                # A large healthy snapshot may take longer than the lock wait.
                expires = monotonic() + 5
            elif status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) and monotonic() >= expires:
                raise StudioError(4, "database-busy", "Database remained busy during online backup. Retry after the writer finishes.")

        with closing(self._open(target, "rw")) as destination:
            source.backup(destination, pages=256, progress=progress)
            destination.execute("PRAGMA journal_mode=DELETE")
            self._validate(destination, current=current)

    def backup(self, target: Path) -> dict:
        """Publish a verified online SQLite snapshot to a new local file."""
        target = checked_path(target.absolute(), missing=True)
        checked_path(target.parent)
        if not self.path.exists():
            raise StudioError(3, "database-missing", f"Initialize or restore {self.name}.db first.")
        # The backup API takes its own snapshot. A read transaction is unnecessary here.
        with sqlite_errors(), file_lock(self.lock, exclusive=False, create=False), self._temporary(target.parent) as temp:
            with closing(self._open(self.path, "ro")) as source:
                self._version(source)
                self._copy(source, temp)
            no_replace(temp, target)
        return {"path": str(target)}

    def migrate(self) -> dict:
        """Upgrade an older supported database under an exclusive lock and verified backup."""
        with self._maintenance(), closing(self._open(self.path, "rw")) as connection:
            previous = self._validate(connection, current=False)
            if previous == len(self._scripts()):
                return {"schema_version": previous, "backup": None}
            with self._temporary(self.directory) as temp:
                self._copy(connection, temp, current=False)
                backup = self.directory / f"{self.name}.before-v{previous + 1}-{temp.stem}.db"
                no_replace(temp, backup)
            version = self._apply(connection, previous)
            self._validate(connection)
            connection.execute("PRAGMA journal_mode=WAL")
            return {"schema_version": version, "backup": str(backup)}

    def restore(self, source: Path) -> dict:
        """Validate a replacement and protect the old database before atomic replacement."""
        source = checked_path(source.absolute())
        if source == self.path:
            raise StudioError(2, "restore-source", "Select a detached backup file.")
        with self._maintenance(), self._temporary(self.directory) as temp:
            with closing(self._open(source, "ro")) as candidate:
                self._copy(candidate, temp)
            with closing(self._open(temp, "rw")) as restored:
                restored.execute("PRAGMA journal_mode=WAL")
            protected = None
            if self.path.exists():
                # Backup healthy databases with SQLite. For corrupt files preserve raw
                # evidence under the exclusive lock, including sidecars, before replacing.
                import shutil

                protected = Path(tempfile.mkdtemp(prefix=f".{self.name}-before-restore-", dir=self.directory))
                try:
                    with closing(self._open(self.path, "rw")) as old:
                        archive = protected / self.path.name
                        archive.touch(mode=0o600, exist_ok=False)
                        self._copy(old, archive, current=False)
                        if old.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]:
                            raise StudioError(4, "database-busy", "Close other SQLite clients and retry restore.")
                except (sqlite3.DatabaseError, StudioError) as exc:
                    if isinstance(exc, StudioError) and exc.code in (2, 4):
                        raise
                    for suffix in ("", "-wal", "-shm", "-journal"):
                        original = self.path.with_name(self.path.name + suffix)
                        checked_path(original, missing=True)
                        if original.exists():
                            if not stat.S_ISREG(original.lstat().st_mode):
                                raise StudioError(5, "restore-path", "Old database files must be regular files.")
                            shutil.copyfile(original, protected / original.name)
            moved = []
            try:
                for suffix in ("-wal", "-shm", "-journal"):
                    sidecar = self.path.with_name(self.path.name + suffix)
                    checked_path(sidecar, missing=True)
                    if sidecar.exists():
                        if protected is None:
                            raise StudioError(5, "database-journal", "Archive orphaned database journals before restore.")
                        archived = protected / (sidecar.name + ".original")
                        no_replace(sidecar, archived)
                        moved.append((sidecar, archived))
                os.replace(temp, self.path)
            except BaseException:
                for sidecar, archived in reversed(moved):
                    no_replace(archived, sidecar)
                raise
        return {"path": str(self.path), "protected": str(protected) if protected else None}


class ApplicationRepository:
    """Store settings, named portable setups, and exact generation history."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def settings(self) -> dict:
        """Return all saved settings as plain JSON values."""
        with self.database.connect() as connection:
            return {row[0]: json.loads(row[1]) for row in connection.execute(
                "SELECT setting_key,value_json FROM application_settings ORDER BY setting_key")}

    def save_setting(self, key: str, value: object) -> None:
        """Insert or update a single setting atomically."""
        self.save_settings({key: value})

    def save_settings(self, values: dict[str, object]) -> None:
        """Insert or update JSON settings together in one write transaction."""
        now = utc_now()
        with self.database.connect(write=True) as connection:
            connection.executemany("""INSERT INTO application_settings VALUES (?,?,?)
                ON CONFLICT(setting_key) DO UPDATE SET value_json=excluded.value_json,updated_at=excluded.updated_at""",
                ((key, canonical(value).decode(), now) for key, value in values.items()))

    def profiles(self) -> list[dict]:
        """Read saved setups and their names, sorted for display."""
        with self.database.connect() as connection:
            return [{"name": row[0], "setup": json.loads(row[1])} for row in connection.execute(
                "SELECT profile_name,setup_json FROM setup_profiles ORDER BY profile_name")]

    def save_profile(self, name: str, setup: dict) -> None:
        """Save a validated setup under a user-selected name."""
        name = name.strip()
        if not 1 <= len(name) <= 128:
            raise StudioError(2, "profile-name", "Enter a profile name of 1–128 characters.")
        now = utc_now()
        with self.database.connect(write=True) as connection:
            connection.execute("""INSERT INTO setup_profiles(profile_name,setup_json,created_at,updated_at)
                VALUES (?,?,?,?) ON CONFLICT(profile_name) DO UPDATE SET
                setup_json=excluded.setup_json,updated_at=excluded.updated_at""",
                (name, canonical(setup).decode(), now, now))

    def delete_profile(self, name: str) -> None:
        """Delete the explicitly selected profile, keeping all project history."""
        with self.database.connect(write=True) as connection:
            if not connection.execute("DELETE FROM setup_profiles WHERE profile_name=?", (name,)).rowcount:
                raise StudioError(2, "profile-missing", "Profile does not exist.")

    def start_job(self, job: str, setup: dict, destination: Path, stage: Path) -> None:
        """Journal an exact project request and its future owned stage before creating files."""
        now = utc_now()
        with self.database.connect(write=True) as connection:
            connection.execute("""INSERT INTO generation_jobs(job_id,blueprint_key,blueprint_version,
                blueprint_digest,setup_json,destination_path,staging_path,status,created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,'planned',?,?)""",
                (job, setup["blueprint_id"], setup["blueprint_version"], setup["expected_digest"],
                 canonical(setup).decode(), str(destination), str(stage), now, now))

    def update_job(self, job: str, status: str, result: dict | None = None) -> None:
        """Journal a phase or terminal result and append a bounded diagnostic event."""
        now = utc_now()
        with self.database.connect(write=True) as connection:
            changed = connection.execute("""UPDATE generation_jobs SET status=?,updated_at=?,finished_at=?,result_json=?
                WHERE job_id=? AND finished_at IS NULL""", (status, now, now if status in TERMINAL else None,
                canonical(result).decode() if result is not None else None, job)).rowcount
            if changed != 1:
                raise StudioError(4, "job-state", "The operation was already finalized or removed.")
            connection.execute("""INSERT INTO generation_events(job_id,occurred_at,level,event_code,message)
                VALUES (?,?,?,?,?)""", (job, now, "ERROR" if status == "failed" else "INFO", status, status))

    def jobs(self, status: str | None = None, *, unfinished: bool = False) -> list[dict]:
        """Return recent job summaries, or the unfinished jobs needed for recovery."""
        with self.database.connect() as connection:
            sql = """SELECT job_id,blueprint_key,blueprint_version,blueprint_digest,destination_path,
                staging_path,status,created_at,updated_at,
                json_extract(result_json, '$.verification') AS verification FROM generation_jobs"""
            if unfinished:
                rows = connection.execute(sql + " WHERE finished_at IS NULL ORDER BY created_at")
            elif status:
                rows = connection.execute(sql + " WHERE status=? ORDER BY created_at DESC LIMIT 200", (status,))
            else:
                rows = connection.execute(sql + " ORDER BY created_at DESC LIMIT 200")
            return [dict(row) for row in rows]

    def job(self, job: str) -> dict:
        """Return one operation including exact setup, evidence and phase events."""
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM generation_jobs WHERE job_id=?", (job,)).fetchone()
            if row is None:
                raise StudioError(2, "job-missing", "No generation job has that ID.")
            values = dict(row)
            values["setup"] = json.loads(values.pop("setup_json"))
            values["result"] = json.loads(values.pop("result_json") or "null")
            values["events"] = [dict(event) for event in connection.execute(
                "SELECT * FROM generation_events WHERE job_id=? ORDER BY event_id", (job,))]
            return values
