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
        " VALUES ('import_root','{}','aa','FORGED','FORGED')"
        " RETURNING content_sha256, prev_hash, chain_hash"
    ).fetchone()
    assert row[0] != "aa" and row[1] != "FORGED" and row[2] != "FORGED"


def test_truncate_is_blocked(db):
    _insert(db, "import_root", {"workbook_sha256": "abc"})
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("TRUNCATE trust.evidence")


def test_invalid_kind_rejected(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "INSERT INTO trust.evidence(kind, payload, content_sha256) VALUES ('hacking','{}','aa')"
        )


def test_hashes_are_independently_recomputable_from_stored_payload(db):
    # A broken trigger writing ANY arbitrary (but well-formed) value would pass
    # test_client_supplied_chain_values_are_overwritten; recompute both hashes
    # in Python from what's actually stored, mirroring trust.evidence_chain()
    # exactly (migration 20260702000600_trust_evidence.sql ~line 20-23):
    #   content_sha256 = sha256(payload::text)
    #   chain_hash     = sha256(coalesce(prev_hash,'') || content_sha256)   -- hex-string concat
    r1 = _insert(db, "import_root", {"workbook_sha256": "abc"})
    r2 = _insert(db, "merge_checklist", {"rows": 12})

    rows = db.execute(
        "SELECT id, payload::text, content_sha256, prev_hash, chain_hash"
        " FROM trust.evidence WHERE id IN (%s,%s) ORDER BY id",
        (r1[0], r2[0]),
    ).fetchall()
    assert [row[0] for row in rows] == [r1[0], r2[0]]

    for _id, payload_text, content_sha256, prev_hash, chain_hash in rows:
        expected_sha = hashlib.sha256(payload_text.encode()).hexdigest()
        assert content_sha256 == expected_sha
        expected_chain = hashlib.sha256(((prev_hash or "") + content_sha256).encode()).hexdigest()
        assert chain_hash == expected_chain

    assert rows[1][3] == rows[0][4]   # row2.prev_hash == row1.chain_hash


def test_concurrent_inserts_never_fork_the_chain(db):
    import concurrent.futures

    dbname = db.info.dbname
    dsn = f"postgresql://postgres:postgres@127.0.0.1:54322/{dbname}"

    def insert_many(worker):
        # own connection per thread — real lock contention on trust.evidence
        with psycopg.connect(dsn, autocommit=True) as c:
            for i in range(10):
                content = json.dumps({"w": worker, "i": i}, sort_keys=True)
                sha = hashlib.sha256(content.encode()).hexdigest()
                c.execute(
                    "INSERT INTO trust.evidence(kind, payload, content_sha256)"
                    " VALUES ('import_report', %s, %s)",
                    (content, sha),
                )

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        futures = [ex.submit(insert_many, w) for w in (1, 2)]
        for f in futures:
            f.result()  # surface exceptions from the threads

    rows = db.execute(
        "SELECT prev_hash, chain_hash, content_sha256 FROM trust.evidence ORDER BY id"
    ).fetchall()
    assert len(rows) == 20
    # exactly one genesis, every later row links its predecessor: a single unbroken chain
    assert rows[0][0] is None and all(r[0] is not None for r in rows[1:])
    prev = None
    for prev_hash, chain_hash, sha in rows:
        assert prev_hash == prev
        assert chain_hash == hashlib.sha256(((prev or "") + sha).encode()).hexdigest()
        prev = chain_hash
