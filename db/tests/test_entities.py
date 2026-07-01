import psycopg
import pytest


def test_entity_tables_exist(db):
    rows = db.execute(
        """SELECT table_name FROM information_schema.tables
           WHERE table_schema='biz'
             AND table_name IN ('channels','products','tv_shows','producers','entity_aliases')
           ORDER BY 1"""
    ).fetchall()
    assert [r[0] for r in rows] == [
        "channels", "entity_aliases", "producers", "products", "tv_shows",
    ]


def test_alias_unique_per_type(db):
    db.execute("INSERT INTO biz.channels(code, name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute(
        """INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)
           SELECT 'channel', id, 'GS입고', 'excel_import', '노부장' FROM biz.channels WHERE code='GS'"""
    )
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute(
            """INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)
               SELECT 'channel', id, 'GS입고', 'excel_import', '수환이사' FROM biz.channels WHERE code='GS'"""
        )


def test_alias_entity_type_is_constrained(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute(
            "INSERT INTO biz.entity_aliases(entity_type, entity_id, alias, source, approved_by)"
            " VALUES ('starship', 1, 'x', 'excel_import', 'x')"
        )
