from pathlib import Path

ROOT = Path(".")


def sub(path, old, new):
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        raise SystemExit(f"ANCHOR MISSING in {path}: {old[:100]!r}")
    if s.count(old) != 1:
        raise SystemExit(f"ANCHOR NOT UNIQUE in {path}: {old[:100]!r} ({s.count(old)})")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("patched", path)


# ---------------------------------------------------------------- Game rules
p = "Minesweeper/Game/MinesweeperGame.swift"

sub(
    p,
    """    private(set) var revealedSafeCount = 0

    @ObservationIgnored private let minePlacer: MinePlacer
""",
    """    private(set) var revealedSafeCount = 0
    let mistakesAllowed: Int
    private(set) var mistakesRemaining: Int

    @ObservationIgnored private let minePlacer: MinePlacer
""",
)

sub(
    p,
    """    init(
        configuration: BoardConfiguration,
        minePlacer: @escaping MinePlacer = MineGenerator.firstClickSafe
    ) {
        self.configuration = configuration
        self.minePlacer = minePlacer
        self.cells = Array(repeating: Cell(), count: configuration.cellCount)
    }
""",
    """    init(
        configuration: BoardConfiguration,
        mistakesAllowed: Int = 0,
        minePlacer: @escaping MinePlacer = MineGenerator.firstClickSafe
    ) {
        self.configuration = configuration
        self.mistakesAllowed = min(3, max(0, mistakesAllowed))
        self.mistakesRemaining = self.mistakesAllowed
        self.minePlacer = minePlacer
        self.cells = Array(repeating: Cell(), count: configuration.cellCount)
    }
""",
)

sub(
    p,
    """            if cells[index].hasMine {
                lose(explodedAt: index)
                return true
            }
""",
    """            if cells[index].hasMine {
                consumeMistake(at: index)
                return true
            }
""",
)

sub(
    p,
    """        for neighbour in hiddenNeighbours {
            if cells[neighbour].hasMine {
                lose(explodedAt: neighbour)
                return true
            }
        }

        for neighbour in hiddenNeighbours {
            revealFlood(from: neighbour)
        }
""",
    """        for neighbour in hiddenNeighbours where cells[neighbour].hasMine {
            consumeMistake(at: neighbour)
            if status == .lost { return true }
        }

        for neighbour in hiddenNeighbours where !cells[neighbour].hasMine {
            revealFlood(from: neighbour)
        }
""",
)

sub(
    p,
    """    // MARK: - End of game
""",
    """    private func consumeMistake(at index: Int) {
        if mistakesRemaining > 0 {
            mistakesRemaining -= 1
            cells[index].state = .flagged
            flagCount += 1
            return
        }
        lose(explodedAt: index)
    }

    func revealRandomSafeCell() -> Bool {
        guard status.isActive else { return false }
        if status == .ready {
            let opening = cells.indices.randomElement() ?? 0
            prepareBoard(openingIndex: opening)
            status = .playing
            startedAt = .now
        }
        let candidates = cells.indices.filter { !cells[$0].hasMine && cells[$0].state == .hidden }
        guard let index = candidates.randomElement() else { return false }
        revealFlood(from: index)
        finishIfWon()
        return true
    }

    // MARK: - End of game
""",
)

# ---------------------------------------------------------------- Game model
p = "Minesweeper/Game/GameModel.swift"

sub(
    p,
    """        static let stats = "minesweeper.stats.v1"
""",
    """        static let stats = "minesweeper.stats.v1"
        static let forgiveness = "minesweeper.forgiveness"
""",
)

sub(
    p,
    """    private(set) var isFlagMode: Bool
    private(set) var recordedGameID: UUID?
""",
    """    private(set) var isFlagMode: Bool
    private(set) var recordedGameID: UUID?
    private(set) var forgiveness: Int
""",
)

sub(
    p,
    """        difficulty = savedDifficulty
        game = MinesweeperGame(configuration: savedDifficulty.configuration)
        stats = Self.loadStats(from: defaults)
        isFlagMode = defaults.object(forKey: Keys.flagMode) as? Bool ?? false
""",
    """        difficulty = savedDifficulty
        let savedForgiveness = min(3, max(0, defaults.integer(forKey: Keys.forgiveness)))
        forgiveness = savedForgiveness
        game = MinesweeperGame(
            configuration: savedDifficulty.configuration,
            mistakesAllowed: savedForgiveness
        )
        stats = Self.loadStats(from: defaults)
        isFlagMode = defaults.object(forKey: Keys.flagMode) as? Bool ?? false
""",
)

sub(
    p,
    """        game = MinesweeperGame(configuration: difficulty.configuration)
        result = nil
""",
    """        game = MinesweeperGame(
            configuration: difficulty.configuration,
            mistakesAllowed: forgiveness
        )
        result = nil
""",
)

sub(
    p,
    """    func toggleFlagMode() {
        isFlagMode.toggle()
        defaults.set(isFlagMode, forKey: Keys.flagMode)
        Haptics.selection()
    }
""",
    """    func toggleFlagMode() {
        isFlagMode.toggle()
        defaults.set(isFlagMode, forKey: Keys.flagMode)
        Haptics.selection()
    }

    func setForgiveness(_ value: Int) {
        let clamped = min(3, max(0, value))
        forgiveness = clamped
        defaults.set(clamped, forKey: Keys.forgiveness)
        startNewGame()
    }

    func openRandomSafeCell() {
        let before = game.revealedSafeCount
        guard game.revealRandomSafeCell() else { return }
        let newlyRevealed = max(0, game.revealedSafeCount - before)
        provideFeedbackForMove(newlyRevealed: newlyRevealed)
        recordResultIfNeeded()
        Haptics.selection()
    }
""",
)

# ---------------------------------------------------------------- HUD + secret
p = "Minesweeper/Views/HUDView.swift"

sub(
    p,
    """    let game: MinesweeperGame
    let onReset: () -> Void
""",
    """    let game: MinesweeperGame
    let onReset: () -> Void
    var onSecret: (() -> Void)? = nil
""",
)

sub(
    p,
    """            MineCounter(value: game.remainingMines)
                .frame(maxWidth: .infinity, alignment: .leading)

            divider
""",
    """            MineCounter(value: game.remainingMines)
                .frame(maxWidth: .infinity, alignment: .leading)

            if game.mistakesAllowed > 0 {
                MistakeCounter(game: game)
            }

            divider
""",
)

sub(
    p,
    """struct ResetFaceButton: View {
    @Environment(\\.gamePalette) private var palette
    let status: GameStatus
    let action: () -> Void
    var diameter: CGFloat = 51
""",
    """private struct MistakeCounter: View {
    @Environment(\\.gamePalette) private var palette
    let game: MinesweeperGame

    var body: some View {
        VStack(spacing: 3) {
            Text("护盾")
                .font(.gameRounded(9, weight: .bold))
                .tracking(0.5)
                .foregroundStyle(palette.secondaryInk)
            HStack(spacing: 2) {
                Image(systemName: "heart.fill")
                    .font(.system(size: 10, weight: .bold))
                    .foregroundStyle(palette.coral)
                Text("\\(game.mistakesRemaining)")
                    .font(.gameMono(18, weight: .bold))
                    .foregroundStyle(palette.ink)
                    .contentTransition(.numericText(countsDown: true))
                    .animation(.snappy(duration: 0.22), value: game.mistakesRemaining)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("剩余护盾")
        .accessibilityValue("\\(game.mistakesRemaining) 次")
    }
}

struct ResetFaceButton: View {
    @Environment(\\.gamePalette) private var palette
    let status: GameStatus
    let action: () -> Void
    var onSecret: (() -> Void)? = nil
    var diameter: CGFloat = 51
    @State private var didSecret = false
""",
)

sub(
    p,
    """    var body: some View {
        Button(action: action) {
            Text(face)
""",
    """    var body: some View {
        Button(action: {
            if didSecret {
                didSecret = false
                return
            }
            action()
        }) {
            Text(face)
""",
)

sub(
    p,
    """        .accessibilityIdentifier("face-button")
    }
}
""",
    """        .accessibilityIdentifier("face-button")
        .onLongPressGesture(minimumDuration: 1.0) {
            didSecret = true
            onSecret?()
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
                didSecret = false
            }
        }
    }
}
""",
)

# ---------------------------------------------------------------- Other HUDs
p = "Minesweeper/Views/FullScreenHUD.swift"
sub(
    p,
    """    let onToggleOrientation: () -> Void
""",
    """    let onToggleOrientation: () -> Void
    var onSecret: (() -> Void)? = nil
""",
)
sub(
    p,
    """            ResetFaceButton(status: game.status, action: onReset, diameter: 38)
""",
    """            ResetFaceButton(status: game.status, action: onReset, onSecret: onSecret, diameter: 38)
""",
)

p = "Minesweeper/Views/LandscapeSidebar.swift"
sub(
    p,
    """    let onEnterFullScreen: () -> Void
""",
    """    let onEnterFullScreen: () -> Void
    var onSecret: (() -> Void)? = nil
""",
)
sub(
    p,
    """            ResetFaceButton(status: game.status, action: onReset, diameter: 38)
""",
    """            ResetFaceButton(status: game.status, action: onReset, onSecret: onSecret, diameter: 38)
""",
)

# ---------------------------------------------------------------- Settings UI
p = "Minesweeper/Views/HelpSheet.swift"
sub(
    p,
    """    @State private var detent: PresentationDetent = .large
""",
    """    @State private var detent: PresentationDetent = .large
    let model: GameModel
""",
)
sub(
    p,
    """                introCard
                stepsCard
""",
    """                introCard
                forgivenessCard
                stepsCard
""",
)
sub(
    p,
    """    private var introCard: some View {
""",
    """    private var forgivenessCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Image(systemName: "heart.fill")
                    .font(.system(size: 12, weight: .bold))
                    .foregroundStyle(palette.coral)
                Text("爱心护盾")
                    .font(.gameRounded(13, weight: .bold))
                    .foregroundStyle(palette.ink)
                Spacer(minLength: 4)
                Text("\\(model.forgiveness) / 3")
                    .font(.gameMono(12, weight: .bold))
                    .foregroundStyle(palette.secondaryInk)
            }

            Picker("容错次数", selection: Binding(
                get: { model.forgiveness },
                set: { model.setForgiveness($0) }
            )) {
                Text("关闭").tag(0)
                Text("1 次").tag(1)
                Text("2 次").tag(2)
                Text("3 次").tag(3)
            }
            .pickerStyle(.segmented)

            Text("踩到地雷时消耗一次护盾，该格会自动插旗，游戏继续。切换后立刻开始新的一局。")
                .font(.gameRounded(11, weight: .regular))
                .foregroundStyle(palette.secondaryInk)
                .lineSpacing(2)
        }
        .padding(15)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glassPanel(cornerRadius: 26)
    }

    private var introCard: some View {
""",
)

# ---------------------------------------------------------------- Wiring
p = "Minesweeper/Views/GameScreen.swift"
sub(
    p,
    """            HelpSheet()
""",
    """            HelpSheet(model: model)
""",
)
sub(
    p,
    """            HUDView(game: model.game) {
                model.startNewGame()
            }
""",
    """            HUDView(
                game: model.game,
                onReset: { model.startNewGame() },
                onSecret: { model.openRandomSafeCell() }
            )
""",
)
sub(
    p,
    """                onEnterFullScreen: enterFullScreen
            )
""",
    """                onEnterFullScreen: enterFullScreen,
                onSecret: { model.openRandomSafeCell() }
            )
""",
)
sub(
    p,
    """                onToggleOrientation: toggleFullScreenOrientation
            )
""",
    """                onToggleOrientation: toggleFullScreenOrientation,
                onSecret: { model.openRandomSafeCell() }
            )
""",
)

print("ALL PATCHES APPLIED")
