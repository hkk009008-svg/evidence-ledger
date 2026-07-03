import Foundation

struct PplMonthly: Codable, Identifiable, Hashable {
    let month: String           // "2026-05-01"
    let paidTotal: Double
    let allocTotal: Double
    let diff: Double

    var id: String { month }
}
