import SwiftUI

struct LoginView: View {
    @State private var email = ""
    @State private var password = ""
    @State private var errorMessage: String?
    @State private var busy = false

    var body: some View {
        NavigationStack {
            Form {
                Section("증거원장 로그인") {
                    TextField("이메일", text: $email)
                        .textInputAutocapitalization(.never)
                        .keyboardType(.emailAddress)
                    SecureField("비밀번호", text: $password)
                }
                if let errorMessage {
                    Text(errorMessage).foregroundStyle(.red)
                }
                Button(busy ? "확인 중…" : "로그인") {
                    Task { await signIn() }
                }
                .disabled(busy || email.isEmpty || password.isEmpty)
            }
            .navigationTitle("증거원장")
        }
    }

    private func signIn() async {
        busy = true
        defer { busy = false }
        do {
            // On success the auth stream emits .signedIn, which flips isAuthenticated (T15 review fix).
            _ = try await Supa.client.auth.signIn(email: email, password: password)
        } catch {
            errorMessage = "로그인 실패: \(error.localizedDescription)"
        }
    }
}
