import AvatarEngine
import Foundation
import ImageIO
import UniformTypeIdentifiers

/// `-check-dress`: every item of the catalog put on by the rules, then random changes of a look, each on parts v2: the
/// clothes and the random looks in every motion, what is no clothes in a few (`few`); what is wrong goes to the log and to Documents/dress_check.txt, some pictures to Documents/dress_check/.
/// For checking from the console, without looking at the screen (about a minute on a Mac; build with
/// SWIFT_OPTIMIZATION_LEVEL=-O, the pictures are compared here pixel by pixel).
enum WardrobeCheck {
    private static let size = (width: 200, height: 280)
    private static let randomLooks = 60
    private static let clothes = ["default", "top/", "bottom/", "shoes/", "socks/", "setup/", "spitem/", "random"]
    private static let few = ["idle", "st_wave", "auto_think", "auto_celebrate", "squat", "dance_combo"]

    private final class Log {
        private let lock = NSLock()
        private(set) var wrong: [String] = [], notes: [String: Int] = [:], still: [String: Int] = [:], dress: [Double] = [], draw: [(Double, String)] = []
        func add(_ work: (Log) -> Void) { lock.lock(); work(self); lock.unlock() }
        func wrong(_ what: String) { wrong.append(what) }
        func note(_ what: String) { notes[what, default: 0] += 1 }
        func still(_ motion: String) { still[motion, default: 0] += 1 }
        func timed(dress ms: Double) { dress.append(ms) }
        func timed(draw ms: Double, _ name: String) { draw.append((ms, name)) }
    }

    static func run(_ wardrobe: Wardrobe) {
        let started = Date(), log = Log()
        let slots = wardrobe.tabs.map(\.slot)
        var looks: [(name: String, selection: Selection)] = [("default", wardrobe.picking(nil, for: "shoes", in: [:]))]
        for slot in slots {
            for item in wardrobe.catalog.slots[slot]?.items ?? [] { looks.append(("\(slot)/\(item.id)", wardrobe.picking(item.id, for: slot, in: [:]))) }
        }
        let single = looks.count
        // one look changed over and over, as a user does: it must never hold two outfits at once
        var selection: Selection = [:]
        for k in 0..<randomLooks {
            selection = wardrobe.shuffled(selection)
            let worn = ["setup", "spitem", "shoes", "socks"].filter { wardrobe.worn($0, in: selection) != nil }
            if worn.contains("spitem") && worn.count > 1 || worn.contains("setup") && worn.count > 1 { log.wrong("random \(k): worn together: \(worn)") }
            looks.append(("random \(k) " + selection.filter { !$0.value.isEmpty }.map { "\($0.key)=\($0.value)" }.sorted().joined(separator: " "), selection))
        }
        DispatchQueue.concurrentPerform(iterations: looks.count) { k in check(looks[k], wardrobe, log) }
        pictures(looks, single, wardrobe)

        let draws = log.draw.sorted { $0.0 > $1.0 }, dresses = log.dress.sorted()
        var lines = ["catalog \(wardrobe.catalog.version): \(single) looks of one item, \(randomLooks) random; \(draws.count) frames drawn",
                     String(format: "dress ms: middle %.1f, longest %.1f", dresses[dresses.count / 2], dresses.last ?? 0),
                     String(format: "draw ms (%dx%d, all cores busy): middle %.1f, longest %.1f %@", size.width, size.height, draws[draws.count / 2].0, draws[0].0, draws[0].1)]
        lines += speed(looks.filter { ["default", "bottom/bottom011", "setup/setup017", "setup/setup053"].contains($0.name) }, wardrobe)
        lines += log.notes.sorted { $0.key < $1.key }.map { "not as chosen: \($0.key) (\($0.value) looks)" }
        lines += log.still.sorted { $0.key < $1.key }.map { "looks as at rest in its middle: \($0.key) (\($0.value) looks)" }
        lines += log.wrong.sorted().map { "WRONG \($0)" }
        lines.append(String(format: "dress check done: %d wrong, %.0f s", log.wrong.count, Date().timeIntervalSince(started)))
        lines.forEach { print($0) }
        try? lines.joined(separator: "\n").write(to: documents.appendingPathComponent("dress_check.txt"), atomically: true, encoding: .utf8)
    }

    @MainActor static func runIfAsked(_ stage: Stage) {
        guard ProcessInfo.processInfo.arguments.contains("-check-dress"), let wardrobe = stage.wardrobe else { return }
        screen(stage)
        Task { @MainActor in
            // the display goes on by itself: on the GPU again, where there is one
            try? await Task.sleep(nanoseconds: 3_000_000_000)
            let line = String(format: "display: %@, %.1f ms a frame%@", stage.onGPU ? "gpu" : "cpu", stage.screen.frameMs, stage.screen.frameMs > 0 && stage.error == nil ? "" : " WRONG \(stage.error ?? "nothing drawn")")
            print(line)
            try? line.write(to: documents.appendingPathComponent("dress_display.txt"), atomically: true, encoding: .utf8)
            await Task.detached { run(wardrobe) }.value
        }
    }

    /// The screen's own way: every motion of the studio's lists played, and clothes changed in the middle of a motion.
    @MainActor private static func screen(_ stage: Stage) {
        var lines: [String] = []
        stage.preferCPU = true
        for v2 in [false, true] {
            stage.v2 = v2
            for motion in stage.groups.flatMap(\.motions) {
                stage.play(motion)
                stage.frame()
                if stage.motion.id != motion.id || stage.error != nil || stage.frames == 0 { lines.append("WRONG screen \(motion.id): \(stage.error ?? "not played")") }
            }
            lines.append("parts \(v2 ? "v2" : "v1"): " + stage.groups.map { "\($0.name) \($0.motions.count)" }.joined(separator: ", "))
        }
        for k in 0..<200 {
            if let dance = stage.groups.flatMap(\.motions).first(where: { $0.id == "dance_combo" }) { stage.play(dance) }
            let before = stage.motion.id
            stage.shuffle()
            stage.frame()
            if let error = stage.error { lines.append("WRONG screen \(k): \(error)") }
            if stage.screen.picture == nil { lines.append("WRONG screen \(k): no picture") }
            if stage.motion.id != before, before != "idle", !stage.notes.contains(where: { $0.contains("v1으로 그림") }) { lines.append("WRONG screen \(k): the motion stopped") }
        }
        stage.preferCPU = false
        lines.append("screen check done")
        lines.forEach { print($0) }
        try? lines.joined(separator: "\n").write(to: documents.appendingPathComponent("dress_screen.txt"), atomically: true, encoding: .utf8)
    }

    /// ms a frame at the size of the example's avatars, one avatar at a time: parts v1 and v2 waving.
    private static func speed(_ looks: [(name: String, selection: Selection)], _ wardrobe: Wardrobe) -> [String] {
        looks.compactMap { look -> String? in
            let ms = [(false, "wave"), (true, "st_wave")].map { v2, motion -> Double in
                guard let engine = try? wardrobe.dress(look.selection, v2: v2).engine, (try? engine.playMotion(name: motion, at: 0, blend: 0)) != nil else { return -1 }
                let started = Date()
                for k in 0..<30 { engine.seek(seconds: Double(k) / 30); _ = engine.render(width: 545, height: 763) }
                return Date().timeIntervalSince(started) * 1000 / 30
            }
            return String(format: "ms a frame, 545x763, one avatar: %@ v1 %.1f, v2 %.1f", look.name, ms[0], ms[1])
        }
    }

    private static func check(_ look: (name: String, selection: Selection), _ wardrobe: Wardrobe, _ log: Log) {
        do {
            let started = Date()
            let dressed = try wardrobe.dress(look.selection, v2: true)
            let ms = Date().timeIntervalSince(started) * 1000
            log.add { log in log.timed(dress: ms); dressed.notes.forEach(log.note) }
            let engine = dressed.engine
            func drawn(_ name: String, at seconds: Double) -> Data {
                engine.seek(seconds: seconds)
                let started = Date()
                let frame = engine.render(width: UInt32(size.width), height: UInt32(size.height))
                let ms = Date().timeIntervalSince(started) * 1000
                log.add { $0.timed(draw: ms, "\(name) \(look.name)") }
                return frame
            }
            engine.setTransparent(on: true)
            for name in clothes.contains(where: look.name.hasPrefix) ? engine.motionNames() : few.filter(engine.motionNames().contains) {
                guard let length = engine.motionDuration(name: name) else { continue }
                try engine.playMotion(name: name, at: 0, blend: 0)
                let after = length + 0.01
                let middle = drawn(name, at: length * 0.45), end = drawn(name, at: after)
                if engine.playing() { log.add { $0.wrong("\(look.name) \(name): still playing after its end") } }
                // (its first frame at the same moment of the clock: a tail, or the rain on an umbrella, goes on by the clock)
                try engine.playMotion(name: name, at: after, blend: 0)
                let first = drawn(name, at: after)
                // (a standing avatar covers far more than a twentieth of the picture)
                for (when, frame) in [("first", first), ("middle", middle), ("last", end)] where covered(frame) < 0.05 {
                    log.add { $0.wrong("\(look.name) \(name): nothing drawn on its \(when) frame") }
                }
                if apart(first, end) > 0.01 { log.add { $0.wrong(String(format: "%@ %@: does not come back to rest (%.1f%%)", look.name, name, apart(first, end) * 100)) } }
                if apart(first, middle) == 0 { log.add { $0.still(name) } }
            }
        } catch {
            log.add { $0.wrong("\(look.name): \(errorMessage(error))") }
        }
    }

    /// the share of the picture that is painted
    private static func covered(_ frame: Data) -> Double {
        frame.withUnsafeBytes { bytes in
            var n = 0, i = 3
            while i < bytes.count { if bytes[i] > 0 { n += 1 }; i += 4 }
            return Double(n * 4) / Double(max(bytes.count, 1))
        }
    }

    /// the share of the pixels that are plainly another colour
    private static func apart(_ a: Data, _ b: Data) -> Double {
        if a == b { return 0 }
        return a.withUnsafeBytes { a in b.withUnsafeBytes { b in
            var n = 0, i = 0
            let count = min(a.count, b.count)
            while i < count {
                if abs(Int(a[i]) - Int(b[i])) > 24 || abs(Int(a[i + 1]) - Int(b[i + 1])) > 24 || abs(Int(a[i + 2]) - Int(b[i + 2])) > 24 || abs(Int(a[i + 3]) - Int(b[i + 3])) > 24 { n += 1 }
                i += 4
            }
            return Double(n * 4) / Double(max(count, 1))
        } }
    }

    /// Sheets to look at: a look a row, a motion a column (a quarter in: a squat is down there).
    private static func pictures(_ looks: [(name: String, selection: Selection)], _ single: Int, _ wardrobe: Wardrobe) {
        let folder = documents.appendingPathComponent("dress_check")
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let named = ["default", "top/top035", "bottom/bottom012", "shoes/shoes002", "setup/setup017", "setup/setup036", "setup/setup060", "spitem/spitem001"]
        let sheets = [("items", looks.filter { named.contains($0.name) }), ("random", Array(looks[single...].prefix(8)))]
        for (name, rows) in sheets {
            guard let canvas = CGContext(data: nil, width: size.width * few.count, height: size.height * rows.count, bitsPerComponent: 8, bytesPerRow: 0,
                                         space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { continue }
            for (y, row) in rows.enumerated() {
                guard let engine = try? wardrobe.dress(row.selection, v2: true).engine else { continue }
                for (x, motion) in few.enumerated() {
                    guard let length = engine.motionDuration(name: motion), (try? engine.playMotion(name: motion, at: 0, blend: 0)) != nil else { continue }
                    engine.seek(seconds: length * 0.25)
                    let frame = engine.render(width: UInt32(size.width), height: UInt32(size.height))
                    guard let provider = CGDataProvider(data: frame as CFData),
                          let image = CGImage(width: size.width, height: size.height, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: size.width * 4,
                                              space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.premultipliedLast.rawValue),
                                              provider: provider, decode: nil, shouldInterpolate: false, intent: .defaultIntent) else { continue }
                    canvas.draw(image, in: CGRect(x: x * size.width, y: (rows.count - 1 - y) * size.height, width: size.width, height: size.height))
                }
            }
            guard let image = canvas.makeImage(),
                  let file = CGImageDestinationCreateWithURL(folder.appendingPathComponent("\(name).png") as CFURL, UTType.png.identifier as CFString, 1, nil) else { continue }
            CGImageDestinationAddImage(file, image, nil)
            CGImageDestinationFinalize(file)
        }
    }

    private static var documents: URL { FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0] }
}
