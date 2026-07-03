import SwiftUI

@main
struct EvidenceLedgerApp: App {
    @State private var isAuthenticated = false

    var body: some Scene {
        WindowGroup {
            Group {
                if isAuthenticated {
                    ContentTabs()
                } else {
                    LoginView()
                }
            }
            .task {
                // T15 review fix: session-driven — .signedOut must flip isAuthenticated false.
                for await state in Supa.client.auth.authStateChanges {
                    isAuthenticated = state.session != nil
                }
            }
        }
    }
}

/// Task 16 replaces the placeholder tabs with real views.
struct ContentTabs: View {
    var body: some View {
        Text("로그인 완료")
    }
}
