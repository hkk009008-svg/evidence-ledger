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

    var id: Int { slotId }
    var monthKey: String { String(broadcastDate.prefix(7)) }   // "2026-01"
    var formattedProfit: String { KRW.compact(operatingProfit) }
}

enum KRW {
    /// 600000 → "+60만원", 437800000 → "+4.4억원", nil → "—"
    static func compact(_ value: Double?) -> String {
        guard let value else { return "—" }
        let sign = value < 0 ? "-" : "+"
        let v = abs(value)
        if v >= 100_000_000 {
            return String(format: "%@%.1f억원", sign, v / 100_000_000)
        }
        return "\(sign)\(Int((v / 10_000).rounded()))만원"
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
