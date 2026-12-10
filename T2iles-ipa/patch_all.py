#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch T2iles (eleev/swiftui-2048) for a Chinese-localized, power-up enabled,
unsigned standalone build for LiveContainer.

Run from the repository root of the checked-out upstream source.
"""
import pathlib, sys

ROOT = pathlib.Path(".")
failures = []


def replace(path: str, old: str, new: str, required: bool = True):
    p = ROOT / path
    if not p.exists():
        if required:
            failures.append(f"MISSING FILE: {path}")
        return
    s = p.read_text(encoding="utf-8")
    if old not in s:
        if required:
            failures.append(f"PATTERN NOT FOUND in {path}: {old[:70]!r}")
        return
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"patched {path}")


def write_file(path: str, content: str):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    print(f"wrote {path}")


# ---------------------------------------------------------------------------
# 1. AUDIO: replace SystemSoundID (notification channel) with AVAudioPlayer
#    using AVAudioSession category .playback (media/entertainment channel).
# ---------------------------------------------------------------------------
write_file("T2iles/Sources/Audio/Audio.swift", r'''//
//  Audio.swift
//  T2iles - Chinese power-up edition
//
//  Uses AVAudioPlayer with the .playback session category so game sounds go
//  through the media/entertainment channel instead of the notification/system
//  sound channel.
//

import AVFoundation

class Audio {
    private static var cachedURLs: [String: URL] = [:]
    private static var players: [AVAudioPlayer] = []

    private static func configureSession() {
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .default, options: [.mixWithOthers])
        try? session.setActive(true, options: [])
    }

    static func play(fileNamed file: String, of type: String = "mp3") {
        configureSession()

        let url: URL
        if let cached = cachedURLs[file] {
            url = cached
        } else {
            guard let bundleURL = Bundle.main.url(forResource: file, withExtension: type) else {
                return
            }
            cachedURLs[file] = bundleURL
            url = bundleURL
        }

        do {
            let player = try AVAudioPlayer(contentsOf: url)
            player.prepareToPlay()
            player.play()
            players.append(player)
            // keep only players still playing, so they are not deallocated early
            players.removeAll { !$0.isPlaying }
        } catch {
            // Never crash the game because of an audio problem
            print("Audio play failed: \(error)")
        }
    }
}
''')

# ---------------------------------------------------------------------------
# 2. LOCALIZATION: Strings.plist fully in Chinese
# ---------------------------------------------------------------------------
write_file("T2iles/Assets/Strings.plist", r'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>gameState</key>
	<dict>
		<key>gameOverTitle</key>
		<string>游戏结束</string>
		<key>gameOverSubtitle</key>
		<string>你的累计分数是 </string>
		<key>resetGameTitle</key>
		<string>重新开始？</string>
		<key>resetGameSubtitle</key>
		<string>当前进度将会丢失</string>
	</dict>
	<key>settings</key>
	<dict>
		<key>gameBoardDescription</key>
		<string>注意：更改棋盘尺寸会重置当前游戏</string>
		<key>gameBoardSize</key>
		<string>棋盘尺寸</string>
		<key>audio</key>
		<string>音效</string>
		<key>audioDescription</key>
		<string>开启或关闭所有游戏内音效</string>
	</dict>
	<key>about</key>
	<dict>
		<key>linkDescription</key>
		<string>开源项目 · MIT 许可证</string>
		<key>linkUrl</key>
		<string>https://github.com/eleev/swiftui-2048</string>
		<key>copyright</key>
		<string>原作者 Astemir Eleev · 2020</string>
	</dict>
</dict>
</plist>
''')

# ---------------------------------------------------------------------------
# 3. LOCALIZATION: hardcoded Swift strings
# ---------------------------------------------------------------------------
replace("T2iles/Sources/Models/SelectedView.swift",
        '            return "T2iles"', '            return "2048+"')
replace("T2iles/Sources/Models/SelectedView.swift",
        '            return "Settings"', '            return "设置"')
replace("T2iles/Sources/Models/SelectedView.swift",
        '            return "About"', '            return "关于"')

replace("T2iles/Sources/Views/Main/HeaderView.swift",
        'Text("Score")', 'Text("分数")')

replace("T2iles/Sources/Views/Main/ModalView.swift",
        'Text("Cancel")', 'Text("取消")')
replace("T2iles/Sources/Views/Main/ModalView.swift",
        'Text("Ok")', 'Text("确定")')
replace("T2iles/Sources/Views/Main/ModalView.swift",
        'Text("New Game")', 'Text("新游戏")')

replace("T2iles/Sources/Views/About/AboutView.swift",
        '"[Missing Information]"', '"[信息缺失]"')

# ---------------------------------------------------------------------------
# 4. POWER-UPS: add shuffle + merge-max logic to GameLogic
# ---------------------------------------------------------------------------
replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    @Published private(set) var hasMoveMergedTiles: Bool = false
    
    private(set) var lastGestureDirection: Direction = .up
''',
'''    @Published private(set) var hasMoveMergedTiles: Bool = false

    // Power-ups: remaining uses per game
    @Published private(set) var arrangeRemaining: Int = 3
    @Published private(set) var mergeRemaining: Int = 3

    private(set) var lastGestureDirection: Direction = .up
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''        score = 0
        mergeMultiplier = 0
        objectWillChange.send(self)
    }
    
    private enum TileGenerator {
''',
'''        score = 0
        mergeMultiplier = 0
        arrangeRemaining = 3
        mergeRemaining = 3
        noPossibleMove = false
        objectWillChange.send(self)
    }

    // MARK: - Power-ups

    /// Arrange power-up: keep every tile value unchanged, only rearrange the
    /// positions so that equal values sit next to each other, making a merge
    /// possible even when the board appears stuck.
    func arrangeBoard() {
        guard arrangeRemaining > 0 else { return }
        let tiles = tileMatrix.flatten().map { $0.tile }
        guard tiles.count >= 2 else { return }

        arrangeRemaining -= 1

        // Sort by value so identical numbers become neighbours in row-major order.
        let ordered = tiles.sorted { $0.value < $1.value }

        var newMatrix = TileMatrixType(size: boardSize)
        var index = 0
        for row in 0..<boardSize {
            for col in 0..<boardSize {
                if index < ordered.count {
                    newMatrix.add(ordered[index], to: (col, row))
                    index += 1
                }
            }
        }
        tileMatrix = newMatrix
        // Re-evaluate: equal neighbours are now guaranteed to be mergeable.
        noPossibleMove = false
        mergeMultiplier = 0
        objectWillChange.send(self)
    }

    /// Merge power-up: repeatedly combine pairs of equal values into the
    /// largest value the current board can produce (binary-carry style).
    /// The score is simply the sum of the resulting tiles (no combo multiplier).
    func mergeToMax() {
        guard mergeRemaining > 0 else { return }
        let tiles = tileMatrix.flatten().map { $0.tile }
        guard tiles.count >= 2 else { return }

        mergeRemaining -= 1

        var counts: [Int: Int] = [:]
        for tile in tiles { counts[tile.value, default: 0] += 1 }

        var changed = true
        while changed {
            changed = false
            for value in counts.keys.sorted(by: >) {
                // Never double a value that would overflow Int: Swift traps on
                // arithmetic overflow, which would force-quit the app.
                guard value <= Int.max / 2 else { continue }
                let count = counts[value] ?? 0
                guard count >= 2 else { continue }
                let pairs = count / 2
                counts[value] = count - pairs * 2
                counts[value * 2, default: 0] += pairs
                changed = true
            }
        }

        var values: [Int] = []
        for (value, count) in counts {
            for _ in 0..<count { values.append(value) }
        }
        values.sort(by: >)   // biggest first, top-left

        var newMatrix = TileMatrixType(size: boardSize)
        var index = 0
        for row in 0..<boardSize {
            for col in 0..<boardSize {
                if index < values.count {
                    newMatrix.add(
                        IdentifiedTile(id: mutableInstanceId, value: values[index]),
                        to: (col, row)
                    )
                    index += 1
                }
            }
        }
        tileMatrix = newMatrix
        recalculateScore()
        mergeMultiplier = 0
        noPossibleMove = false
        objectWillChange.send(self)
    }

    private enum TileGenerator {
''')

# ---------------------------------------------------------------------------
# 4b. SCORING: cumulative board sum, no combo multiplier.
#     Also remove two real crash paths that show up on packed 5x5 boards:
#     arithmetic overflow while merging, and an empty random range when only
#     one empty cell remains.
# ---------------------------------------------------------------------------
replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''                    self.mergeMultiplier += self.mergeMultiplierStep
                    self.score += (self.mergeMultiplier * mergedBlock.value)
                    hasMerged = true
''',
'''                    // Score = sum of board tiles; no combo multiplier.
                    hasMerged = true
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    private let mergeMultiplierStep: Int = 2
''', '')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    private func reset(boardSize: Int) {
''',
'''    /// Score is the sum of every number currently on the board.
    /// Wrapping addition guarantees an extreme board can never trap the app.
    private func recalculateScore() {
        score = tileMatrix.flatten().reduce(0) { $0 &+ $1.tile.value }
    }

    private func reset(boardSize: Int) {
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''        defer {
            objectWillChange.send(self)
        }
''',
'''        defer {
            recalculateScore()
            objectWillChange.send(self)
        }
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    private func generateBlockPair(in blankLocations: [IndexPair]) -> Bool {
        guard generateBlock(in: blankLocations) else {
            return false
        }
        guard let lastLoc = blankLocations.last else {
            return false
        }
        
        var placeLocIndex = Int.random(in: 0..<blankLocations.count)
        var blankLocations = blankLocations
        blankLocations[placeLocIndex] = lastLoc
        placeLocIndex = Int.random(in: 0..<(blankLocations.count - 1))
        tileMatrix.add(
            IdentifiedTile(
                id: mutableInstanceId,
                value: 2),
            to: blankLocations[placeLocIndex]
        )
        return true
    }
''',
'''    private func generateBlockPair(in blankLocations: [IndexPair]) -> Bool {
        // With a single empty cell, place only one tile. The original code
        // built an empty range (0..<0) here and crashed on packed boards.
        guard blankLocations.count >= 2 else {
            return generateBlock(in: blankLocations)
        }
        let first = Int.random(in: 0..<blankLocations.count)
        var second = Int.random(in: 0..<(blankLocations.count - 1))
        if second >= first { second += 1 }

        tileMatrix.add(
            IdentifiedTile(id: mutableInstanceId, value: ((0...4).randomElement() ?? 0) == 0 ? 4 : 2),
            to: blankLocations[first]
        )
        tileMatrix.add(
            IdentifiedTile(id: mutableInstanceId, value: 2),
            to: blankLocations[second]
        )
        return true
    }
''')

# ---------------------------------------------------------------------------
# 5. POWER-UP UI: buttons in the header
# ---------------------------------------------------------------------------
write_file("T2iles/Sources/Views/Main/HeaderView.swift", r'''//
//  HeaderView.swift
//  T2iles - Chinese power-up edition
//

import SwiftUI

struct HeaderView: View {

    // MARK: - Properties

    @State private var showResetWarning: Bool = false

    var proxy: GeometryProxy
    @Binding var showSideMenu: Bool
    var title: String
    @Binding var score: Int
    var newGameAction: () -> Void
    var showResetButton: () -> Bool

    // Power-ups
    var arrangeRemaining: Int = 3
    var mergeRemaining: Int = 3
    var arrangeAction: () -> Void = {}
    var mergeAction: () -> Void = {}

    let buttonSize: CGFloat = 48

    // MARK: - Computed Views

    private var scoreView: some View {
        let shouldShowReset = showResetButton()
        return HStack {
            Text("分数")
                .font(Font.system(.title, design: .monospaced).weight(.black))
                .foregroundColor(Color(red:0.49, green:0.49, blue:0.49, opacity: 0.7))

            Text("\(score)")
                .font(Font.system(.title, design: .monospaced).weight(.black))
                .foregroundColor(Color(red:0.59, green:0.59, blue:0.59, opacity: 1.00))
                .transition(AnyTransition.move(edge: .bottom).combined(with: .opacity))
                .animation(.modalSpring, value: shouldShowReset)
                .id("Score \(self.score)")

        }
        .opacity(shouldShowReset ? 1.0 : 0.0)
        .transition(AnyTransition.move(edge: .trailing).combined(with: .opacity))
        .animation(.modalSpring, value: shouldShowReset)
        .id("Score hview: \(showResetButton())")
    }

    private var powerupsView: some View {
        let enabled = showResetButton()
        return HStack(spacing: 20) {
            powerupButton(
                systemImage: "square.grid.2x2",
                title: "排列",
                remaining: arrangeRemaining,
                action: arrangeAction
            )
            powerupButton(
                systemImage: "arrow.triangle.merge",
                title: "合并",
                remaining: mergeRemaining,
                action: mergeAction
            )
        }
        .opacity(enabled ? 1.0 : 0.0)
        .animation(.modalSpring, value: enabled)
    }

    private func powerupButton(systemImage: String, title: String, remaining: Int, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 4) {
                Image(systemName: systemImage)
                Text(title)
                    .font(.system(.caption, design: .monospaced))
                Text("\(remaining)")
                    .font(.system(.caption2, design: .monospaced).weight(.black))
                    .foregroundColor(.white)
                    .padding(.horizontal, 5)
                    .padding(.vertical, 1)
                    .background(Capsule().fill(Color.gray.opacity(0.75)))
            }
            .font(.system(.subheadline, design: .monospaced).weight(.bold))
            .foregroundColor(.gray)
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .fill(Color.primary.opacity(0.08))
            )
        }
        .disabled(remaining <= 0)
        .opacity(remaining > 0 ? 1.0 : 0.4)
    }

    private var sideMenuButton: some View {
        Button(action: {
            withAnimation(.modalSpring) {
                showSideMenu.toggle()
            }
        }) {
            Image(systemName: "text.justify")
                .resizable()
                .scaledToFit()
                .aspectRatio(1, contentMode: .fit)
                .frame(width: buttonSize, height: buttonSize)
                .foregroundColor(.gray)
        }
        .foregroundColor(.gray)
        .padding()
    }

    private var resetGameButton: some View {
        Button(action: {
            withAnimation(.spring()) {
                showResetWarning.toggle()
                newGameAction()
            }
        }) {
            Image(systemName: "arrow.counterclockwise.circle")
                .resizable()
                .scaledToFit()
                .aspectRatio(1, contentMode: .fit)
                .frame(width: buttonSize, height: buttonSize)
                .foregroundColor(.gray)
        }
        .foregroundColor(.gray)
        .padding()
        .opacity(showResetButton() ? 1.0 : 0.0)
    }

    private var titleView: some View {
        Text(title)
            .font(Font.system(size: 46).weight(.black))
            .foregroundColor(Color(red:0.29, green:0.29, blue:0.29, opacity: 1.00))
            .transition(AnyTransition.move(edge: .trailing).combined(with: .opacity))
            .animation(.modalSpring, value: showSideMenu)
            .id(title)
    }

    // MARK: - Conformance to View protocol

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                sideMenuButton
                Spacer()
                titleView
                Spacer()
                resetGameButton
            }
            .padding(.top, proxy.size.width > proxy.size.height ? 24 : 48)

            scoreView
            powerupsView
        }
    }
}
''')

# wire power-up actions in CompositeView
# Drop the obsolete combo-multiplier UI binding entirely.
replace("T2iles/Sources/Views/Main/CompositeView.swift",
'''    @State private var score: Int = 0
    @State private var scoreMultiplier: Int = 0
''',
'''    @State private var score: Int = 0
''')

replace("T2iles/Sources/Views/Main/CompositeView.swift",
'''                        .onReceive(logic.$mergeMultiplier) { (publishedScoreMultiplier) in
                            scoreMultiplier = publishedScoreMultiplier
                        }
''',
'')

replace("T2iles/Sources/Views/Main/CompositeView.swift",
'''            score: $score,
            scoreMultiplier: $scoreMultiplier,
            newGameAction: {
''',
'''            score: $score,
            newGameAction: {
''')

replace("T2iles/Sources/Views/Main/CompositeView.swift",
'''            newGameAction: {
                presentEndGameModal = true
            },
            showResetButton: {
                selectedView == .game
            }
        )''',
'''            newGameAction: {
                presentEndGameModal = true
            },
            showResetButton: {
                selectedView == .game
            },
            arrangeRemaining: logic.arrangeRemaining,
            mergeRemaining: logic.mergeRemaining,
            arrangeAction: {
                withAnimation(.modalSpring) {
                    logic.arrangeBoard()
                    hasGameEnded = false
                    presentEndGameModal = false
                }
            },
            mergeAction: {
                withAnimation(.modalSpring) {
                    logic.mergeToMax()
                    hasGameEnded = false
                    presentEndGameModal = false
                }
            }
        )''')

# ---------------------------------------------------------------------------
# 6. UNSIGNED BUILD PATCHES
# ---------------------------------------------------------------------------
replace("T2iles.xcodeproj/project.pbxproj",
        "eleev.astemir.T2iles", "com.scott.t2iles", required=False)
# remove the entitlements reference line(s)
p = ROOT / "T2iles.xcodeproj/project.pbxproj"
if p.exists():
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    kept = [ln for ln in lines if "CODE_SIGN_ENTITLEMENTS" not in ln]
    p.write_text("".join(kept), encoding="utf-8")
    print("removed CODE_SIGN_ENTITLEMENTS lines")

# pbxproj references a logo.png that is not shipped in the repo
logo = ROOT / "logo.png"
if not logo.exists():
    src = ROOT / "Resources" / "macOS01.png"
    if src.exists():
        import shutil
        shutil.copy(src, logo)
        print("created placeholder logo.png from Resources/macOS01.png")
    else:
        # Minimal valid 1x1 PNG (base64) so the build never fails on a missing asset
        import base64
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
        )
        logo.write_bytes(png)
        print("created minimal placeholder logo.png")

# ---------------------------------------------------------------------------
# 7. HARDENING: eliminate every remaining force-quit path on packed 5x5 boards
# ---------------------------------------------------------------------------
replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    private var cancellables = Set<AnyCancellable>()
''',
'''    private var cancellables = Set<AnyCancellable>()
    /// Hard cap for tile values. Prevents Int overflow in every merge path.
    private let safeTileValueLimit = 1 << 40
    /// Incremented on every move/reset so stale delayed tile spawns are ignored.
    private var moveGeneration = 0
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''                    var mergedBlock = item.1
                    mergedBlock.value *= 2
                    accPrefix.append((true, mergedBlock))
                    
                    // Score = sum of board tiles; no combo multiplier.
                    hasMerged = true
                    
                    return accPrefix
''',
'''                    var mergedBlock = item.1
                    if mergedBlock.value <= safeTileValueLimit / 2 {
                        mergedBlock.value *= 2
                        accPrefix.append((true, mergedBlock))
                        hasMerged = true
                    } else {
                        // At the cap: keep both tiles instead of overflowing Int.
                        accPrefix.append((false, mergedBlock))
                        accPrefix.append((false, item.1))
                    }
                    
                    // Score = sum of board tiles; no combo multiplier.
                    return accPrefix
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''                guard value <= Int.max / 2 else { continue }
''',
'''                guard value <= safeTileValueLimit / 2 else { continue }
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''            DispatchQueue.main.asyncAfter(deadline: .now() + 0.025 * TimeInterval(self.boardSize)) {
                self.generateBlocks(generator: .single)
                self.hasMoveMergedTiles = hasMergedBlocks
            }
''',
'''            moveGeneration += 1
            let generation = moveGeneration
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.025 * TimeInterval(self.boardSize)) { [weak self] in
                guard let self = self, self.moveGeneration == generation else { return }
                self.generateBlocks(generator: .single)
                self.hasMoveMergedTiles = hasMergedBlocks
            }
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''    private func reset(boardSize: Int) {
        self.boardSize = boardSize
''',
'''    private func reset(boardSize: Int) {
        moveGeneration += 1
        self.boardSize = boardSize
''')

replace("T2iles/Sources/Models/Board/GameLogic.swift",
'''        if moved && !(areEqual!) {
''',
'''        if moved && !(areEqual ?? false) {
''')

# isMovePossible compared IdentifiedTile by identity (id), so a full board with
# two equal-valued neighbours was wrongly declared a dead end. Compare values.
# IdentifiedTile's synthesised Equatable compares BOTH id and value, so two
# tiles showing the same number were never "equal" — isMovePossible() then
# declared a dead end while merges were still available, and the board froze.
# Make equality value-based; T.Value is Int here, so no generic constraint is
# needed in TileMatrix.swift (which would break compilation).
replace("T2iles/Sources/Models/Tiles/Tile.swift",
'''struct IdentifiedTile: Tile {
    var id: Int
    var value: Int
}
''',
'''struct IdentifiedTile: Tile {
    var id: Int
    var value: Int

    static func == (lhs: IdentifiedTile, rhs: IdentifiedTile) -> Bool {
        return lhs.value == rhs.value
    }
}
''')

# Extreme zIndex values can make SwiftUI/CoreAnimation choke with many tiles.
replace("T2iles/Sources/Views/Game/TileView.swift",
        ".zIndex(Double.greatestFiniteMagnitude)", ".zIndex(1)")
replace("T2iles/Sources/Views/Main/ModalView.swift",
        ".zIndex(Double.greatestFiniteMagnitude)", ".zIndex(1)",
        required=False)

# ---------------------------------------------------------------------------
# 8. TARGETED POWER-UPS: point-select tools instead of global board rewrites.
#    Rewritten whole files (applied last, so they supersede earlier replaces).
# ---------------------------------------------------------------------------
write_file("T2iles/Sources/Models/Board/GameLogic.swift", r'''//
//  GameLogic.swift
//  T2iles - targeted power-up edition
//

import SwiftUI
import Combine

enum GameTool: Int, Equatable {
    case none = 0
    case gather = 1
    case merge = 2
}

final class GameLogic: ObservableObject {

    var objectWillChange = PassthroughSubject<GameLogic, Never>()

    typealias TileMatrixType = TileMatrix<IdentifiedTile>

    private struct Snapshot {
        var matrix: TileMatrix<IdentifiedTile>
        var score: Int
        var arrangeRemaining: Int
        var mergeRemaining: Int
        var highestTileSeen: Int
    }

    @Published private(set) var noPossibleMove: Bool = false
    @Published private(set) var score: Int = 0
    @Published private(set) var boardSize: Int
    @Published private(set) var hasMoveMergedTiles: Bool = false
    @Published private(set) var arrangeRemaining: Int = 3
    @Published private(set) var mergeRemaining: Int = 3

    private(set) var activeTool: GameTool = .none
    private(set) var hintText: String = ""
    private(set) var highlightedCells: [String] = []
    var canUndo: Bool { undoSnapshot != nil }

    private(set) var lastGestureDirection: Direction = .up

    private var instanceId = 0
    private var mutableInstanceId: Int { instanceId += 1; return instanceId }
    private var cancellables = Set<AnyCancellable>()
    private var tileMatrix: TileMatrixType!
    private let safeTileValueLimit = 1 << 40
    private let maxCharges = 5
    private var moveGeneration = 0
    private var hintGeneration = 0
    private var highestTileSeen = 0
    private var undoSnapshot: Snapshot?

    var tiles: TileMatrixType { tileMatrix }

    init(size: Int) {
        boardSize = size
        reset(boardSize: size)
        NotificationCenter.default
            .publisher(for: .gameBoardSize)
            .map { $0.userInfo?[Notification.Name.gameBoardSizeUserInfoKey] as? BoardSize }
            .sink { [weak self] in
                guard let self = self, let gameBoardSize = $0 else { return }
                self.reset(boardSize: gameBoardSize.rawValue)
            }
            .store(in: &cancellables)
    }

    func reset() { reset(boardSize: boardSize) }

    func resetLastGestureDirection() {
        lastGestureDirection = .up
        objectWillChange.send(self)
    }

    enum State {
        case moved
        case merged
        case none
    }

    @discardableResult
    func move(_ direction: Direction) -> State {
        defer { objectWillChange.send(self) }
        defer { OperationQueue.main.addOperation { [weak self] in self?.resetLastGestureDirection() } }

        lastGestureDirection = direction
        var moved = false
        var hasMergedBlocks = false
        let axis = direction == .left || direction == .right
        let previousMatrixSnapshot = tileMatrix

        for row in 0..<boardSize {
            var rowSnapshot = [IdentifiedTile?]()
            var compactRow = [IdentifiedTile]()
            computeIntermediateSnapshot(&rowSnapshot, &compactRow, axis: axis, currentRow: row)
            if merge(blocks: &compactRow, reverse: direction == .down || direction == .right) {
                hasMergedBlocks = true
            }
            var newRow = [IdentifiedTile?]()
            compactRow.forEach { newRow.append($0) }
            if compactRow.count < boardSize {
                nilout(rowCount: newRow.count, direction: direction, row: &newRow)
            }
            newRow.enumerated().forEach {
                if rowSnapshot[$0]?.value != $1?.value { moved = true }
                tileMatrix.add($1, to: axis ? ($0, row) : (row, $0))
            }
        }
        return finalizeMove(previousMatrixSnapshot, hasMoved: moved, hasMergedBlocks: hasMergedBlocks)
    }

    private func computeIntermediateSnapshot(
        _ rowSnapshot: inout [IdentifiedTile?],
        _ compactRow: inout [IdentifiedTile],
        axis: Bool,
        currentRow row: Int
    ) {
        for col in 0..<boardSize {
            if let block = tileMatrix[axis ? (col, row) : (row, col)] {
                rowSnapshot.append(block)
                compactRow.append(block)
            }
            rowSnapshot.append(nil)
        }
    }

    private func nilout(rowCount: Int, direction: Direction, row: inout [IdentifiedTile?]) {
        for _ in 0..<(boardSize - rowCount) {
            if direction == .left || direction == .up {
                row.append(nil)
            } else {
                row.insert(nil, at: 0)
            }
        }
    }

    private func finalizeMove(_ previousMatrixSnapshot: TileMatrixType?, hasMoved moved: Bool, hasMergedBlocks: Bool) -> State {
        let areEqual = previousMatrixSnapshot?.equals(to: tileMatrix) ?? false

        if moved && !areEqual {
            if let previous = previousMatrixSnapshot {
                undoSnapshot = Snapshot(matrix: previous,
                                        score: score,
                                        arrangeRemaining: arrangeRemaining,
                                        mergeRemaining: mergeRemaining,
                                        highestTileSeen: highestTileSeen)
            }
            moveGeneration += 1
            let generation = moveGeneration
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.025 * TimeInterval(boardSize)) { [weak self] in
                guard let self = self, self.moveGeneration == generation else { return }
                self.generateBlocks(generator: .single)
                self.hasMoveMergedTiles = hasMergedBlocks
            }
            return hasMergedBlocks ? .merged : .moved
        } else {
            if previousMatrixSnapshot?.isMovePossible() == false {
                noPossibleMove = true
            }
            return .none
        }
    }

    private func merge(blocks: inout [IdentifiedTile], reverse: Bool) -> Bool {
        var hasMerged = false
        if reverse { blocks = blocks.reversed() }
        blocks = blocks
            .map { (false, $0) }
            .reduce([(Bool, IdentifiedTile)]()) { acc, item in
                if acc.last?.0 == false,
                   let lastValue = acc.last?.1.value,
                   lastValue == item.1.value,
                   lastValue <= safeTileValueLimit / 2 {
                    var accPrefix = Array(acc.dropLast())
                    var mergedBlock = item.1
                    mergedBlock.value = lastValue * 2
                    accPrefix.append((true, mergedBlock))
                    hasMerged = true
                    return accPrefix
                } else {
                    var accTmp = acc
                    accTmp.append((false, item.1))
                    return accTmp
                }
            }
            .map { $0.1 }
        if reverse { blocks = blocks.reversed() }
        return hasMerged
    }

    /// Score is the sum of every number on the board. Returns true when a new
    /// record tile was formed, which refills one charge for each tool.
    @discardableResult
    private func recalculateScore() -> Bool {
        let items = tileMatrix.flatten()
        score = items.reduce(0) { $0 &+ $1.tile.value }

        guard let maxValue = items.map({ $0.tile.value }).max(), maxValue > highestTileSeen else {
            return false
        }
        let hadBaseline = highestTileSeen > 0
        highestTileSeen = maxValue
        guard hadBaseline else { return false }
        arrangeRemaining = min(maxCharges, arrangeRemaining + 1)
        mergeRemaining = min(maxCharges, mergeRemaining + 1)
        return true
    }

    private func reset(boardSize: Int) {
        moveGeneration += 1
        self.boardSize = boardSize
        tileMatrix = TileMatrixType(size: boardSize)
        highestTileSeen = 0
        undoSnapshot = nil
        activeTool = .none
        hintText = ""
        highlightedCells = []
        resetLastGestureDirection()
        generateBlocks(generator: .double)
        score = 0
        arrangeRemaining = 3
        mergeRemaining = 3
        noPossibleMove = false
        objectWillChange.send(self)
    }

    // MARK: - Targeted power-ups

    func selectTool(_ tool: GameTool) {
        if activeTool == tool {
            cancelTool()
            return
        }
        activeTool = tool
        highlightedCells = []
        showHint(tool == .gather
                 ? "点一个格子：把相同数字聚到它旁边"
                 : "点一个格子：与最近的相同数字合成")
    }

    func cancelTool() {
        activeTool = .none
        showHint("")
    }

    func applyTool(at index: IndexPair) {
        guard activeTool != .none else { return }
        switch activeTool {
        case .gather: gatherAt(index)
        case .merge: mergeAt(index)
        case .none: break
        }
    }

    private func showHint(_ text: String) {
        hintGeneration += 1
        let generation = hintGeneration
        hintText = text
        DispatchQueue.main.asyncAfter(deadline: .now() + (text.isEmpty ? 0 : 2.5)) { [weak self] in
            guard let self = self, self.hintGeneration == generation else { return }
            self.hintText = ""
            self.highlightedCells = []
            self.objectWillChange.send(self)
        }
        objectWillChange.send(self)
    }

    private func distance(_ a: IndexPair, _ b: IndexPair) -> Int {
        abs(a.0 - b.0) + abs(a.1 - b.1)
    }

    private func sameIndex(_ a: IndexPair, _ b: IndexPair) -> Bool {
        a.0 == b.0 && a.1 == b.1
    }

    private func captureUndo() {
        undoSnapshot = Snapshot(matrix: tileMatrix,
                                score: score,
                                arrangeRemaining: arrangeRemaining,
                                mergeRemaining: mergeRemaining,
                                highestTileSeen: highestTileSeen)
    }

    private func finishTool(cells: [IndexPair], charged: Bool, message: String) {
        activeTool = .none
        noPossibleMove = false
        highlightedCells = cells.map { "\($0.0),\($0.1)" }
        let suffix = charged ? " · 道具 +1" : ""
        showHint(message + suffix)
        objectWillChange.send(self)
    }

    /// Local gather: only move same-valued tiles into the empty neighbours of
    /// the chosen cell. Everything else stays exactly where it was.
    private func gatherAt(_ target: IndexPair) {
        guard arrangeRemaining > 0 else { showHint("归拢次数用完了"); return }
        guard let anchor = tileMatrix[target] else { showHint("请点一个有数字的格子"); return }

        let neighbours: [IndexPair] = [
            (target.0 + 1, target.1), (target.0 - 1, target.1),
            (target.0, target.1 + 1), (target.0, target.1 - 1)
        ]
        let slots = neighbours.filter {
            $0.0 >= 0 && $0.0 < boardSize && $0.1 >= 0 && $0.1 < boardSize && tileMatrix[$0] == nil
        }
        guard !slots.isEmpty else { showHint("它周围没有空位，换个格子试试"); return }

        let others = tileMatrix.flatten().filter {
            $0.tile.value == anchor.value && !sameIndex($0.index, target)
        }
        guard !others.isEmpty else { showHint("棋盘上没有另一个 \(anchor.value)"); return }

        let movers = others.sorted { distance($0.index, target) < distance($1.index, target) }
            .prefix(slots.count)
        guard !movers.isEmpty else { return }

        captureUndo()
        var matrix = TileMatrixType(size: boardSize)
        for item in tileMatrix.flatten() {
            if movers.contains(where: { sameIndex($0.index, item.index) }) { continue }
            matrix.add(item.tile, to: item.index)
        }
        var changed: [IndexPair] = [target]
        for (offset, mover) in movers.enumerated() {
            let slot = slots[offset]
            matrix.add(mover.tile, to: slot)
            changed.append(slot)
        }
        tileMatrix = matrix
        arrangeRemaining -= 1
        let charged = recalculateScore()
        finishTool(cells: changed, charged: charged,
                   message: "已把 \(movers.count) 个 \(anchor.value) 聚到旁边")
    }

    /// Local merge: combine the chosen cell with the nearest same-valued tile.
    private func mergeAt(_ target: IndexPair) {
        guard mergeRemaining > 0 else { showHint("点合次数用完了"); return }
        guard let anchor = tileMatrix[target] else { showHint("请点一个有数字的格子"); return }
        guard anchor.value <= safeTileValueLimit / 2 else { showHint("数字太大，不能再合并"); return }

        let others = tileMatrix.flatten().filter {
            $0.tile.value == anchor.value && !sameIndex($0.index, target)
        }
        guard let nearest = others.min(by: { distance($0.index, target) < distance($1.index, target) }) else {
            showHint("棋盘上没有另一个 \(anchor.value) 可合并")
            return
        }

        captureUndo()
        var matrix = TileMatrixType(size: boardSize)
        for item in tileMatrix.flatten() {
            if sameIndex(item.index, nearest.index) { continue }
            var tile = item.tile
            if sameIndex(item.index, target) { tile.value = anchor.value * 2 }
            matrix.add(tile, to: item.index)
        }
        tileMatrix = matrix
        mergeRemaining -= 1
        let charged = recalculateScore()
        finishTool(cells: [target], charged: charged,
                   message: "两个 \(anchor.value) 合成了 \(anchor.value * 2)")
    }

    func undo() {
        guard let snapshot = undoSnapshot else { showHint("没有可撤销的一步"); return }
        moveGeneration += 1
        tileMatrix = snapshot.matrix
        score = snapshot.score
        arrangeRemaining = snapshot.arrangeRemaining
        mergeRemaining = snapshot.mergeRemaining
        highestTileSeen = snapshot.highestTileSeen
        undoSnapshot = nil
        activeTool = .none
        highlightedCells = []
        noPossibleMove = false
        showHint("已撤销上一步")
        objectWillChange.send(self)
    }

    private enum TileGenerator {
        case single
        case double
    }

    @discardableResult
    private func generateBlocks(generator: TileGenerator) -> Bool {
        var blankLocations = [IndexPair]()
        for rowIndex in 0..<boardSize {
            for colIndex in 0..<boardSize {
                let index = (colIndex, rowIndex)
                if tileMatrix[index] == nil { blankLocations.append(index) }
            }
        }
        defer {
            let charged = recalculateScore()
            if charged { showHint("合成新数字 \(highestTileSeen) · 道具 +1") }
            objectWillChange.send(self)
        }
        switch generator {
        case .single: return generateBlock(in: blankLocations)
        case .double: return generateBlockPair(in: blankLocations)
        }
    }

    private func generateBlock(in blankLocations: [IndexPair]) -> Bool {
        guard !blankLocations.isEmpty else { return false }
        let placeLocIndex = Int.random(in: 0..<blankLocations.count)
        tileMatrix.add(
            IdentifiedTile(id: mutableInstanceId,
                           value: (((0...4).randomElement() ?? 0) == 0) ? 4 : 2),
            to: blankLocations[placeLocIndex]
        )
        return true
    }

    private func generateBlockPair(in blankLocations: [IndexPair]) -> Bool {
        guard blankLocations.count >= 2 else { return generateBlock(in: blankLocations) }
        let first = Int.random(in: 0..<blankLocations.count)
        var second = Int.random(in: 0..<(blankLocations.count - 1))
        if second >= first { second += 1 }
        tileMatrix.add(
            IdentifiedTile(id: mutableInstanceId,
                           value: (((0...4).randomElement() ?? 0) == 0) ? 4 : 2),
            to: blankLocations[first]
        )
        tileMatrix.add(IdentifiedTile(id: mutableInstanceId, value: 2),
                       to: blankLocations[second])
        return true
    }
}
''')

write_file("T2iles/Sources/Views/Main/HeaderView.swift", r'''//
//  HeaderView.swift
//  T2iles - targeted power-up edition
//

import SwiftUI

struct HeaderView: View {

    @State private var showResetWarning: Bool = false

    var proxy: GeometryProxy
    @Binding var showSideMenu: Bool
    var title: String
    @Binding var score: Int
    var newGameAction: () -> Void
    var showResetButton: () -> Bool

    let buttonSize: CGFloat = 48

    private var scoreView: some View {
        let shouldShowReset = showResetButton()
        return HStack {
            Text("分数")
                .font(Font.system(.title, design: .monospaced).weight(.black))
                .foregroundColor(Color(red:0.49, green:0.49, blue:0.49, opacity: 0.7))

            Text("\(score)")
                .font(Font.system(.title, design: .monospaced).weight(.black))
                .foregroundColor(Color(red:0.59, green:0.59, blue:0.59, opacity: 1.00))
                .transition(AnyTransition.move(edge: .bottom).combined(with: .opacity))
                .animation(.modalSpring, value: shouldShowReset)
                .id("Score \(self.score)")
        }
        .opacity(shouldShowReset ? 1.0 : 0.0)
        .transition(AnyTransition.move(edge: .trailing).combined(with: .opacity))
        .animation(.modalSpring, value: shouldShowReset)
        .id("Score hview: \(showResetButton())")
    }

    private var sideMenuButton: some View {
        Button(action: {
            withAnimation(.modalSpring) { showSideMenu.toggle() }
        }) {
            Image(systemName: "text.justify")
                .resizable()
                .scaledToFit()
                .aspectRatio(1, contentMode: .fit)
                .frame(width: buttonSize, height: buttonSize)
                .foregroundColor(.gray)
        }
        .foregroundColor(.gray)
        .padding()
    }

    private var resetGameButton: some View {
        Button(action: {
            withAnimation(.spring()) {
                showResetWarning.toggle()
                newGameAction()
            }
        }) {
            Image(systemName: "arrow.counterclockwise.circle")
                .resizable()
                .scaledToFit()
                .aspectRatio(1, contentMode: .fit)
                .frame(width: buttonSize, height: buttonSize)
                .foregroundColor(.gray)
        }
        .foregroundColor(.gray)
        .padding()
        .opacity(showResetButton() ? 1.0 : 0.0)
    }

    private var titleView: some View {
        Text(title)
            .font(Font.system(size: 46).weight(.black))
            .foregroundColor(Color(red:0.29, green:0.29, blue:0.29, opacity: 1.00))
            .transition(AnyTransition.move(edge: .trailing).combined(with: .opacity))
            .animation(.modalSpring, value: showSideMenu)
            .id(title)
    }

    var body: some View {
        VStack(spacing: 8) {
            HStack {
                sideMenuButton
                Spacer()
                titleView
                Spacer()
                resetGameButton
            }
            .padding(.top, proxy.size.width > proxy.size.height ? 24 : 48)

            scoreView
        }
    }
}
''')

write_file("T2iles/Sources/Views/Game/TileBoardView.swift", r'''//
//  TileBoardView.swift
//  T2iles - targeted power-up edition
//

import SwiftUI

struct TileBoardView: View {

    typealias SupportingMatrix = TileMatrix<IdentifiedTile>

    let matrix: Self.SupportingMatrix
    let tileEdge: Edge

    var tileBoardSize: Int
    @Environment(\.colorScheme) var colorScheme: ColorScheme

    /// Only present while a tool is armed, so ordinary swipes are unaffected.
    var isTargeting: Bool = false
    var highlighted: [String] = []
    var onTileTap: ((IndexPair) -> Void)? = nil

    private var backgroundColor: Color {
        colorScheme == .light ? Color(red:0.43, green:0.43, blue:0.43, opacity: 1) : Color(red:0.33, green:0.33, blue:0.33, opacity: 1)
    }

    var body: some View {
        GeometryReader { proxy in
            ZStack {
                Rectangle()
                    .fill(backgroundColor)

                ForEach(0..<tileBoardSize, id: \.self) { x in
                    ForEach(0..<tileBoardSize, id: \.self) { y in
                        createBlock(nil, at: (x, y), proxy: proxy)
                    }
                }
                ForEach(matrix.flatten(), id: \.tile.id) { item in
                    createBlock(item.tile, at: item.index, proxy: proxy)
                }
            }
            .frame(
                width: calculateFrameSize(proxy),
                height: calculateFrameSize(proxy), alignment: .center
            )
            .background(
                Rectangle()
                    .fill(Color(red:0.76, green:0.76, blue:0.78, opacity: 1))
            )
            .clipped()
            .cornerRadius(proxy.size.width / CGFloat(5 * tileBoardSize * 2))
            .drawingGroup(opaque: false, colorMode: .linear)
            .center(in: .local, with: proxy)
            .overlay(
                Group {
                    if isTargeting {
                        ZStack {
                            ForEach(0..<tileBoardSize, id: \.self) { x in
                                ForEach(0..<tileBoardSize, id: \.self) { y in
                                    tileTapView(x: x, y: y, proxy: proxy)
                                }
                            }
                        }
                        .frame(width: calculateFrameSize(proxy),
                               height: calculateFrameSize(proxy))
                    }
                }
            )
        }
    }

    func createBlock(
        _ block: IdentifiedTile?,
        at index: IndexedTile<IdentifiedTile>.Index,
        proxy: GeometryProxy
    ) -> some View {
        let blockView: TileView
        if let block = block {
            blockView = TileView(number: block.value)
        } else {
            blockView = TileView.empty()
        }

        let tileSpacing = calcualteTileSpacing(proxy)
        let blockSize = calculateTileSize(proxy, interTilePadding: tileSpacing)
        let frameSize = calculateFrameSize(proxy)

        let position = CGPoint(
            x: CGFloat(index.0) * (blockSize + tileSpacing) + blockSize / 2 + tileSpacing,
            y: CGFloat(index.1) * (blockSize + tileSpacing) + blockSize / 2 + tileSpacing
        )

        return blockView
            .frame(width: blockSize, height: blockSize, alignment: .center)
            .position(x: position.x, y: position.y)
            .transition(.blockGenerated(
                from: tileEdge,
                position: CGPoint(x: position.x, y: position.y),
                in: CGRect(x: 0, y: 0, width: frameSize, height: frameSize)
            ))
            .animation(
                .interpolatingSpring(stiffness: 800, damping: 200),
                value: position
            )
    }

    /// Transparent, tappable grid. Placed outside drawingGroup so taps survive.
    private func tileTapView(x: Int, y: Int, proxy: GeometryProxy) -> some View {
        let tileSpacing = calcualteTileSpacing(proxy)
        let blockSize = calculateTileSize(proxy, interTilePadding: tileSpacing)
        let key = "\(x),\(y)"
        let isHot = highlighted.contains(key)
        let position = CGPoint(
            x: CGFloat(x) * (blockSize + tileSpacing) + blockSize / 2 + tileSpacing,
            y: CGFloat(y) * (blockSize + tileSpacing) + blockSize / 2 + tileSpacing
        )

        return Button(action: { onTileTap?((x, y)) }) {
            Rectangle()
                .fill(isHot ? Color.accentColor.opacity(0.30) : Color.primary.opacity(0.001))
                .overlay(
                    RoundedRectangle(cornerRadius: 6)
                        .stroke(isHot ? Color.accentColor : Color.primary.opacity(0.35),
                                lineWidth: isHot ? 3 : 1)
                )
        }
        .buttonStyle(PlainButtonStyle())
        .frame(width: blockSize, height: blockSize)
        .position(x: position.x, y: position.y)
    }

    private func calculateFrameSize(_ proxy: GeometryProxy) -> CGFloat {
        let maxSide = min(proxy.size.width, proxy.size.height)
        let paddingFactor = maxSide / 100
        return maxSide - (paddingFactor * 10)
    }

    private func calculateTileSize(_ proxy: GeometryProxy, interTilePadding: CGFloat = 12) -> CGFloat {
        let frameSize = calculateFrameSize(proxy)
        let boardSize = CGFloat(tileBoardSize)
        return (frameSize / boardSize) - (interTilePadding + interTilePadding / boardSize)
    }

    private func calcualteTileSpacing(_ proxy: GeometryProxy) -> CGFloat {
        let frameSize = calculateFrameSize(proxy)
        return (frameSize / 300) * 8
    }
}

struct TileBoardView_Previews : PreviewProvider {

    static var matrix: TileBoardView.SupportingMatrix {
        var board = TileBoardView.SupportingMatrix()
        board.add(IdentifiedTile(id: 1, value: 2), to: (2, 0))
        board.add(IdentifiedTile(id: 2, value: 2), to: (3, 0))
        board.add(IdentifiedTile(id: 3, value: 8), to: (1, 1))
        board.add(IdentifiedTile(id: 4, value: 4), to: (2, 1))
        board.add(IdentifiedTile(id: 5, value: 512), to: (3, 3))
        return board
    }

    static var previews: some View {
        TileBoardView(matrix: matrix, tileEdge: .top, tileBoardSize: 4)
            .previewLayout(.sizeThatFits)
    }
}
''')

write_file("T2iles/Sources/Views/Main/FactoryContentView.swift", r'''//
//  FactoryContentView.swift
//  T2iles - targeted power-up edition
//

import SwiftUI

struct FactoryContentView<G: Gesture>: View {

    @Binding var selectedView: SelectedView

    var gesture: G

    @ObservedObject var gameLogic: GameLogic

    @Binding var presentEndGameModal: Bool
    @Binding var presentSideMenu: Bool

    var isTargeting: Bool = false
    var highlighted: [String] = []
    var onTileTap: ((IndexPair) -> Void)? = nil

    @ViewBuilder var body: some View {
        currentView()
            .modifier(SlideViewModifier(gesture: gesture,
                                        presentEndGameModal: $presentEndGameModal,
                                        presentSideMenu: $presentSideMenu))
    }

    private var tileBoardView: some View {
        TileBoardView(matrix: gameLogic.tiles,
                      tileEdge: gameLogic.lastGestureDirection.invertedEdge,
                      tileBoardSize: gameLogic.boardSize,
                      isTargeting: isTargeting,
                      highlighted: highlighted,
                      onTileTap: onTileTap)
            .padding(.bottom, 24)
    }

    private var settingsView: some View {
        SettingsView()
            .padding(.top, -64)
    }

    private var aboutView: some View {
        AboutView()
            .padding(.top, -64)
            .padding(.bottom, 24)
    }

    @ViewBuilder
    private func currentView() -> some View {
        switch selectedView {
        case .game:
            tileBoardView
        case .settings:
            settingsView
        case .about:
            aboutView
        }
    }
}
''')

write_file("T2iles/Sources/Views/Main/CompositeView.swift", r'''//
//  CompositeView.swift
//  T2iles - targeted power-up edition
//

import SwiftUI
import Combine

struct CompositeView: View {

    @Environment(\.horizontalSizeClass) var horizontalSizeClass: UserInterfaceSizeClass?

    @State private var ignoreGesture = false
    @State private var presentEndGameModal = false
    @State private var hasGameEnded = false
    @State private var viewState = CGSize.zero

    @State private var sideMenuViewState = CGSize.zero
    @State private var presentSideMenu = false

    @ObservedObject private var logic: GameLogic
    @Environment(\.colorScheme) private var colorScheme: ColorScheme
    @Environment(\.colorSchemeBackgroundTheme) private var colorSchemeBackgroundTheme: ColorSchemeBackgroundTheme

    @State private var selectedView: SelectedView = .game
    @State private var score: Int = 0

    @AppStorage(AppStorageKeys.audio.rawValue) var isAudioEnabled: Bool = true

    init(board: GameLogic) {
        self.logic = board
    }

    // MARK: - Drag Gesture

    private var gesture: some Gesture {
        let threshold: CGFloat = 25

        let drag = DragGesture()
            .onChanged { v in
                guard !ignoreGesture else { return }
                // While a tool is armed, taps select a cell; swipes are ignored.
                guard logic.activeTool == .none else { return }

                guard abs(v.translation.width) > threshold ||
                    abs(v.translation.height) > threshold else {
                        return
                }
                withTransaction(Transaction()) {
                    ignoreGesture = true

                    if v.translation.width > threshold {
                        logic.move(.right)
                    } else if v.translation.width < -threshold {
                        logic.move(.left)
                    } else if v.translation.height > threshold {
                        logic.move(.down)
                    } else if v.translation.height < -threshold {
                        logic.move(.up)
                    }
                }
        }
        .onEnded { _ in
            ignoreGesture = false
        }
        return drag
    }

    // MARK: - Tool bar

    private var toolBar: some View {
        VStack(spacing: 6) {
            if !logic.hintText.isEmpty {
                Text(logic.hintText)
                    .font(.system(.footnote, design: .monospaced))
                    .foregroundColor(.secondary)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 12)
                    .transition(.opacity)
            }

            HStack(spacing: 10) {
                toolButton(title: "归拢", icon: "square.grid.2x2",
                           count: logic.arrangeRemaining,
                           active: logic.activeTool == .gather) {
                    logic.selectTool(.gather)
                }
                toolButton(title: "点合", icon: "arrow.triangle.merge",
                           count: logic.mergeRemaining,
                           active: logic.activeTool == .merge) {
                    logic.selectTool(.merge)
                }
                toolButton(title: "悔一步", icon: "arrow.uturn.backward",
                           count: nil, active: false, enabled: logic.canUndo) {
                    logic.undo()
                }
            }
            .padding(.horizontal, 16)
        }
        .padding(.bottom, 12)
        .animation(.modalSpring, value: logic.hintText)
    }

    private func toolButton(
        title: String,
        icon: String,
        count: Int?,
        active: Bool,
        enabled: Bool = true,
        action: @escaping () -> Void
    ) -> some View {
        let usable = enabled && (count ?? 1) > 0
        return Button(action: action) {
            HStack(spacing: 5) {
                Image(systemName: icon)
                Text(title)
                    .font(.system(.caption, design: .monospaced))
                if let count = count {
                    Text("\(count)")
                        .font(.system(.caption2, design: .monospaced).weight(.black))
                        .foregroundColor(.white)
                        .padding(.horizontal, 5)
                        .padding(.vertical, 1)
                        .background(Capsule().fill(active ? Color.accentColor : Color.gray.opacity(0.75)))
                }
            }
            .font(.system(.subheadline, design: .monospaced).weight(.bold))
            .foregroundColor(active ? .accentColor : .primary)
            .padding(.horizontal, 10)
            .padding(.vertical, 10)
            .frame(maxWidth: .infinity)
            .background(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .fill(active ? Color.accentColor.opacity(0.18) : Color.primary.opacity(0.08))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .stroke(active ? Color.accentColor : Color.clear, lineWidth: 1.5)
            )
        }
        .disabled(!usable)
        .opacity(usable ? 1.0 : 0.4)
    }

    // MARK: - View

    var body: some View {
        GeometryReader { proxy in
            ZStack(alignment: .top) {
                VStack(spacing: 0) {
                    Group {
                        self.headerView(proxy)

                        FactoryContentView(
                            selectedView: $selectedView,
                            gesture: gesture,
                            gameLogic: logic,
                            presentEndGameModal: $presentEndGameModal,
                            presentSideMenu: $presentSideMenu,
                            isTargeting: logic.activeTool != .none,
                            highlighted: logic.highlightedCells,
                            onTileTap: { index in
                                withAnimation(.modalSpring) {
                                    logic.applyTool(at: index)
                                    hasGameEnded = false
                                    presentEndGameModal = false
                                }
                            }
                        )
                        .onReceive(logic.$score) { (publishedScore) in
                            score = publishedScore
                        }
                        .onReceive(logic.$hasMoveMergedTiles) { hasMergedTiles in
                            guard isAudioEnabled else { return }
                            AudioSource.play(condition: hasMergedTiles)
                        }

                        toolBar
                    }
                    .blur(radius: (presentEndGameModal || presentSideMenu) ? 4 : 0)
                }
                .modifier(RoundedClippedBackground(backgroundColor: colorSchemeBackgroundTheme.backgroundColor(for: colorScheme),
                                                   proxy: proxy))
                .modifier(
                    MainViewModifier(
                        proxy: proxy,
                        presentEndGameModal: $presentEndGameModal,
                        presentSideMenu: $presentSideMenu,
                        viewState: $viewState
                    )
                )
                .onTapGesture {
                    guard !hasGameEnded else { return }
                    withAnimation(.modalSpring) {
                        presentEndGameModal = false
                        presentSideMenu = false
                    }
                }
                .onReceive(logic.$noPossibleMove) { (publisher) in
                    let hasGameEnded = logic.noPossibleMove
                    self.hasGameEnded = hasGameEnded

                    withAnimation(.modalSpring) {
                        self.presentEndGameModal = hasGameEnded
                    }
                }

                GameStateBottomView(
                    hasGameEnded: $hasGameEnded,
                    presentEndGameModal: $presentEndGameModal,
                    sideMenuViewState: $sideMenuViewState,
                    score: $score,
                    resetGame: resetGame
                )
                CompositeSideView(
                    selectedView: $selectedView,
                    sideMenuViewState: $sideMenuViewState,
                    presentSideMenu: $presentSideMenu
                )
            }
        }
        .edgesIgnoringSafeArea(.all)
    }

    // MARK: - Methods

    private func headerView(_ proxy: GeometryProxy) -> some View {
        HeaderView(
            proxy: proxy,
            showSideMenu: $presentSideMenu,
            title: selectedView.title,
            score: $score,
            newGameAction: {
                presentEndGameModal = true
            },
            showResetButton: {
                selectedView == .game
            }
        )
    }

    private func resetGame() {
        logic.reset()
        hasGameEnded = false
        presentEndGameModal = false
    }
}

// MARK: - Previews

struct CompositeView_Previews : PreviewProvider {
    static var previews: some View {
        Group {
            CompositeView(
                board: GameLogic(size: BoardSize.fourByFour.rawValue)
            )
            .colorScheme(.dark)

            CompositeView(
                board: GameLogic(size: BoardSize.fourByFour.rawValue)
            )
            .colorScheme(.light)
        }
    }
}
''')

# ---------------------------------------------------------------------------
# DONE
# ---------------------------------------------------------------------------
if failures:
    print("\nPATCH FAILURES:")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("\nALL PATCHES APPLIED")
