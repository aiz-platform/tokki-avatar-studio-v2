import SwiftUI

/// One avatar, the studio's motions to play on it, and what it wears.
struct ContentView: View {
    @StateObject private var stage = Stage()
    @Environment(\.scenePhase) private var scenePhase
    @State private var dressing = false
    @State private var slot = "top"

    var body: some View {
        VStack(spacing: 0) {
            AvatarView(stage: stage, screen: stage.screen)
                .background(stage.background.ignoresSafeArea(edges: [.top, .horizontal]))
            controls
        }
        .onAppear { WardrobeCheck.runIfAsked(stage) }
        .onChange(of: scenePhase) { if $0 == .active { stage.resume() } else { stage.pause() } }
    }

    private var controls: some View {
        VStack(spacing: 8) {
            StatusView(stage: stage, screen: stage.screen)
            HStack {
                Picker("파츠", selection: $stage.v2) { Text("v1").tag(false); Text("v2").tag(true) }
                    .pickerStyle(.segmented).frame(width: 100)
                Spacer()
                Toggle("모두 이어서", isOn: $stage.all).fixedSize()
                Toggle("CPU", isOn: $stage.preferCPU).fixedSize().disabled(!stage.gpuReady)
            }
            .font(.caption)
            Picker("목록", selection: $dressing) { Text("모션").tag(false); Text("아이템").tag(true) }.pickerStyle(.segmented)
            if dressing { items } else { motions }
        }
        .padding()
    }

    private var motions: some View {
        ScrollView {
            LazyVGrid(columns: Self.columns, alignment: .leading, spacing: 6) {
                ForEach(stage.groups, id: \.name) { group in
                    Section {
                        ForEach(group.motions, id: \.id) { motion in
                            chip(motion.label, on: motion.id == stage.motion.id) { stage.play(motion) }
                        }
                    } header: {
                        Text("\(group.name) \(group.motions.count)").font(.caption).foregroundColor(.secondary)
                    }
                }
            }
        }
        .frame(height: 250)
    }

    private var items: some View {
        VStack(spacing: 6) {
            HStack {
                ScrollView(.horizontal, showsIndicators: false) {
                    LazyHStack { ForEach(stage.wardrobe?.tabs ?? [], id: \.slot) { tab in chip(tab.name, on: tab.slot == slot) { slot = tab.slot } } }
                }
                Button("랜덤") { stage.shuffle() }.buttonStyle(.bordered).font(.caption)
            }
            .frame(height: 34)
            ScrollView {
                LazyVGrid(columns: Self.columns, spacing: 6) {
                    ForEach(stage.wardrobe?.catalog.slots[slot]?.items ?? [], id: \.id) { item in
                        chip(item.id, on: stage.wardrobe?.worn(slot, in: stage.selection) == item.id) { stage.pick(item.id, for: slot) }
                    }
                }
            }
        }
        .frame(height: 250)
    }

    private static let columns = [GridItem(.adaptive(minimum: 104))]

    private func chip(_ name: String, on: Bool, pick: @escaping () -> Void) -> some View {
        Button(action: pick) {
            Text(name).font(.caption).lineLimit(1).minimumScaleFactor(0.7).padding(.horizontal, 8).padding(.vertical, 8)
                .frame(maxWidth: .infinity)
                .background(on ? Color.accentColor.opacity(0.25) : Color.gray.opacity(0.12)).cornerRadius(6)
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? .isSelected : [])
    }
}

/// The avatar; the clock ticks with every frame of the display.
struct AvatarView: View {
    @ObservedObject var stage: Stage
    @ObservedObject var screen: FrameState

    var body: some View {
        TimelineView(.animation) { context in
            Group {
                if stage.onGPU {
                    MetalAvatarView(onSize: { layer, size in stage.attach(layer, size: size) }, onGone: { layer in stage.detach(layer) })
                } else if let picture = screen.picture {
                    Image(decorative: picture, scale: 1).resizable().scaledToFit()
                } else {
                    Color.clear
                }
            }
            .onChange(of: context.date) { _ in stage.frame() }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

struct StatusView: View {
    @ObservedObject var stage: Stage
    @ObservedObject var screen: FrameState

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("\(stage.motion.label) (\(stage.motion.id)) · \(screen.frame) / \(stage.frames) 프레임").monospacedDigit()
            Text(String(format: "카탈로그 %@ · %@ 그리기 %.1f ms", stage.wardrobe?.catalog.version ?? "-", stage.onGPU ? "GPU" : "CPU", screen.frameMs))
                .foregroundColor(.secondary)
            Text(stage.error ?? stage.notes.joined(separator: " · ")).foregroundColor(stage.error == nil ? .orange : .red).lineLimit(2)
        }
        .font(.caption).frame(maxWidth: .infinity, minHeight: 50, alignment: .topLeading)
    }
}
