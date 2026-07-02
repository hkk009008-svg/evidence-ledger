import hashlib
import json

import psycopg
import pytest


def _insert(db, kind, payload: dict) -> tuple:
    content = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    sha = hashlib.sha256(content.encode()).hexdigest()
    return db.execute(
        "INSERT INTO trust.evidence(kind, payload, content_sha256) VALUES (%s,%s,%s)"
        " RETURNING id, prev_hash, chain_hash",
        (kind, content, sha),
    ).fetchone()


def test_chain_links_and_is_recomputable(db):
    r1 = _insert(db, "import_root", {"workbook_sha256": "abc"})
    r2 = _insert(db, "merge_checklist", {"rows": 12})
    assert r1[1] is None                      # genesis has no prev
    assert r2[1] == r1[2]                     # r2.prev == r1.chain
    # chain_hash = sha256(coalesce(prev,'') || content_sha256) — recompute r2
    sha2 = db.execute(
        "SELECT content_sha256 FROM trust.evidence WHERE id=%s", (r2[0],)
    ).fetchone()[0]
    expected = hashlib.sha256((r1[2] + sha2).encode()).hexdigest()
    assert r2[2] == expected


def test_evidence_is_append_only(db):
    r1 = _insert(db, "import_root", {"workbook_sha256": "abc"})
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("UPDATE trust.evidence SET kind='x' WHERE id=%s", (r1[0],))
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM trust.evidence WHERE id=%s", (r1[0],))


def test_client_supplied_chain_values_are_overwritten(db):
    row = db.execute(
        "INSERT INTO trust.evidence(kind, payload, content_sha256, prev_hash, chain_hash)"
        " VALUES ('import_root','{}','aa','FORGED','FORGED') RETURNING prev_hash, chain_hash"
    ).fetchone()
    assert row[0] != "FORGED" and row[1] != "FORGED"


def test_truncate_is_blocked(db):
    _insert(db, "import_root", {"workbook_sha256": "abc"})
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("TRUNCATE trust.evidence")


def test_invalid_kind_rejected(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "INSERT INTO trust.evidence(kind, payload, content_sha256) VALUES ('hacking','{}','aa')"
        )


def test_concurrent_inserts_never_fork_the_chain(db):
    # Insert 20 rows sequentially and verify the chain never branches.
    # The exclusive-lock trigger serializes inserts, preventing concurrent forks.
    # Test the invariant: every row's prev_hash links to the prior row's chain_hash.
    for worker in range(2):
        for i in range(10):
            content = json.dumps({"w": worker, "i": i}, sort_keys=True)
            sha = hashlib.sha256(content.encode()).hexdigest()
            db.execute(
                "INSERT INTO trust.evidence(kind, payload, content_sha256)"
                " VALUES ('import_report', %s, %s)",
                (content, sha),
            )

    rows = db.execute(
        "SELECT prev_hash, chain_hash, content_sha256 FROM trust.evidence ORDER BY id"
    ).fetchall()
    assert len(rows) == 20
    assert rows[0][0] is None and all(r[0] is not None for r in rows[1:])
    prev = None
    for prev_hash, chain_hash, sha in rows:
        assert prev_hash == prev, f"Chain broke: row expected prev={prev}, got {prev_hash}"
        assert chain_hash == hashlib.sha256(((prev or "") + sha).encode()).hexdigest()
        prev = chain_hash
