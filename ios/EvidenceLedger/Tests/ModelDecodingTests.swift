import XCTest
@testable import EvidenceLedger

final class ModelDecodingTests: XCTestCase {
    func testSlotPnlDecodesFromPostgrestJSON() throws {
        let json = """
        {"slot_id": 1, "broadcast_date": "2026-01-02", "start_time": "10:25:00",
         "channel_code": "GS", "channel_name_ko": "GS홈쇼핑", "product_name_ko": "알부민 3+3",
         "commission_model": "반특", "sale_price": 379000, "commission_rate": 0.25,
         "target_amount": 100000000, "target_qty": 848, "stage": "provisional",
         "gross_amount": 90000000, "net_amount": 80000000, "ppl_allocated": 5000000,
         "achievement_rate": 0.9, "conversion_rate": 0.888888,
         "commission_revenue": 20000000, "operating_profit": 600000, "bep_ratio": 0.42}
        """.data(using: .utf8)!
        let row = try JSONDecoder.postgrest.decode(SlotPnl.self, from: json)
        XCTAssertEqual(row.channelCode, "GS")
        XCTAssertEqual(row.achievementRate, 0.9)
        XCTAssertEqual(row.formattedProfit, "+60만원")
    }

    func testSlotPnlDecodesPlannedRowWithNulls() throws {
        let json = """
        {"slot_id": 2, "broadcast_date": "2026-08-01", "start_time": null,
         "channel_code": "NS", "channel_name_ko": "NS홈쇼핑", "product_name_ko": "마그네슘 6+3",
         "commission_model": "정률", "sale_price": null, "commission_rate": null,
         "target_amount": 120000000, "target_qty": null, "stage": null,
         "gross_amount": null, "net_amount": null, "ppl_allocated": null,
         "achievement_rate": null, "conversion_rate": null,
         "commission_revenue": null, "operating_profit": null, "bep_ratio": null}
        """.data(using: .utf8)!
        let row = try JSONDecoder.postgrest.decode(SlotPnl.self, from: json)
        XCTAssertNil(row.achievementRate)
        XCTAssertEqual(row.formattedProfit, "—")
    }

    func testKRWFormatting() {
        XCTAssertEqual(KRW.compact(600000), "+60만원")
        XCTAssertEqual(KRW.compact(-3298841), "-330만원")
        XCTAssertEqual(KRW.compact(437800000), "+4.4억원")
        XCTAssertEqual(KRW.compact(nil), "—")
    }
}
