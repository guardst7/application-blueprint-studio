#!/usr/bin/env python3
"""Verify supplied empty v1 databases and exercise representative schema constraints.

All destructive tests use temporary copies. No production files are modified.
"""
from __future__ import annotations
import hashlib
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile

BASE = Path(__file__).resolve().parent
SEEDS = BASE / "backup" / "init"
NOW = "2026-12-26T00:00:00+00:00"
HASH = "a" * 64


def reject(con: sqlite3.Connection, sql: str, params: tuple = ()) -> None:
    try:
        con.execute(sql, params)
    except sqlite3.IntegrityError:
        return
    raise AssertionError(f"unexpected success: {sql}")


def entry(con, version, path, content=None):
    kind = "directory" if content is None else "file"
    con.execute("""INSERT INTO blueprint_entries
        (version_id,relative_path,path_key,entry_kind,content,file_size,sha256)
        VALUES (?,?,?,?,?,?,?)""",
        (version,path,path.casefold(),kind,content,len(content or b""),
         hashlib.sha256(content).hexdigest() if content is not None else None))


def test_blueprints(con):
    con.execute("INSERT INTO blueprints VALUES ('test-blueprint',?)",(NOW,))
    con.execute("INSERT INTO blueprint_versions(blueprint_key,version_label,imported_at) VALUES ('test-blueprint','1.0.0',?)",(NOW,))
    v = con.execute("SELECT version_id FROM blueprint_versions").fetchone()[0]
    reject(con,"UPDATE blueprint_versions SET sealed=1,package_sha256=? WHERE version_id=?",(HASH,v))
    for path in ("blueprint.json","schema.json"):
        entry(con,v,path,b"{}")
    entry(con,v,"templates")
    original = b"\x00\xff\r\n"
    entry(con,v,"templates/icon.bin",original)
    reject(con,"INSERT INTO blueprint_entries(version_id,relative_path,path_key,entry_kind,file_size) VALUES (?,?,?,'directory',0)",(v,"templates/../unsafe","unsafe"))
    reject(con,"INSERT INTO blueprint_entries(version_id,relative_path,path_key,entry_kind,file_size) VALUES (?,?,?,'directory',0)",(v,"Templates","templates"))
    con.execute("UPDATE blueprint_versions SET sealed=1,package_sha256=? WHERE version_id=?",(HASH,v))
    assert con.execute("SELECT content FROM blueprint_entries WHERE relative_path='templates/icon.bin'").fetchone()[0]==original
    reject(con,"UPDATE blueprint_entries SET relative_path='changed' WHERE version_id=?",(v,))
    reject(con,"DELETE FROM blueprint_entries WHERE version_id=?",(v,))
    reject(con,"UPDATE blueprint_versions SET version_label='2.0.0' WHERE version_id=?",(v,))
    reject(con,"INSERT INTO blueprint_active_versions VALUES ('test-blueprint',?,999,?,'owner')",(v,NOW))
    con.execute("INSERT INTO blueprint_verifications(version_id,target_platform,environment_json,policy_version,started_at,finished_at,status,report_json) VALUES (?,'windows','{}','1',?,?,'passed','{}')",(v,NOW,NOW))
    r=con.execute("SELECT verification_id FROM blueprint_verifications").fetchone()[0]
    con.execute("INSERT INTO blueprint_certifications(version_id,policy_version,certified_at,certified_by) VALUES (?,'1',?,'owner')",(v,NOW))
    c=con.execute("SELECT certification_id FROM blueprint_certifications").fetchone()[0]
    reject(con,"INSERT INTO blueprint_active_versions VALUES ('test-blueprint',?,?,?,'owner')",(v,c,NOW))
    con.execute("INSERT INTO certification_evidence VALUES (?,?,?)",(v,c,r))
    con.execute("INSERT INTO blueprint_active_versions VALUES ('test-blueprint',?,?,?,'owner')",(v,c,NOW))
    reject(con,"DELETE FROM blueprint_versions WHERE version_id=?",(v,))
    reject(con,"DELETE FROM certification_evidence WHERE certification_id=?",(c,))
    con.execute("DELETE FROM blueprint_active_versions WHERE blueprint_key='test-blueprint'")
    con.execute("DELETE FROM blueprint_certifications WHERE version_id=?",(v,))
    con.execute("DELETE FROM blueprint_versions WHERE version_id=?",(v,))
    assert con.execute("SELECT count(*) FROM blueprint_entries").fetchone()[0]==0
    assert con.execute("SELECT count(*) FROM blueprint_verifications").fetchone()[0]==0
    con.rollback()
    assert con.execute("SELECT count(*) FROM blueprints").fetchone()[0]==0


def test_application(con):
    reject(con,"INSERT INTO application_settings VALUES ('bad','not json',?)",(NOW,))
    reject(con,"INSERT INTO generation_events(job_id,occurred_at,level,event_code,message) VALUES ('missing',?,'INFO','test','test')",(NOW,))
    args=("job","test-blueprint","1.0.0",HASH,"{}", "/tmp/example","planned",NOW,NOW)
    con.execute("""INSERT INTO generation_jobs(job_id,blueprint_key,blueprint_version,blueprint_digest,setup_json,destination_path,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)""",args)
    reject(con,"UPDATE generation_jobs SET status='succeeded' WHERE job_id='job'")
    con.execute("UPDATE generation_jobs SET status='succeeded',finished_at=? WHERE job_id='job'",(NOW,))
    con.rollback()
    assert con.execute("SELECT count(*) FROM generation_jobs").fetchone()[0]==0


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for name, identity, exercise in [
            ("application",0x41425341,test_application),
            ("blueprints",0x41425342,test_blueprints),
        ]:
            source=SEEDS/f"{name}.db"
            dest=Path(tmp)/source.name
            shutil.copy2(source,dest)
            with closing(sqlite3.connect(dest)) as con:
                con.execute("PRAGMA foreign_keys=ON")
                assert con.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
                assert not con.execute("PRAGMA foreign_key_check").fetchall()
                assert con.execute("PRAGMA application_id").fetchone()[0]==identity
                assert con.execute("PRAGMA user_version").fetchone()[0]==1
                checksum=hashlib.sha256((BASE/"migrations"/name/"0001_initial.sql").read_bytes()).hexdigest()
                assert con.execute("SELECT version,name,sql_sha256 FROM schema_migrations").fetchall()==[(1,"0001_initial",checksum)]
                exercise(con)
                assert not con.execute("PRAGMA foreign_key_check").fetchall()
            print(f"PASS {name}.db: identity, migration checksum, integrity, representative constraints and rollback")


if __name__=="__main__":
    main()
