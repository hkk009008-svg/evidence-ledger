# T14 item 2 (owner gate 2026-07-04): entity_aliases.entity_id is polymorphic
# over 4 entity tables and has no FK — an orphaned alias resolves to a dangling
# id. Owner decision: fail-loud validation trigger (migration 20260704000100).
import psycopg
import pytest

ENTITY_TYPES = ["channel", "product", "tv_show", "producer"]

DANGLING_ID = 999999  # identity columns start at 1; fixture DBs are empty


def _make_entity(db, entity_type):
    """Insert one canonical row for the given entity_type; return its id."""
    sql = {
        "channel": "INSERT INTO biz.channels(code, name_ko) VALUES ('GS','GS홈쇼핑') RETURNING id",
        "product": "INSERT INTO biz.products(name_ko) VALUES ('알부민 3+3') RETURNING id",
        "tv_show": "INSERT INTO biz.tv_shows(name_ko) VALUES ('잘살면 좋잖아') RETURNING id",
        "producer": "INSERT INTO biz.producers(name_ko) VALUES ('488스튜디오') RETURNING id",
    }[entity_type]
    return db.execute(sql).fetchone()[0]


def _insert_alias(db, entity_type, entity_id, alias):
    db.execute(
        "INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)"
        " VALUES (%s, %s, %s, 'excel_import', '노부장')",
        (entity_type, entity_id, alias),
    )


def test_validation_trigger_installed(db):
    # (d) migration applies cleanly on the fixture path (conftest ran ALL
    # migrations to build this db) AND the trigger actually exists.
    rows = db.execute(
        """SELECT t.tgname FROM pg_trigger t
           JOIN pg_class c ON c.oid = t.tgrelid
           JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'biz' AND c.relname = 'entity_aliases'
             AND NOT t.tgisinternal"""
    ).fetchall()
    assert ("entity_aliases_validate_target",) in rows


@pytest.mark.parametrize("entity_type", ENTITY_TYPES)
def test_dangling_entity_id_fails_loud(db, entity_type):
    # (a) alias pointing at a nonexistent id must raise, for every entity_type
    with pytest.raises(psycopg.errors.RaiseException, match="미확인 별칭 대상"):
        _insert_alias(db, entity_type, DANGLING_ID, f"dangling-{entity_type}")
    # fail-loud means nothing landed
    count = db.execute(
        "SELECT count(*) FROM biz.entity_aliases WHERE alias = %s",
        (f"dangling-{entity_type}",),
    ).fetchone()[0]
    assert count == 0


@pytest.mark.parametrize("entity_type", ENTITY_TYPES)
def test_valid_alias_is_accepted(db, entity_type):
    # (b) alias pointing at a real row of the mapped table passes the trigger
    eid = _make_entity(db, entity_type)
    _insert_alias(db, entity_type, eid, f"valid-{entity_type}")
    row = db.execute(
        "SELECT entity_id FROM biz.entity_aliases WHERE entity_type=%s AND alias=%s",
        (entity_type, f"valid-{entity_type}"),
    ).fetchone()
    assert row == (eid,)


@pytest.mark.parametrize("entity_type", ENTITY_TYPES)
def test_update_to_dangling_id_fails_loud(db, entity_type):
    # (c) UPDATE re-validates for EVERY entity_type: repointing a valid alias
    # at a dangling id raises (Codex Lane-V round-1 finding: channel-only
    # coverage left the other three types' UPDATE path unpinned)
    eid = _make_entity(db, entity_type)
    alias = f"repoint-{entity_type}"
    _insert_alias(db, entity_type, eid, alias)
    with pytest.raises(psycopg.errors.RaiseException, match="미확인 별칭 대상"):
        db.execute(
            "UPDATE biz.entity_aliases SET entity_id = %s WHERE alias = %s",
            (DANGLING_ID, alias),
        )
    # original binding survives
    row = db.execute(
        "SELECT entity_id FROM biz.entity_aliases WHERE alias = %s", (alias,)
    ).fetchone()
    assert row == (eid,)


def test_error_message_identifies_the_row(db):
    # the exception must carry entity_type / entity_id / alias so an import log
    # (source_ref style) can pinpoint the offending row without a debugger
    with pytest.raises(
        psycopg.errors.RaiseException,
        match=r"entity_type=product.*entity_id=999999.*별칭 '유령상품'",
    ):
        _insert_alias(db, "product", DANGLING_ID, "유령상품")
