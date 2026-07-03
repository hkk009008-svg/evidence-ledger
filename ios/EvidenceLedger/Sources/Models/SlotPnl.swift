import Foundation

struct SlotPnl: Codable, Identifiable, Hashable {
    let slotId: Int
    let broadcastDate: String        // "yyyy-MM-dd" (rendered, not computed on)
    let startTime: String?
    let channelCode: String
    let channelNameKo: String
    let productNameKo: String
    let commissionModel: String
    let salePrice: Double?
    let commissionRate: Double?
    let targetAmount: Double?
    let targetQty: Double?
    let stage: String?               // nil = 계획 (planned)
    let grossAmount: Double?
    let netAmount: Double?
    let pplAllocated: Double?
    let achievementRate: Double?
    let conversionRate: Double?
    let commissionRevenue: Double?
    let operatingProfit: Double?
    let bepRatio: Double?
    // Provenance (spec §4.1 / T14 item 7). Optional: payloads from a pre-provenance
    // view (or cached responses) lack these keys and must still decode.
    let slotSource: String?
    let slotEnteredBy: String?
    let resultSource: String?
    let resultEnteredBy: String?

    var id: Int { slotId }
    var monthKey: String { String(broadcastDate.prefix(7)) }   // "2026-01"
    var formattedProfit: String { KRW.compact(operatingProfit, signed: true) }

    /// Korean provenance footer line(s) for the detail screen (spec §4.1):
    /// "편성 출처: … · 입력: …" plus a "결과 …" line when a result revision exists.
    /// nil when the payload carries no provenance at all (old view / cached data).
    var provenanceLine: String? {
        let lines = [
            Self.provenancePart(prefix: "편성", source: slotSource, enteredBy: slotEnteredBy),
            Self.provenancePart(prefix: "결과", source: resultSource, enteredBy: resultEnteredBy),
        ].compactMap { $0 }
        return lines.isEmpty ? nil : lines.joined(separator: "\n")
    }

    private static func provenancePart(prefix: String, source: String?, enteredBy: String?) -> String? {
        guard source != nil || enteredBy != nil else { return nil }
        return "\(prefix) 출처: \(source.map(sourceLabelKo) ?? "—") · 입력: \(enteredBy ?? "—")"
    }

    /// DB `source` enum ('form' | 'excel_import') → Korean label; unknown values
    /// pass through verbatim rather than being hidden (trust-first: never launder).
    private static func sourceLabelKo(_ source: String) -> String {
        switch source {
        case "form": return "직접 입력"
        case "excel_import": return "엑셀 가져오기"
        default: return source
        }
    }
}

enum KRW {
    /// Formats a KRW amount compactly.
    ///
    /// - `signed: false` (default) — amounts (판매가/목표금액/총주문 …): no "+" prefix,
    ///   a leading "-" only when the value is genuinely negative. e.g. 380000 → "38만원".
    /// - `signed: true` — directional P&L values (영업이익, PPL 차이): keeps "+"/"-" so the
    ///   reader sees the direction. e.g. 600000 → "+60만원", -3298841 → "-330만원".
    ///
    /// In signed mode a value that rounds to 0만원 (magnitude < 5000, incl. break-even) prints
    /// "0만원" with no sign — a "+0만원"/"-0만원" would contradict its own zero magnitude.
    ///
    /// 600000 → "+60만원" (signed), 437800000 → "+4.4억원" (signed), nil → "—"
    static func compact(_ value: Double?, signed: Bool = false) -> String {
        guard let value else { return "—" }
        let v = abs(value)
        if v >= 100_000_000 {
            let sign = signPrefix(for: value, magnitude: v, signed: signed)
            return String(format: "%@%.1f억원", sign, v / 100_000_000)
        }
        let man = Int((v / 10_000).rounded())
        let sign = signPrefix(for: value, magnitude: Double(man), signed: signed)
        return "\(sign)\(man)만원"
    }

    /// "+" only in signed mode for a value whose displayed magnitude is > 0.
    /// "-" whenever the source value is negative and rounds to a non-zero magnitude.
    /// "" (no sign) for an amount, or for anything that rounds to 0.
    private static func signPrefix(for value: Double, magnitude: Double, signed: Bool) -> String {
        guard magnitude > 0 else { return "" }        // exact/rounded 0 never carries a sign
        if value < 0 { return "-" }
        return signed ? "+" : ""
    }
}

extension JSONDecoder {
    /// PostgREST returns snake_case keys.
    static let postgrest: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()
}
