import Foundation
import Supabase

@MainActor
@Observable
final class BroadcastListModel {
    var rows: [SlotPnl] = []
    var errorMessage: String?
    var loading = false

    var byMonth: [(month: String, rows: [SlotPnl])] {
        Dictionary(grouping: rows, by: \.monthKey)
            .sorted { $0.key > $1.key }
            .map { (month: $0.key, rows: $0.value.sorted { $0.broadcastDate > $1.broadcastDate }) }
    }

    func fetch() async {
        loading = true
        defer { loading = false }
        do {
            let data = try await Supa.client
                .schema("biz")
                .from("slot_pnl")
                .select()
                .order("broadcast_date", ascending: false)
                .execute()
                .data
            rows = try JSONDecoder.postgrest.decode([SlotPnl].self, from: data)
            errorMessage = nil
        } catch is CancellationError {
            return   // tab switch / interrupted refresh — not a failure (defer resets loading)
        } catch let urlError as URLError where urlError.code == .cancelled {
            return   // supabase-swift surfaces mid-flight URLSession cancellation as URLError.cancelled
        } catch {
            errorMessage = "불러오기 실패: \(error.localizedDescription)"
        }
    }
}
