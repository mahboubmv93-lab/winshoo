import UIKit

@main
class AppDelegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?

    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let w = UIWindow(frame: UIScreen.main.bounds)
        w.backgroundColor = WebViewController.bg
        w.rootViewController = WebViewController()
        w.makeKeyAndVisible()
        window = w
        if let url = launchOptions?[.url] as? URL { WebViewController.pendingURL = url }
        return true
    }

    // Sibapp sends the buyer back with winshoo://?purchase_id=...
    func application(_ app: UIApplication, open url: URL, options: [UIApplication.OpenURLOptionsKey: Any] = [:]) -> Bool {
        (window?.rootViewController as? WebViewController)?.handle(url: url)
        return true
    }
}
