import Foundation
import SwiftUI

enum MoveDirection {
    case left, right, up, down
}

struct Tile: Identifiable, Equatable {
    let id: UUID
    var value: Int
    var row: Int
    var col: Int

    init(id: UUID = UUID(), value: Int, row: Int, col: Int) {
        self.id = id
        self.value = value
        self.row = row
        self.col = col
    }
}

final class Game2048Model: ObservableObject {
    @Published private(set) var tiles: [Tile] = []
    @Published private(set) var score: Int = 0
    @Published private(set) var bestScore: Int = 0
    @Published private(set) var isGameOver: Bool = false
    @Published private(set) var hasWon: Bool = false
    @Published private(set) var keepPlaying: Bool = false

    private let size = 4
    private let bestKey = "game2048.bestscore"

    init() {
        bestScore = UserDefaults.standard.integer(forKey: bestKey)
        restart()
    }

    func restart() {
        tiles = []
        score = 0
        isGameOver = false
        hasWon = false
        keepPlaying = false
        spawn()
        spawn()
    }

    func continueAfterWin() {
        keepPlaying = true
        hasWon = false
    }

    var canContinue: Bool {
        hasWon ? keepPlaying : true
    }

    private var occupied: Set<String> {
        Set(tiles.map { "\($0.row),\($0.col)" })
    }

    private func spawn() {
        let taken = occupied
        var empty: [(Int, Int)] = []
        for r in 0..<size {
            for c in 0..<size where !taken.contains("\(r),\(c)") {
                empty.append((r, c))
            }
        }
        guard let spot = empty.randomElement() else { return }
        let value = Int.random(in: 0..<10) == 0 ? 4 : 2
        tiles.append(Tile(value: value, row: spot.0, col: spot.1))
    }

    func move(_ direction: MoveDirection) {
        guard !isGameOver, canContinue else { return }

        let lines: [[(Int, Int)]] = (0..<size).map { line in
            (0..<size).map { index in
                switch direction {
                case .left:  return (line, index)
                case .right: return (line, size - 1 - index)
                case .up:    return (index, line)
                case .down:  return (size - 1 - index, line)
                }
            }
        }

        var remaining = tiles
        var newTiles: [Tile] = []
        var gained = 0

        for coords in lines {
            let lineTiles = coords.compactMap { pos -> Int? in
                remaining.firstIndex(where: { $0.row == pos.0 && $0.col == pos.1 })
            }.map { remaining[$0] }

            // Remove the line's tiles from the pool
            for tile in lineTiles {
                if let idx = remaining.firstIndex(where: { $0.id == tile.id }) {
                    remaining.remove(at: idx)
                }
            }

            let values = lineTiles.map { $0.value }
            var merged: [Int] = []
            var i = 0
            while i < values.count {
                if i + 1 < values.count && values[i] == values[i + 1] {
                    let doubled = values[i] * 2
                    merged.append(doubled)
                    gained += doubled
                    i += 2
                } else {
                    merged.append(values[i])
                    i += 1
                }
            }

            // place merged values along the line coordinates
            for (slot, value) in merged.enumerated() {
                let pos = coords[slot]
                newTiles.append(Tile(value: value, row: pos.0, col: pos.1))
                if value == 2048 { hasWon = true }
            }
        }

        let before = Set(tiles.map { "\($0.id):\($0.value):\($0.row),\($0.col)" })
        let after = Set(newTiles.map { "\($0.id):\($0.value):\($0.row),\($0.col)" })
        guard before != after else { return }

        tiles = newTiles
        score += gained
        if score > bestScore {
            bestScore = score
            UserDefaults.standard.set(bestScore, forKey: bestKey)
        }
        spawn()

        if !hasMovesAvailable() {
            isGameOver = true
        }
    }

    private func hasMovesAvailable() -> Bool {
        if tiles.count < size * size { return true }
        let grid = gridValues()
        for r in 0..<size {
            for c in 0..<size {
                let v = grid[r][c]
                if c + 1 < size && grid[r][c + 1] == v { return true }
                if r + 1 < size && grid[r + 1][c] == v { return true }
            }
        }
        return false
    }

    private func gridValues() -> [[Int]] {
        var grid = Array(repeating: Array(repeating: 0, count: size), count: size)
        for tile in tiles where tile.row < size && tile.col < size {
            grid[tile.row][tile.col] = tile.value
        }
        return grid
    }
}
