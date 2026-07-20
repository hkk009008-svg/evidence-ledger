def _seed_full(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('GS','GS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('두뇌엔 PS진')")
    slot = db.execute(
        """INSERT INTO biz.broadcast_slots
             (broadcast_date, start_time, channel_id, product_id, commission_model,
              sale_price, commission_rate, vendor_fee_rate, set_cost, fixed_fee,
              target_amount, target_qty, source, entered_by)
           VALUES ('2026-01-02','10:25',
                   (SELECT id FROM biz.channels WHERE code='GS'),
                   (SELECT id FROM biz.products WHERE name_ko='두뇌엔 PS진'),
                   '반특', 100000, 0.25, 0.03, 20000, 1000000,
                   200000000, 848, 'excel_import', '수환이사')
           RETURNING id"""
    ).fetchone()[0]
    db.execute(
        """INSERT INTO biz.broadcast_results(slot_id, stage, gross_amount, net_amount, source, entered_by)
           VALUES (%s,'provisional', 100000000, 80000000, 'excel_import','수환이사')""",
        (slot,),
    )
    return slot


def test_slot_pnl_derivations(db):
    slot = _seed_full(db)
    row = db.execute(
        """SELECT achievement_rate, conversion_rate, commission_revenue, operating_profit, bep_ratio
           FROM biz.slot_pnl WHERE slot_id=%s""",
        (slot,),
    ).fetchone()
    achievement, conversion, commission_revenue, operating_profit, bep_ratio = (float(x) for x in row)
    assert achievement == 0.5                    # 100M / 200M
    assert conversion == 0.8                     # 80M / 100M
    assert commission_revenue == 20_000_000.0    # 80M * 0.25
    # profit = 20M − 1M fixed − 0 PPL − (80M/100k=800 units * 20k = 16M) − (80M*0.03=2.4M) = 0.6M
    assert operating_profit == 600_000.0
    # bep: (1M fixed + 0 PPL) / (0.25 - 0.03 - 20000/100000) = 50M net-basis / 200M target
    assert float(row[4]) == 0.25


def test_slot_pnl_survives_missing_result(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('마그네슘 6+3')")
    db.execute(
        """INSERT INTO biz.broadcast_slots(broadcast_date, channel_id, product_id, commission_model, source, entered_by)
           VALUES ('2026-08-01',(SELECT id FROM biz.channels WHERE code='NS'),
                   (SELECT id FROM biz.products WHERE name_ko='마그네슘 6+3'),'정률','form','노부장')"""
    )
    row = db.execute(
        "SELECT stage, achievement_rate FROM biz.slot_pnl WHERE broadcast_date='2026-08-01'"
    ).fetchone()
    assert row == (None, None)  # planned slot: no result yet, derived metrics NULL not 0


def test_slot_pnl_projects_provenance(db):
    # T14 item 7 (owner decision 2026-07-04): spec §4.1 wants source/entered_by
    # provenance visible on the detail screen — the view must project the slot's
    # AND the latest result's provenance under distinct names.
    slot = _seed_full(db)
    row = db.execute(
        """SELECT slot_source, slot_entered_by, result_source, result_entered_by
           FROM biz.slot_pnl WHERE slot_id=%s""",
        (slot,),
    ).fetchone()
    assert row == ("excel_import", "수환이사", "excel_import", "수환이사")

    # A correction (new head revision) shows ITS provenance; the slot's is unchanged.
    root = db.execute("SELECT id FROM biz.latest_results WHERE slot_id=%s", (slot,)).fetchone()[0]
    db.execute(
        """INSERT INTO biz.broadcast_results
             (slot_id, stage, gross_amount, net_amount, supersedes_id, reason, source, entered_by)
           VALUES (%s,'settled', 100000000, 79000000, %s, '정산서 확정', 'form', '노부장')""",
        (slot, root),
    )
    row = db.execute(
        """SELECT slot_source, slot_entered_by, result_source, result_entered_by
           FROM biz.slot_pnl WHERE slot_id=%s""",
        (slot,),
    ).fetchone()
    assert row == ("excel_import", "수환이사", "form", "노부장")


def test_slot_pnl_provenance_null_for_planned_slot(db):
    # Planned slot (no result yet): slot provenance present, result provenance NULL.
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('NS','NS홈쇼핑')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('마그네슘 6+3')")
    db.execute(
        """INSERT INTO biz.broadcast_slots(broadcast_date, channel_id, product_id, commission_model, source, entered_by)
           VALUES ('2026-08-01',(SELECT id FROM biz.channels WHERE code='NS'),
                   (SELECT id FROM biz.products WHERE name_ko='마그네슘 6+3'),'정률','form','노부장')"""
    )
    row = db.execute(
        """SELECT slot_source, slot_entered_by, result_source, result_entered_by
           FROM biz.slot_pnl WHERE broadcast_date='2026-08-01'"""
    ).fetchone()
    assert row == ("form", "노부장", None, None)


def test_ppl_monthly_diff_is_derived(db):
    db.execute(
        """INSERT INTO biz.ppl_payments(pay_month, amount, source, entered_by)
           VALUES ('2026-05-01', 437800000, 'excel_import','노부장')"""
    )
    row = db.execute(
        "SELECT paid_total, alloc_total, diff FROM biz.ppl_monthly WHERE month='2026-05-01'"
    ).fetchone()
    assert [float(x) for x in row] == [437800000.0, 0.0, 437800000.0]


def test_flat_fee_slot_pins_null_hypothesis(db):
    db.execute("INSERT INTO biz.channels(code,name_ko) VALUES ('CJ','CJ온스타일')")
    db.execute("INSERT INTO biz.products(name_ko) VALUES ('알부민2+1')")
    slot = db.execute(
        """INSERT INTO biz.broadcast_slots(broadcast_date, channel_id, product_id, commission_model, fixed_fee, source, entered_by)
           VALUES ('2026-01-07',(SELECT id FROM biz.channels WHERE code='CJ'),
                   (SELECT id FROM biz.products WHERE name_ko='알부민2+1'),'정액', 5000000,'excel_import','노부장')
           RETURNING id"""
    ).fetchone()[0]
    db.execute(
        "INSERT INTO biz.broadcast_results(slot_id, stage, gross_amount, net_amount, source, entered_by)"
        " VALUES (%s,'provisional', 10000000, 9000000,'excel_import','노부장')",
        (slot,),
    )
    row = db.execute(
        "SELECT commission_revenue, operating_profit FROM biz.slot_pnl WHERE slot_id=%s", (slot,)
    ).fetchone()
    # FORMULA HYPOTHESIS PIN (spec §9.4): 정액 currently yields NULL — resolved at import parity (Task 14)
    assert row == (None, None)


def test_pnl_views_never_double_count_agency_lane(db):
    """Cross-lane double-count guard (migration 10 / ADR-002, T14 build review
    round 1): the agency lane (source='agency_excel_import') is a SECOND
    evidence source for the SAME real-world PPL cost the internal lane already
    carries, deliberately allocated onto the SAME broadcast_slots. P&L math
    must count internal-lane allocations only; agency-lane sums surface as
    separate reconciliation columns — never added into operating_profit or
    alloc_total. Seeds the reviewer's repro: one slot, 12M KRW from each lane."""
    slot = _seed_full(db)
    db.execute("INSERT INTO biz.tv_shows(name_ko) VALUES ('교차검증드라마')")
    for src in ("excel_import", "agency_excel_import"):
        pid = db.execute(
            """INSERT INTO biz.ppl_placements(tv_show_id, amount, period_month, source, entered_by)
               VALUES ((SELECT id FROM biz.tv_shows WHERE name_ko='교차검증드라마'),
                       12000000, '2026-01-01', %s, '테스트') RETURNING id""",
            (src,),
        ).fetchone()[0]
        db.execute(
            """INSERT INTO biz.ppl_allocations(placement_id, slot_id, amount, method, method_reason, source, entered_by)
               VALUES (%s, %s, 12000000, 'manual', '교차레인 이중계상 회귀 시드', %s, '테스트')""",
            (pid, slot, src),
        )
    ppl_allocated, agency_ppl_allocated, operating_profit = db.execute(
        """SELECT ppl_allocated, agency_ppl_allocated, operating_profit
           FROM biz.slot_pnl WHERE slot_id=%s""",
        (slot,),
    ).fetchone()
    assert float(ppl_allocated) == 12_000_000.0         # internal lane ONLY (not 24M)
    assert float(agency_ppl_allocated) == 12_000_000.0  # agency lane surfaced separately
    # baseline profit without PPL is 600_000 (test_slot_pnl_derivations);
    # the 12M real cost is subtracted exactly ONCE
    assert float(operating_profit) == 600_000.0 - 12_000_000.0
    alloc_total, agency_alloc_total, diff = db.execute(
        "SELECT alloc_total, agency_alloc_total, diff FROM biz.ppl_monthly WHERE month='2026-01-01'"
    ).fetchone()
    assert float(alloc_total) == 12_000_000.0            # internal lane ONLY (not 24M)
    assert float(agency_alloc_total) == 12_000_000.0
    assert float(diff) == -12_000_000.0                  # paid(0) - internal alloc, agency excluded


def test_nested_metric_views_hide_rows_from_authenticated_nonmember(db):
    owner = "11111111-1111-4111-8111-111111111111"
    outsider = "33333333-3333-4333-8333-333333333333"
    db.execute(
        "insert into app.members(user_id,role,active,created_by) "
        "values (%s,'owner',true,%s)",
        (owner, owner),
    )
    slot = _seed_full(db)
    db.execute(
        "insert into biz.ppl_payments(pay_month,amount,source,entered_by) "
        "values ('2026-01-01',1000,'excel_import','합성입력자')"
    )
    db.execute("set role authenticated")
    db.execute("select set_config('request.jwt.claim.sub',%s,false)", (outsider,))
    assert db.execute("select count(*) from biz.latest_results").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.slot_pnl").fetchone()[0] == 0
    assert db.execute("select count(*) from biz.ppl_monthly").fetchone()[0] == 0
    db.execute("reset role")
    assert db.execute(
        "select count(*) from biz.latest_results where slot_id=%s", (slot,)
    ).fetchone()[0] == 1


def test_effective_ppl_views_use_positive_internal_sources_and_invoker(db):
    rows = db.execute(
        """select c.relname,pg_get_viewdef(c.oid,true),c.reloptions
             from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where n.nspname='biz' and c.relname in ('slot_pnl','ppl_monthly')"""
    ).fetchall()
    assert {name for name,_,_ in rows} == {"slot_pnl","ppl_monthly"}
    for name, definition, options in rows:
        compact = " ".join(definition.lower().split())
        assert "agency_excel_import" in compact
        assert "<> 'agency_excel_import'" not in compact
        assert "form" in compact and "excel_import" in compact
        assert "security_invoker=true" in (options or [])
