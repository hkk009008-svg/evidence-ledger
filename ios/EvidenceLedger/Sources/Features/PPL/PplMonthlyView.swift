import SwiftUI
import Supabase

struct PplMonthlyView: View {
    @State private var rows: [PplMonthly] = []
    @State private var errorMessage: String?

    var body: some View {
        NavigationStack {
            List {
                if let errorMessage { Text(errorMessage).foregroundStyle(.red) }
                ForEach(rows) { r in
                    VStack(alignment: .leading, spacing: 2) {
                        Text(String(r.month.prefix(7)).replacingOccurrences(of: "-", with: "년 ") + "월")
                            .font(.subheadline).bold()
                        HStack {
                            Text("지급 \(KRW.compact(r.paidTotal))").font(.caption)
                            Text("안분 \(KRW.compact(r.allocTotal))").font(.caption)
                            Spacer()
                            Text("차이 \(KRW.compact(r.diff, signed: true))").font(.caption)
                                .foregroundStyle(abs(r.diff) > 0 ? .orange : .secondary)
                        }
                    }
                }
            }
            .navigationTitle("PPL 월별")
            .task { await fetch() }
            .refreshable { await fetch() }
        }
    }

    private func fetch() async {
        do {
            let data = try await Supa.client.schema("biz").from("ppl_monthly")
                .select().order("month", ascending: false).execute().data
            rows = try JSONDecoder.postgrest.decode([PplMonthly].self, from: data)
            errorMessage = nil
        } catch is CancellationError {
            return   // tab switch / interrupted refresh — not a failure
        } catch let urlError as URLError where urlError.code == .cancelled {
            return   // supabase-swift surfaces mid-flight URLSession cancellation as URLError.cancelled
        } catch {
            errorMessage = "불러오기 실패: \(error.localizedDescription)"
        }
    }
}
