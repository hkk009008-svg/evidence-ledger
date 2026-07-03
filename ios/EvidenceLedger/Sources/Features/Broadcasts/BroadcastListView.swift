import SwiftUI

struct BroadcastListView: View {
    @State private var model = BroadcastListModel()

    var body: some View {
        NavigationStack {
            List {
                if let err = model.errorMessage {
                    Text(err).foregroundStyle(.red)
                }
                ForEach(model.byMonth, id: \.month) { group in
                    Section(group.month.replacingOccurrences(of: "-", with: "년 ") + "월") {
                        ForEach(group.rows) { row in
                            NavigationLink(value: row) {
                                BroadcastRowCell(row: row)
                            }
                        }
                    }
                }
            }
            .navigationTitle("방송 실적")
            .navigationDestination(for: SlotPnl.self) { BroadcastDetailView(row: $0) }
            .refreshable { await model.fetch() }
            .task { await model.fetch() }
            .overlay { if model.loading && model.rows.isEmpty { ProgressView() } }
        }
    }
}

struct BroadcastRowCell: View {
    let row: SlotPnl

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Text(row.broadcastDate.suffix(5)).font(.caption).foregroundStyle(.secondary)
                Text(row.channelNameKo).font(.subheadline).bold()
                Text(row.commissionModel).font(.caption2)
                    .padding(.horizontal, 4).background(.quaternary, in: Capsule())
                Spacer()
                Text(row.stage == nil ? "계획" : row.formattedProfit)
                    .font(.subheadline).monospacedDigit()
                    .foregroundStyle((row.operatingProfit ?? 0) < 0 ? .red : .primary)
            }
            HStack {
                Text(row.productNameKo).font(.caption)
                Spacer()
                if let a = row.achievementRate {
                    Text("달성 \(Int((a * 100).rounded()))%").font(.caption)
                        .foregroundStyle(a >= 1 ? .green : .secondary)
                }
            }
        }
    }
}
