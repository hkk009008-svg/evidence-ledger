import SwiftUI

struct BroadcastDetailView: View {
    let row: SlotPnl

    var body: some View {
        List {
            Section("편성") {
                LabeledContent("방송일", value: row.broadcastDate)
                LabeledContent("시작시간", value: row.startTime ?? "—")
                LabeledContent("채널", value: row.channelNameKo)
                LabeledContent("상품", value: row.productNameKo)
                LabeledContent("방송구분", value: row.commissionModel)
                LabeledContent("판매가", value: KRW.compact(row.salePrice))
                LabeledContent("목표금액", value: KRW.compact(row.targetAmount))
            }
            Section(row.stage == "settled" ? "결과 (정산 확정)" : "결과 (잠정)") {
                LabeledContent("총주문", value: KRW.compact(row.grossAmount))
                LabeledContent("순주문", value: KRW.compact(row.netAmount))
                LabeledContent("달성률", value: row.achievementRate.map { "\(Int(($0 * 100).rounded()))%" } ?? "—")
                LabeledContent("전환률", value: row.conversionRate.map { "\(Int(($0 * 100).rounded()))%" } ?? "—")
            }
            Section("손익 (자동계산)") {
                LabeledContent("수수료 매출", value: KRW.compact(row.commissionRevenue))
                LabeledContent("PPL 안분", value: KRW.compact(row.pplAllocated))
                LabeledContent("영업이익", value: row.formattedProfit)
                LabeledContent("B.E.P", value: row.bepRatio.map { String(format: "%.2f", $0) } ?? "—")
            }
            Section {
                // Provenance (spec §4.1 / T14 item 7): who entered this row, via which lane.
                if let provenance = row.provenanceLine {
                    Text(provenance)
                        .font(.caption2).foregroundStyle(.secondary)
                }
                Text("모든 자동계산 값은 데이터베이스 공식에서 파생됩니다 (spec §4.1)")
                    .font(.caption2).foregroundStyle(.secondary)
            }
        }
        .navigationTitle("\(row.channelCode) · \(String(row.broadcastDate.suffix(5)))")
    }
}
