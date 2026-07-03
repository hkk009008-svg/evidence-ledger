import Foundation

enum AppConfig {
    private static nonisolated(unsafe) let dict: [String: Any] = {
        guard let url = Bundle.main.url(forResource: "Config", withExtension: "plist"),
              let data = try? Data(contentsOf: url),
              let plist = try? PropertyListSerialization.propertyList(from: data, format: nil),
              let dict = plist as? [String: Any] else {
            fatalError("Config.plist 누락 — Config.sample.plist를 복사해 채우세요")
        }
        return dict
    }()

    static var supabaseURL: URL { URL(string: dict["SUPABASE_URL"] as! String)! }
    static var anonKey: String { dict["SUPABASE_ANON_KEY"] as! String }
}
