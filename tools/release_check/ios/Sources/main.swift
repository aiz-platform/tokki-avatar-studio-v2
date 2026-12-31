import UIKit
import Lottie
// (a hair past the frame: held right on it, Core Animation still shows a shape that ends there)
// <Documents>/in/*.json|*.lottie and frames.json {"file": [frame, ...]} -> <Documents>/out/<file>.<engine>.<frame>.png and report.json
final class Log: @unchecked Sendable { static var lines: [String] = [] }
final class Delegate: UIResponder, UIApplicationDelegate {
    var window: UIWindow?
    func application(_ a: UIApplication, didFinishLaunchingWithOptions o: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        let w = UIWindow(frame: UIScreen.main.bounds); w.rootViewController = UIViewController(); w.rootViewController!.view.backgroundColor = .white
        w.makeKeyAndVisible(); window = w
        LottieLogger.shared = LottieLogger(assert: { c, m, _, _ in if !c() { Log.lines.append("assert " + m()) } }, assertionFailure: { m, _, _ in Log.lines.append("fail " + m()) }, warn: { m, _, _ in Log.lines.append("warn " + m()) }, info: { m in })
        Task { @MainActor in await self.run() }
        return true
    }
    @MainActor func run() async {
        let docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0], dir = docs.appendingPathComponent("in"), out = docs.appendingPathComponent("out")
        try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)
        let frames = try! JSONDecoder().decode([String: [Double]].self, from: Data(contentsOf: dir.appendingPathComponent("frames.json")))
        var report: [String: Any] = [:]
        let host = window!.rootViewController!.view!
        for (name, at) in frames.sorted(by: { $0.key < $1.key }) {
            var row: [String: Any] = [:]
            let url = dir.appendingPathComponent(name), t0 = CACurrentMediaTime(); var anim: LottieAnimation?
            if name.hasSuffix(".lottie") { anim = try? await DotLottieFile.loadedFrom(filepath: url.path).animations.first?.animation }
            else { anim = LottieAnimation.filepath(url.path) }
            guard let anim else { report[name] = ["error": "not read"]; continue }
            row["load_ms"] = (CACurrentMediaTime() - t0) * 1000
            for (kind, engine) in [("ca", RenderingEngineOption.specific(.coreAnimation)), ("main", .specific(.mainThread)), ("auto", .automatic)] {
                Log.lines = []
                let t1 = CACurrentMediaTime()
                let v = LottieAnimationView(animation: anim, configuration: LottieConfiguration(renderingEngine: engine))
                v.frame = CGRect(x: 0, y: 60, width: 300, height: 420); v.contentMode = .scaleAspectFit; v.backgroundColor = .white; host.addSubview(v)
                v.currentFrame = at[0]; v.layoutIfNeeded()
                try? await Task.sleep(nanoseconds: 60_000_000)
                row[kind + "_setup_ms"] = (CACurrentMediaTime() - t1) * 1000 - 60
                row[kind + "_engine"] = "\(String(describing: v.currentRenderingEngine))"
                if kind != "auto" { for f in at {
                    v.currentFrame = f + 0.05; v.forceDisplayUpdate(); CATransaction.flush()
                    try? await Task.sleep(nanoseconds: 40_000_000)
                    let fm = UIGraphicsImageRendererFormat(); fm.scale = 1
                    let img = UIGraphicsImageRenderer(size: v.bounds.size, format: fm).image { _ in v.drawHierarchy(in: v.bounds, afterScreenUpdates: true) }
                    try? img.pngData()!.write(to: out.appendingPathComponent("\(name).\(kind).\(Int(f)).png"))
                } } else {
                    // played as an app does: how many frames the display got in the time of the motion
                    var ticks = 0, slow = 0; var last = CACurrentMediaTime()
                    let l = Ticker { let n = CACurrentMediaTime(); ticks += 1; if n - last > 0.0251 { slow += 1 }; last = n }
                    let t = CACurrentMediaTime()
                    let done: Bool = await withCheckedContinuation { c in v.play { c.resume(returning: $0) } }
                    l.stop(); row["played"] = done; row["play_s"] = CACurrentMediaTime() - t; row["ticks"] = ticks; row["late_ticks"] = slow
                }
                row[kind + "_log"] = Log.lines; v.removeFromSuperview()
            }
            report[name] = row
        }
        try! JSONSerialization.data(withJSONObject: report, options: [.prettyPrinted, .sortedKeys]).write(to: docs.appendingPathComponent("report.json"))
        print("PROBE DONE"); exit(0)
    }
}
final class Ticker: NSObject { let f: () -> Void; var l: CADisplayLink!
    init(_ f: @escaping () -> Void) { self.f = f; super.init(); l = CADisplayLink(target: self, selector: #selector(t)); l.add(to: .main, forMode: .common) }
    @objc func t() { f() }; func stop() { l.invalidate() } }
UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(Delegate.self))
