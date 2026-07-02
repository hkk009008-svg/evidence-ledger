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
