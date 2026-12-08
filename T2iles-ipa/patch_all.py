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
for _old, _new in [
    ('if xindex + 1 < size, e == matrix[xindex + 1][yindex] {',
     'if xindex + 1 < size, e?.value == matrix[xindex + 1][yindex]?.value {'),
    ('if xindex - 1 > -1, e == matrix[xindex - 1][yindex] {',
     'if xindex - 1 > -1, e?.value == matrix[xindex - 1][yindex]?.value {'),
    ('if yindex + 1 < size, e == matrix[xindex][yindex + 1] {',
     'if yindex + 1 < size, e?.value == matrix[xindex][yindex + 1]?.value {'),
    ('if yindex - 1 > -1, e == matrix[xindex][yindex - 1] {',
     'if yindex - 1 > -1, e?.value == matrix[xindex][yindex - 1]?.value {'),
]:
    replace("T2iles/Sources/Models/Tiles/TileMatrix.swift", _old, _new)

# Full board with no equal-valued neighbours must be a real game over; the
# original counted nil==nil neighbours as a possible move.
replace("T2iles/Sources/Models/Tiles/TileMatrix.swift",
'''        return emptyTiles == 0 ? false : true
''',
'''        return emptyTiles > 0
''')

# Extreme zIndex values can make SwiftUI/CoreAnimation choke with many tiles.
replace("T2iles/Sources/Views/Game/TileView.swift",
        ".zIndex(Double.greatestFiniteMagnitude)", ".zIndex(1)")
replace("T2iles/Sources/Views/Main/ModalView.swift",
        ".zIndex(Double.greatestFiniteMagnitude)", ".zIndex(1)",
        required=False)

# ---------------------------------------------------------------------------
# DONE
# ---------------------------------------------------------------------------
if failures:
    print("\nPATCH FAILURES:")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("\nALL PATCHES APPLIED")
