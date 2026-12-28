import AvatarEngine
import Foundation

/// The catalog as the bundle has it (bundle/catalog.json): what the items list shows and the rules of wearing.
struct AvatarCatalog: Decodable {
    struct Item: Decodable { let id: String; let tags: [String]?; let palette: [String: String]? }
    struct Slot: Decodable { let kind: String; let required: Bool?; let defaultItemId: String?; let items: [Item] }
    struct Label: Decodable { let ko: String? }
    struct Tab: Decodable { let label: Label?; let order: Int?; let slot: String?; let children: [Tab]? }
    struct Rule: Decodable {
        struct When: Decodable { let anySelectedHasTag: [String]? }
        struct Unset: Decodable { let slot: String }
        struct Then: Decodable { let unset: [Unset]? }
        let type: String; let enabled: Bool?; let priority: Int?; let when: When?; let then: Then?
    }
    let version: String
    let slots: [String: Slot]
    let tabs: [Tab]
    let rules: [Rule]
}

/// slot -> item; "" is a slot taken off, a slot not named wears its default (as the engine reads it).
typealias Selection = [String: String]

/// Dresses an avatar as tokki-reactive does: the same rules of wearing (its editor.ts `applySelection`), and the same way
/// to an engine (a new one for every selection); the clothes of parts v2 are then put on it (`wear`).
final class Wardrobe {
    struct Dressed {
        let engine: AvatarEngine
        /// what the bundle does not draw as chosen, in words for the screen (empty: all of it is as chosen)
        let notes: [String]
    }

    let catalog: AvatarCatalog
    private let bundle: AvatarBundle
    private let kit: V2Kit
    private let items: URL

    init(bundle: AvatarBundle, root: URL) throws {
        self.bundle = bundle
        catalog = try JSONDecoder().decode(AvatarCatalog.self, from: Data(contentsOf: root.appendingPathComponent("catalog.json")))
        kit = try V2Kit(file: Data(contentsOf: root.appendingPathComponent("v2/kit.json")))
        items = root.appendingPathComponent("v2/items")
    }

    /// The tabs that list items, a group's own in its place: (name, slot).
    var tabs: [(name: String, slot: String)] {
        func leaves(_ tabs: [AvatarCatalog.Tab]) -> [(name: String, slot: String)] {
            tabs.sorted { ($0.order ?? 0) < ($1.order ?? 0) }.flatMap { tab -> [(name: String, slot: String)] in
                if let children = tab.children, !children.isEmpty { return leaves(children) }
                // (the background and the emoji are not the avatar's)
                guard let slot = tab.slot, slot != "emoji", slot != "background_palette", catalog.slots[slot]?.items.isEmpty == false else { return [] }
                return [(tab.label?.ko ?? slot, slot)]
            }
        }
        return leaves(catalog.tabs)
    }

    func worn(_ slot: String, in selection: Selection) -> String? {
        guard let id = selection[slot] else { return catalog.slots[slot]?.defaultItemId }
        return id.isEmpty ? nil : id
    }

    /// `selection` with `item` put on `slot` (nil: taken off). The rules of the picked item's own tags take other slots
    /// off, then a slot that may not be empty gets its default back.
    func picking(_ item: String?, for slot: String, in selection: Selection) -> Selection {
        var next = selection
        next[slot] = item ?? ""
        if let item, let tags = catalog.slots[slot]?.items.first(where: { $0.id == item })?.tags {
            for rule in catalog.rules where rule.type == "MUTEX_TAG" && rule.enabled != false
                && !Set(rule.when?.anySelectedHasTag ?? []).isDisjoint(with: tags) {
                for off in rule.then?.unset ?? [] { next[off.slot] = "" }
            }
        }
        for (key, slot) in catalog.slots where slot.required == true && (next[key] ?? "").isEmpty {
            if let id = slot.defaultItemId { next[key] = id }
        }
        return next
    }

    /// Any item in every slot (a slot that may be empty is left so half of the time), put on one by one by the rules.
    func shuffled(_ selection: Selection) -> Selection {
        tabs.shuffled().reduce(selection) { worn, tab in
            guard let slot = catalog.slots[tab.slot] else { return worn }
            return picking(slot.required != true && Bool.random() ? nil : slot.items.randomElement()?.id, for: tab.slot, in: worn)
        }
    }

    func dress(_ selection: Selection, v2: Bool) throws -> Dressed {
        let engine = try AvatarEngine(bundle: bundle, selection: selection)
        var notes = engine.missing().sorted().map { "묶음에 없음: \($0)" }
        if v2 {
            let (files, without) = v2Files(selection)
            if let files { engine.wear(body: try WornBody(kit: kit, items: files.map { try Data(contentsOf: $0) })) }
            notes += without
        }
        return Dressed(engine: engine, notes: notes)
    }

    /// The v2 files of the clothes worn (nil: a whole outfit without one, which stays on parts v1), and what has none: the
    /// engine draws the studio's sample shirt, trousers or shoes there.
    private func v2Files(_ selection: Selection) -> (files: [URL]?, without: [String]) {
        // (a one-piece outfit or an item over the whole body is all there is: the default underwear under it is hidden)
        for slot in ["spitem", "setup"] {
            guard let id = worn(slot, in: selection) else { continue }
            let file = items.appendingPathComponent("\(id).json")
            return FileManager.default.fileExists(atPath: file.path) ? ([file], []) : (nil, ["v2 없음, v1으로 그림: \(slot)/\(id)"])
        }
        var files: [URL] = [], without: [String] = []
        for slot in ["top", "bottom", "shoes", "socks"] {
            guard let id = worn(slot, in: selection) else { continue }
            let file = items.appendingPathComponent("\(slot)/\(id).json")
            if FileManager.default.fileExists(atPath: file.path) { files.append(file) } else { without.append("v2 없음, 샘플로 그림: \(slot)/\(id)") }
        }
        if worn("shoes", in: selection) == nil && worn("socks", in: selection) == nil { without.append("맨발 없음, 샘플 신발로 그림") }
        return (files, without)
    }
}
