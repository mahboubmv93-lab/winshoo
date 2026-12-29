import UIKit
import WebKit

/// WinShoo: full-screen WKWebView wrapper for https://www.winshoo.ir (Sibapp build).
class WebViewController: UIViewController, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
    static let home = URL(string: "https://www.winshoo.ir/")!
    static let bg = UIColor(red: 11/255, green: 7/255, blue: 8/255, alpha: 1)
    static var pendingURL: URL?
    var web: WKWebView!
    let bar = UIProgressView(progressViewStyle: .bar)
    var loaded = false
    var obs: NSKeyValueObservation?

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func loadView() {
        let cfg = WKWebViewConfiguration()
        cfg.limitsNavigationsToAppBoundDomains = true   // lets the site's service worker run (offline games)
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.websiteDataStore = .default()
        let ver = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0"
        cfg.applicationNameForUserAgent = "WinShooApp/\(ver) iOS Sibapp"
        let uc = WKUserContentController()
        uc.add(self, name: "sibapp")
        // window.WinShooSibapp.buy(packageId, hostId) opens Sibapp's purchase page
        let js = "window.WinShooSibapp={buy:function(p,h){window.webkit.messageHandlers.sibapp.postMessage({pkg:String(p),payload:String(h||'')})}};"
        uc.addUserScript(WKUserScript(source: js, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        cfg.userContentController = uc
        web = WKWebView(frame: .zero, configuration: cfg)
        web.isOpaque = false
        web.backgroundColor = Self.bg
        web.scrollView.backgroundColor = Self.bg
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.allowsBackForwardNavigationGestures = true
        web.navigationDelegate = self
        web.uiDelegate = self
        let root = UIView()
        root.backgroundColor = Self.bg
        root.addSubview(web)
        root.addSubview(bar)
        web.translatesAutoresizingMaskIntoConstraints = false
        bar.translatesAutoresizingMaskIntoConstraints = false
        bar.progressTintColor = UIColor(red: 229/255, green: 25/255, blue: 43/255, alpha: 1)
        NSLayoutConstraint.activate([
            web.topAnchor.constraint(equalTo: root.safeAreaLayoutGuide.topAnchor),
            web.bottomAnchor.constraint(equalTo: root.bottomAnchor),
            web.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            bar.topAnchor.constraint(equalTo: root.safeAreaLayoutGuide.topAnchor),
            bar.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            bar.trailingAnchor.constraint(equalTo: root.trailingAnchor),
        ])
        view = root
        obs = web.observe(\.estimatedProgress) { [weak self] w, _ in
            self?.bar.progress = Float(w.estimatedProgress)
            self?.bar.isHidden = w.estimatedProgress >= 1
        }
        let rc = UIRefreshControl()
        rc.tintColor = .white
        rc.addTarget(self, action: #selector(reload(_:)), for: .valueChanged)
        web.scrollView.refreshControl = rc
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        if let u = Self.pendingURL, isOurs(u) { Self.pendingURL = nil; web.load(URLRequest(url: u)) }
        else { web.load(URLRequest(url: Self.home)) }
    }

    @objc func reload(_ rc: UIRefreshControl) {
        if web.url == nil || web.url?.host == nil { web.load(URLRequest(url: Self.home)) } else { web.reload() }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { rc.endRefreshing() }
    }

    func isOurs(_ u: URL) -> Bool {
        guard u.scheme == "https", let h = u.host else { return false }
        return h == "www.winshoo.ir" || h == "winshoo.ir"
    }

    // MARK: Sibapp in-app purchase
    func userContentController(_ uc: WKUserContentController, didReceive m: WKScriptMessage) {
        guard m.name == "sibapp", isOurs(m.frameInfo.request.url ?? Self.home), let d = m.body as? [String: Any] else { return }
        if let done = d["done"] as? String {
            if UserDefaults.standard.string(forKey: "sibappPurchase") == done { UserDefaults.standard.removeObject(forKey: "sibappPurchase") }
            return
        }
        guard let pkg = d["pkg"] as? String, !pkg.isEmpty else { return }
        let payload = (d["payload"] as? String) ?? ""
        var c = URLComponents()
        c.scheme = "sibapp"; c.host = "package_purchase"
        c.queryItems = [URLQueryItem(name: "package", value: pkg), URLQueryItem(name: "developer_payload", value: payload)]
        guard let u = c.url else { return }
        UIApplication.shared.open(u, options: [:]) { ok in
            if !ok { self.js("window.wsSibappMissing&&wsSibappMissing()") }
        }
    }

    func handle(url: URL) {
        if url.scheme == "winshoo" {
            let id = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "purchase_id" }?.value ?? ""
            let safe = id.filter { $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }
            if safe.isEmpty { return }
            UserDefaults.standard.set(safe, forKey: "sibappPurchase")
            deliverPurchase()
        } else if isOurs(url) {
            web.load(URLRequest(url: url))
        }
    }

    func deliverPurchase() {
        guard loaded, let id = UserDefaults.standard.string(forKey: "sibappPurchase") else { return }
        // the page answers with {done: id} once the server has registered it; until then it is retried on each load
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
            self.web.evaluateJavaScript("window.wsSibappDone&&wsSibappDone('\(id)');0", completionHandler: nil)
        }
    }

    func js(_ s: String) { web.evaluateJavaScript(s, completionHandler: nil) }

    // MARK: Navigation: our site stays in the app; tel:, aparat, instagram, ... open outside
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let u = a.request.url else { return decisionHandler(.cancel) }
        if u.scheme == "about" || u.scheme == "blob" || u.scheme == "data" || isOurs(u) { return decisionHandler(.allow) }
        if a.targetFrame?.isMainFrame == false && (u.scheme == "https") { return decisionHandler(.allow) }
        UIApplication.shared.open(u, options: [:], completionHandler: nil)
        decisionHandler(.cancel)
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url {
            if isOurs(u) { w.load(URLRequest(url: u)) } else { UIApplication.shared.open(u, options: [:], completionHandler: nil) }
        }
        return nil
    }

    func webView(_ w: WKWebView, didFinish n: WKNavigation!) {
        if w.url?.host != nil { loaded = true; deliverPurchase() }
    }

    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { offline(e) }
    func webView(_ w: WKWebView, didFail n: WKNavigation!, withError e: Error) { offline(e) }

    func offline(_ e: Error) {
        if (e as NSError).code == NSURLErrorCancelled { return }
        let html = "<html dir='rtl'><meta name='viewport' content='width=device-width,initial-scale=1'><body style='background:#0b0708;color:#f5eeee;font-family:-apple-system,sans-serif;text-align:center;padding-top:30vh'><h2 style='color:#e5192b'>وین‌شو</h2><p>اتصال اینترنت برقرار نیست.</p><p><a href='\(Self.home.absoluteString)' style='color:#fff;background:#e5192b;padding:10px 24px;border-radius:10px;text-decoration:none'>تلاش دوباره</a></p></body></html>"
        web.loadHTMLString(html, baseURL: nil)
    }

    // Camera for QR scanning: only for our own site
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(o.host == "www.winshoo.ir" || o.host == "winshoo.ir" ? .grant : .deny)
    }

    // alert / confirm / prompt from the page
    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = UIAlertController(title: nil, message: m, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "باشه", style: .default) { _ in completionHandler() })
        present(a, animated: true)
    }
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = UIAlertController(title: nil, message: m, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "انصراف", style: .cancel) { _ in completionHandler(false) })
        a.addAction(UIAlertAction(title: "تأیید", style: .default) { _ in completionHandler(true) })
        present(a, animated: true)
    }
    func webView(_ w: WKWebView, runJavaScriptTextInputPanelWithPrompt p: String, defaultText d: String?, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (String?) -> Void) {
        let a = UIAlertController(title: nil, message: p, preferredStyle: .alert)
        a.addTextField { $0.text = d }
        a.addAction(UIAlertAction(title: "انصراف", style: .cancel) { _ in completionHandler(nil) })
        a.addAction(UIAlertAction(title: "تأیید", style: .default) { _ in completionHandler(a.textFields?.first?.text) })
        present(a, animated: true)
    }
}
