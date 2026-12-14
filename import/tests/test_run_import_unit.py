import pathlib
import sys
from types import SimpleNamespace

import pytest


sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


def test_negative_agency_cost_blocks_before_checklist_or_database(monkeypatch, capsys):
    import run_import
    from parse_agency_schedule import AgencyParseOutput, Anomaly

    source_ref = "음수비용 0102!r2"
    output = AgencyParseOutput(
        snapshots=[],
        collapsed=[],
        anomalies=[Anomaly(source_ref, "negative_cost", "cost=-12.5")],
        all_rows=[],
    )
    touched = {"checklist": False, "coverage": False, "connect": False}

    monkeypatch.setattr(run_import, "parse_agency", lambda _: output)

    def unexpected_checklist(*_args, **_kwargs):
        touched["checklist"] = True
        return []

    def unexpected_coverage(*_args, **_kwargs):
        touched["coverage"] = True
        return []

    def unexpected_connect(*_args, **_kwargs):
        touched["connect"] = True
        raise AssertionError("negative cost must block before psycopg.connect")

    monkeypatch.setattr(run_import, "read_checklist", unexpected_checklist)
    monkeypatch.setattr(run_import, "uncovered_variants", unexpected_coverage)
    monkeypatch.setattr(run_import.psycopg, "connect", unexpected_connect)
    args = SimpleNamespace(
        agency_workbook="synthetic-negative.xlsx",
        propose_only=False,
        checklist="synthetic-merges.csv",
        db_name="synthetic",
        entered_by="합성승인자",
    )

    with pytest.raises(SystemExit) as raised:
        run_import._agency_main(args)

    assert raised.value.code == 1
    assert touched == {"checklist": False, "coverage": False, "connect": False}
    stdout = capsys.readouterr().out
    assert "negative_cost" in stdout
    assert source_ref in stdout


# ---------------------------------------------------------------------------
# Internal lane: an edited copy of an already-imported workbook (same --year,
# new file hash) must not append a second copy of every slot. All data here is
# synthetic; the connection is a scripted fake (no database).
# ---------------------------------------------------------------------------

class _FakeResult:
    def __init__(self, rows=()):
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakeImportConnection:
    """Answers run_import.main()'s guard queries from scripted state."""

    def __init__(self, import_roots=(), live_slots=0):
        # import_roots: (evidence_id, workbook_file, workbook_sha256, year)
        self.import_roots = list(import_roots)
        self.live_slots = live_slots
        self.statements = []
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def commit(self):
        self.committed = True

    def execute(self, sql, params=None):
        self.statements.append((sql, params))
        if "INSERT INTO trust.evidence" in sql:
            return _FakeResult()
        if "FROM trust.evidence" in sql:
            if "payload->>'workbook_sha256' = %s" in sql:
                sha, year = params
                return _FakeResult(
                    [(i,) for i, _f, s, y in self.import_roots
                     if s == sha and y == year])
            (year,) = params
            return _FakeResult(
                [(i, f, s) for i, f, s, y in self.import_roots if y == year])
        if "FROM biz.broadcast_slots" in sql:
            return _FakeResult([(self.live_slots,)])
        return _FakeResult()

    def evidence_inserts(self):
        return [s for s, _ in self.statements if "INSERT INTO trust.evidence" in s]


def _run_internal_main(monkeypatch, tmp_path, conn, workbook_sha):
    import run_import
    from load_staging import LoadReport
    from parse_workbook import ParseOutput

    calls = {"load": 0}

    def fake_load(*_args, **_kwargs):
        calls["load"] += 1
        return LoadReport()

    monkeypatch.chdir(tmp_path)  # report CSVs land under tmp data/reports/
    monkeypatch.setattr(
        run_import, "parse",
        lambda _path, year: ParseOutput(
            rows=[], ppl_payments=[], workbook_sha256=workbook_sha))
    monkeypatch.setattr(run_import, "read_checklist", lambda _path: [])
    monkeypatch.setattr(run_import, "load", fake_load)
    monkeypatch.setattr(run_import, "reconcile", lambda _conn, _rows: [])
    monkeypatch.setattr(run_import.psycopg, "connect", lambda _dsn: conn)
    argv = ["--workbook", "synthetic-edited.xlsx", "--year", "2026",
            "--checklist", "synthetic-merges.csv", "--entered-by", "합성승인자",
            "--db-name", "synthetic"]
    return run_import, argv, calls


def test_edited_workbook_for_imported_year_blocks_before_any_write(
        monkeypatch, tmp_path, capsys):
    old_sha, new_sha = "a" * 64, "b" * 64
    conn = _FakeImportConnection(
        import_roots=[(7, "synthetic-original.xlsx", old_sha, 2026)],
        live_slots=12)
    run_import, argv, calls = _run_internal_main(monkeypatch, tmp_path, conn, new_sha)

    with pytest.raises(SystemExit) as raised:
        run_import.main(argv)

    assert raised.value.code == 1
    assert calls["load"] == 0
    assert conn.evidence_inserts() == []
    assert conn.committed is False
    stdout = capsys.readouterr().out
    assert "반영 차단" in stdout
    assert "2026" in stdout
    assert "id=7" in stdout
    assert "synthetic-original.xlsx" in stdout
    assert "12" in stdout


def test_year_guard_takes_year_lock_before_reading_year_state(
        monkeypatch, tmp_path):
    conn = _FakeImportConnection(
        import_roots=[(7, "synthetic-original.xlsx", "a" * 64, 2026)],
        live_slots=1)
    run_import, argv, _calls = _run_internal_main(
        monkeypatch, tmp_path, conn, "b" * 64)

    with pytest.raises(SystemExit):
        run_import.main(argv)

    locks = [i for i, (sql, params) in enumerate(conn.statements)
             if "pg_advisory_xact_lock" in sql
             and params == ("import_root_year:2026",)]
    reads = [i for i, (sql, _params) in enumerate(conn.statements)
             if "FROM biz.broadcast_slots" in sql]
    assert locks and reads and locks[0] < reads[0]


def test_first_import_of_a_year_is_not_blocked(monkeypatch, tmp_path, capsys):
    conn = _FakeImportConnection(import_roots=[], live_slots=0)
    run_import, argv, calls = _run_internal_main(
        monkeypatch, tmp_path, conn, "b" * 64)

    run_import.main(argv)

    assert calls["load"] == 1
    assert conn.committed is True
    assert len(conn.evidence_inserts()) == 4
    assert "차단" not in capsys.readouterr().out


def test_other_year_import_does_not_block(monkeypatch, tmp_path):
    conn = _FakeImportConnection(
        import_roots=[(3, "synthetic-2025.xlsx", "a" * 64, 2025)],
        live_slots=0)
    run_import, argv, calls = _run_internal_main(
        monkeypatch, tmp_path, conn, "b" * 64)

    run_import.main(argv)

    assert calls["load"] == 1
    assert conn.committed is True


def test_same_year_prior_import_without_live_rows_proceeds_with_notice(
        monkeypatch, tmp_path, capsys):
    conn = _FakeImportConnection(
        import_roots=[(7, "synthetic-original.xlsx", "a" * 64, 2026)],
        live_slots=0)
    run_import, argv, calls = _run_internal_main(
        monkeypatch, tmp_path, conn, "b" * 64)

    run_import.main(argv)

    assert calls["load"] == 1
    assert conn.committed is True
    stdout = capsys.readouterr().out
    assert "주의" in stdout and "id=7" in stdout


def test_exact_rerun_keeps_the_existing_block_message(
        monkeypatch, tmp_path, capsys):
    sha = "b" * 64
    conn = _FakeImportConnection(
        import_roots=[(9, "synthetic-edited.xlsx", sha, 2026)], live_slots=5)
    run_import, argv, calls = _run_internal_main(monkeypatch, tmp_path, conn, sha)

    with pytest.raises(SystemExit) as raised:
        run_import.main(argv)

    assert raised.value.code == 1
    assert calls["load"] == 0
    assert conn.evidence_inserts() == []
    assert "재실행 차단" in capsys.readouterr().out


def test_same_year_decision_is_fail_closed_on_live_rows():
    from run_import import same_year_reimport_decision

    other = [(7, "synthetic-original.xlsx", "a" * 64)]
    # live rows of that year already exist -> block, with or without a
    # recorded prior import root to name
    assert same_year_reimport_decision(2026, "b" * 64, other, 3)[0] == "block"
    assert same_year_reimport_decision(2026, "b" * 64, [], 3)[0] == "block"
    # prior root recorded but its rows are gone -> loud notice, proceed
    assert same_year_reimport_decision(2026, "b" * 64, other, 0)[0] == "notice"
    # nothing recorded, nothing live -> quiet
    assert same_year_reimport_decision(2026, "b" * 64, [], 0) == ("ok", None)


def test_unexpected_cell_type_coercions_are_loud_in_the_run_summary(
        monkeypatch, tmp_path, capsys):
    """A text 시작시간 and a non-numeric 'N월' payment are parse anomalies; the
    internal run summary must name them, not only the evidence payload."""
    from parse_workbook import ParseOutput, WorkbookAnomaly

    sha = "c" * 64
    conn = _FakeImportConnection(import_roots=[], live_slots=0)
    run_import, argv, calls = _run_internal_main(monkeypatch, tmp_path, conn, sha)
    anomalies = [
        WorkbookAnomaly(f"sha256:{sha}:방송스케줄!r5", "방송스케줄", 5,
                        "unparsed_start_time", "시작시간='10:25:00' -> None"),
        WorkbookAnomaly(f"sha256:{sha}:PPL 지급 요약!r4", "PPL 지급 요약", 4,
                        "nonnumeric_ppl_payment", "3월='합계 참조' -> 반영 안 함",
                        raw_date="3월"),
    ]
    monkeypatch.setattr(
        run_import, "parse",
        lambda _path, year: ParseOutput(rows=[], ppl_payments=[],
                                        workbook_sha256=sha, anomalies=anomalies))

    run_import.main(argv)

    assert calls["load"] == 1
    stdout = capsys.readouterr().out
    assert "시작시간이 시간 셀이 아닌 행 1건" in stdout
    assert f"sha256:{sha}:방송스케줄!r5" in stdout
    assert "PPL 지급 요약 금액이 숫자가 아닌 월 1건" in stdout
    assert f"sha256:{sha}:PPL 지급 요약!r4" in stdout


# ---------------------------------------------------------------------------
# PPL 지급 요약: a second amount for a month (repeated month row, or a month
# the database already holds) keeps the first amount, but a DIFFERING amount
# must be a loud warning, not a silent drop. Scripted connection, synthetic.
# ---------------------------------------------------------------------------

class _FakePaymentConnection:
    def __init__(self, existing):
        self.table = dict(existing)      # pay_month -> (amount, source)
        self.inserted = []

    def execute(self, sql, params=None):
        if "INSERT INTO biz.ppl_payments" in sql:
            month, amount, _entered_by = params
            if month in self.table:
                return _FakeResult()     # ON CONFLICT DO NOTHING: no row back
            self.table[month] = (amount, "excel_import")
            self.inserted.append((month, amount))
            return _FakeResult([(len(self.inserted),)])
        if "FROM biz.ppl_payments" in sql:
            (month,) = params
            return _FakeResult([self.table[month]] if month in self.table else [])
        raise AssertionError(f"unexpected statement: {sql}")


def test_conflicting_ppl_payment_amounts_warn_instead_of_vanishing():
    import datetime
    from decimal import Decimal

    from load_staging import load

    jan, feb, mar, apr = (datetime.date(2026, m, 1) for m in (1, 2, 3, 4))
    conn = _FakePaymentConnection({jan: (Decimal(1000), "form"),
                                   apr: (Decimal(4000), "form")})

    rep = load(conn, [], [(jan, 1500), (feb, 2000), (feb, 2500),
                          (mar, 3000), (mar, 3000), (apr, 4000)],
               [], "합성승인자")

    assert conn.inserted == [(feb, 2000), (mar, 3000)]
    assert [ref for ref, _msg in rep.warnings] == ["PPL 지급 요약", "PPL 지급 요약"]
    held, repeated = (msg for _ref, msg in rep.warnings)
    assert "2026-01" in held and "1000" in held and "1500" in held
    assert "2026-02" in repeated and "2000" in repeated and "2500" in repeated
    assert rep.rejects == []
