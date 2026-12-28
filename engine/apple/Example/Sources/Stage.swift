import AvatarEngine
import QuartzCore
import SwiftUI

/// What changes with every frame, apart from `Stage` so that the lists are not made again 60 times a second.
final class FrameState: ObservableObject {
    @Published var picture: CGImage?
    @Published var frame = 0
    @Published var frameMs = 0.0
}

func errorMessage(_ error: Error) -> String {
    switch error as? MobileError {
    case .Refused(let message), .Engine(let message), .Gpu(let message): return message
    case nil: return "오류 (\(error.localizedDescription))"
    }
}

/// A motion as the studio lists it (motions.json, engine/scripts/example-bundle.sh).
struct MotionName: Decodable { let id: String; let group: String; let label: String }

/// One avatar: what it wears, the motion it plays, and its drawing on the GPU (a Metal layer) or the CPU (a picture).
final class Stage: ObservableObject {
    @Published private(set) var selection: Selection = ["top": "top003", "bottom": "bottom001"]
    @Published var v2 = true { didSet { if v2 != oldValue { dress() } } }
    @Published private(set) var groups: [(name: String, motions: [MotionName])] = []
    @Published private(set) var motion = MotionName(id: "", group: "", label: "")
    /// the motion's length (frames at 30 a second)
    @Published private(set) var frames = 0
    /// every motion after the other; off: the motion picked, over and over
    @Published var all = false
    @Published private(set) var notes: [String] = []
    @Published private(set) var error: String?
    @Published private(set) var onGPU = false
    @Published var preferCPU = false { didSet { updateRenderer() } }

    let screen = FrameState()
    private(set) var wardrobe: Wardrobe?
    private var names: [String: [MotionName]] = [:]
    private var motions: [MotionName] = []
    private var face: Face?
    private var time = 0.0, began = 0.0, length = 0.0, last = Date()
    private var gpu: GpuContext?
    /// The GPU frames are drawn on a thread of their own: taking a layer's next drawable waits for the display.
    private let renderQueue = DispatchQueue(label: "dev.avatar.gpu-frames", qos: .userInteractive)
    private var rendering = false, paused = false
    private var costs: [Double] = []

    var gpuReady: Bool { gpu != nil }

    init() {
        do {
            let root = try Self.resource("bundle")
            var files: [String: Data] = [:]
            // (the engine reads parts v1's files here; v2/ is the wardrobe's)
            for case let url as URL in FileManager.default.enumerator(at: root, includingPropertiesForKeys: nil)! where url.pathExtension == "json" {
                let name = url.standardizedFileURL.path.dropFirst(root.standardizedFileURL.path.count + 1)
                if !name.hasPrefix("v2/") { files[String(name)] = try Data(contentsOf: url) }
            }
            wardrobe = try Wardrobe(bundle: AvatarBundle(files: files), root: root)
            names = try JSONDecoder().decode([String: [MotionName]].self, from: Data(contentsOf: Self.resource("motions.json")))
            do { gpu = try GpuContext() } catch { print("no gpu, drawing on the cpu:", errorMessage(error)) }
            updateRenderer()
            dress()
        } catch {
            self.error = errorMessage(error)
        }
    }

    private static func resource(_ name: String) throws -> URL {
        guard let url = Bundle.main.url(forResource: name, withExtension: nil)
        else { throw NSError(domain: "AvatarExample", code: 1, userInfo: [NSLocalizedDescriptionKey: "\(name)이 앱 리소스에 없다"]) }
        return url
    }

    // MARK: what it wears

    /// The background worn (the catalog's "#rrggbb").
    var background: Color {
        guard let wardrobe, let id = wardrobe.worn("background_palette", in: selection),
              let hex = wardrobe.catalog.slots["background_palette"]?.items.first(where: { $0.id == id })?.palette?["color"],
              let rgb = UInt32(hex.dropFirst(), radix: 16) else { return .white }
        return Color(red: Double(rgb >> 16 & 255) / 255, green: Double(rgb >> 8 & 255) / 255, blue: Double(rgb & 255) / 255)
    }

    /// `item` on, or off when it is worn already.
    func pick(_ item: String, for slot: String) {
        guard let wardrobe else { return }
        selection = wardrobe.picking(wardrobe.worn(slot, in: selection) == item ? nil : item, for: slot, in: selection)
        dress()
    }

    func shuffle() {
        guard let wardrobe else { return }
        selection = wardrobe.shuffled(selection)
        dress()
    }

    /// A new engine for the selection, taken up in the middle of the motion being played.
    private func dress() {
        guard let wardrobe else { return }
        do {
            let dressed = try wardrobe.dress(selection, v2: v2)
            let engine = dressed.engine
            engine.setTransparent(on: true)  // (the screen paints the background, out to its edges)
            (notes, error) = (dressed.notes, nil)
            let had = Set(engine.motionNames())
            // (an outfit without parts v2 plays the motions of parts v1; what the studio's list does not name comes last)
            let listed = (names[had.contains("st_idle") ? "v2" : "v1"] ?? []).filter { had.contains($0.id) }
            motions = listed + had.subtracting(listed.map(\.id)).sorted().map { MotionName(id: $0, group: "그 밖", label: $0) }
            var order: [String] = []
            for m in motions where !order.contains(m.group) { order.append(m.group) }
            groups = order.map { group in (group, motions.filter { $0.group == group }) }
            engine.seek(seconds: time)
            if let face { face.engine = engine } else { face = Face(engine: engine) }
            if had.contains(motion.id) { start(blend: 0) } else if let first = motions.first { play(first, blend: 0) }
        } catch {
            self.error = errorMessage(error)  // (the avatar stays as it was)
        }
    }

    // MARK: its motion

    func play(_ motion: MotionName, blend: Double = 0.2) {
        self.motion = motion
        began = time
        start(blend: blend)
    }

    private func start(blend: Double) {
        guard let engine = face?.engine else { return }
        do {
            try engine.playMotion(name: motion.id, at: began, blend: blend)
            length = engine.motionDuration(name: motion.id) ?? 0
            frames = Int((length * 30).rounded())
        } catch { self.error = errorMessage(error) }
    }

    // MARK: drawing

    func resume() { (last, paused) = (Date(), false) }

    /// No GPU work while the app is not in the foreground: Metal refuses it in the background.
    func pause() {
        paused = true
        renderQueue.sync {}  // a frame being drawn ends before the app leaves the foreground
    }

    private func updateRenderer() {
        let wanted = gpuReady && !preferCPU
        if !wanted { face?.detach() }
        if onGPU != wanted { onGPU = wanted }
        costs = []
    }

    func attach(_ layer: CAMetalLayer, size: CGSize) {
        guard let gpu, onGPU, let face else { return }
        do { try face.attach(gpu, layer: layer, size: size) } catch { gpuFailed(error) }
    }

    func detach(_ layer: CAMetalLayer) { face?.detach(layer) }

    /// The CPU draws from the next frame on, for the rest of the run.
    private func gpuFailed(_ error: Error) {
        self.error = "GPU 실패, CPU로 그림: \(errorMessage(error))"
        gpu = nil
        updateRenderer()
    }

    /// A frame of the display: the clock goes on (at most 0.1 s: a time in the background does not count).
    func frame() {
        guard let face, !paused else { return }
        let now = Date()
        time += min(max(now.timeIntervalSince(last), 0), 0.1)
        last = now
        if time >= began + length, let at = motions.firstIndex(where: { $0.id == motion.id }) {
            play(all ? motions[(at + 1) % motions.count] : motion)
        }
        let shown = min(Int((time - began) * 30), frames)
        if screen.frame != shown { screen.frame = shown }
        if onGPU { return drawOnGPU(face) }
        let started = CACurrentMediaTime()
        face.seek(time)
        if face.drawOnCPU() { screen.picture = face.picture() }
        took(started)
    }

    /// Posed and drawn on the render thread; a frame still being drawn: this one is left out.
    private func drawOnGPU(_ face: Face) {
        guard !rendering, let surface = face.surface else { return }
        let (engine, seconds) = (face.engine, time)
        rendering = true
        renderQueue.async { [weak self] in
            let started = CACurrentMediaTime()
            let outcome = Result { engine.seek(seconds: seconds); _ = try surface.draw(engine: engine) }
            let ended = CACurrentMediaTime()
            DispatchQueue.main.async {
                guard let self else { return }
                self.rendering = false
                switch outcome {
                case .success: self.took(started, ended)
                case .failure(let error): if self.onGPU { self.gpuFailed(error) }
                }
            }
        }
    }

    private func took(_ started: Double, _ ended: Double = CACurrentMediaTime()) {
        costs.append((ended - started) * 1000)
        guard costs.count >= 30 else { return }
        screen.frameMs = costs.reduce(0, +) / Double(costs.count)
        costs = []
    }
}
