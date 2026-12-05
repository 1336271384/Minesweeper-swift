import SwiftUI

struct ContentView: View {
    @StateObject private var game = Game2048Model()

    var body: some View {
        ZStack {
            Color(red: 0.98, green: 0.96, blue: 0.91)
                .ignoresSafeArea()

            VStack(spacing: 20) {
                header
                board
                footer
            }
            .padding(.horizontal, 20)
            .padding(.top, 28)
            .padding(.bottom, 16)

            if game.isGameOver {
                resultOverlay(title: "游戏结束", message: "得分 \(game.score)")
            } else if game.hasWon {
                resultOverlay(title: "达成 2048!", message: "还要继续吗?", showContinue: true)
            }
        }
    }

    private var header: some View {
        HStack(alignment: .bottom) {
            VStack(alignment: .leading, spacing: 4) {
                Text("2048")
                    .font(.system(size: 48, weight: .black, design: .rounded))
                    .foregroundColor(Color(red: 0.27, green: 0.24, blue: 0.21))
                Text("滑动合并数字")
                    .font(.subheadline)
                    .foregroundColor(Color(red: 0.47, green: 0.43, blue: 0.38))
            }
            Spacer()
            HStack(spacing: 12) {
                scoreBox(title: "分数", value: game.score)
                scoreBox(title: "最高", value: game.bestScore)
            }
        }
    }

    private func scoreBox(title: String, value: Int) -> some View {
        VStack(spacing: 2) {
            Text(title)
                .font(.caption2)
                .foregroundColor(Color(red: 0.55, green: 0.51, blue: 0.45))
            Text("\(value)")
                .font(.system(size: 20, weight: .bold, design: .rounded))
                .foregroundColor(Color(red: 0.27, green: 0.24, blue: 0.21))
                .lineLimit(1)
                .minimumScaleFactor(0.7)
        }
        .frame(width: 74, height: 54)
        .background(
            RoundedRectangle(cornerRadius: 10)
                .fill(Color(red: 0.91, green: 0.87, blue: 0.80))
        )
    }

    private var board: some View {
        GeometryReader { geo in
            let side = min(geo.size.width, geo.size.height)
            let gap: CGFloat = 10
            let cell = (side - gap * 5) / 4

            ZStack(alignment: .topLeading) {
                RoundedRectangle(cornerRadius: 12)
                    .fill(Color(red: 0.76, green: 0.71, blue: 0.65))

                ForEach(0..<16, id: \.self) { slot in
                    let r = slot / 4
                    let c = slot % 4
                    RoundedRectangle(cornerRadius: 8)
                        .fill(Color(red: 0.83, green: 0.79, blue: 0.73))
                        .frame(width: cell, height: cell)
                        .offset(x: gap + CGFloat(c) * (cell + gap),
                                y: gap + CGFloat(r) * (cell + gap))
                }

                ForEach(game.tiles) { tile in
                    tileView(value: tile.value)
                        .frame(width: cell, height: cell)
                        .offset(x: gap + CGFloat(tile.col) * (cell + gap),
                                y: gap + CGFloat(tile.row) * (cell + gap))
                        .animation(.easeInOut(duration: 0.12), value: game.tiles)
                }
            }
            .frame(width: side, height: side)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .aspectRatio(1, contentMode: .fit)
        .gesture(
            DragGesture(minimumDistance: 24)
                .onEnded { value in
                    let dx = value.translation.width
                    let dy = value.translation.height
                    if abs(dx) > abs(dy) {
                        game.move(dx > 0 ? .right : .left)
                    } else {
                        game.move(dy > 0 ? .down : .up)
                    }
                }
        )
    }

    private func tileView(value: Int) -> some View {
        ZStack {
            RoundedRectangle(cornerRadius: 8)
                .fill(tileColor(value))
            Text("\(value)")
                .font(.system(size: fontSize(for: value), weight: .bold, design: .rounded))
                .foregroundColor(value <= 4 ? Color(red: 0.27, green: 0.24, blue: 0.21) : .white)
                .minimumScaleFactor(0.6)
        }
    }

    private func fontSize(for value: Int) -> CGFloat {
        let digits = String(value).count
        if digits <= 2 { return 36 }
        if digits == 3 { return 30 }
        if digits == 4 { return 24 }
        return 20
    }

    private func tileColor(_ value: Int) -> Color {
        switch value {
        case 2: return Color(red: 0.93, green: 0.89, blue: 0.83)
        case 4: return Color(red: 0.93, green: 0.86, blue: 0.73)
        case 8: return Color(red: 0.96, green: 0.71, blue: 0.49)
        case 16: return Color(red: 0.96, green: 0.61, blue: 0.40)
        case 32: return Color(red: 0.96, green: 0.51, blue: 0.39)
        case 64: return Color(red: 0.95, green: 0.40, blue: 0.33)
        case 128: return Color(red: 0.93, green: 0.80, blue: 0.46)
        case 256: return Color(red: 0.93, green: 0.77, blue: 0.38)
        case 512: return Color(red: 0.92, green: 0.74, blue: 0.30)
        case 1024: return Color(red: 0.92, green: 0.71, blue: 0.23)
        default: return Color(red: 0.90, green: 0.68, blue: 0.17)
        }
    }

    private var footer: some View {
        HStack {
            Button {
                game.restart()
            } label: {
                HStack(spacing: 8) {
                    Image(systemName: "arrow.clockwise")
                    Text("新游戏")
                }
                .font(.headline)
                .foregroundColor(.white)
                .padding(.horizontal, 22)
                .padding(.vertical, 12)
                .background(
                    RoundedRectangle(cornerRadius: 12)
                        .fill(Color(red: 0.42, green: 0.37, blue: 0.32))
                )
            }
            Spacer()
        }
    }

    private func resultOverlay(title: String, message: String, showContinue: Bool = false) -> some View {
        ZStack {
            Color.black.opacity(0.45).ignoresSafeArea()
            VStack(spacing: 18) {
                Text(title)
                    .font(.title.bold())
                    .foregroundColor(Color(red: 0.27, green: 0.24, blue: 0.21))
                Text(message)
                    .font(.headline)
                    .foregroundColor(Color(red: 0.42, green: 0.38, blue: 0.33))

                if showContinue {
                    Button {
                        game.continueAfterWin()
                    } label: {
                        Text("继续玩")
                            .font(.headline)
                            .foregroundColor(.white)
                            .padding(.horizontal, 28)
                            .padding(.vertical, 12)
                            .background(RoundedRectangle(cornerRadius: 12).fill(Color(red: 0.55, green: 0.62, blue: 0.40)))
                    }
                }

                Button {
                    game.restart()
                } label: {
                    Text("再来一局")
                        .font(.headline)
                        .foregroundColor(.white)
                        .padding(.horizontal, 28)
                        .padding(.vertical, 12)
                        .background(RoundedRectangle(cornerRadius: 12).fill(Color(red: 0.42, green: 0.37, blue: 0.32)))
                }
            }
            .padding(32)
            .background(
                RoundedRectangle(cornerRadius: 20)
                    .fill(Color(red: 0.98, green: 0.96, blue: 0.91))
            )
            .padding(.horizontal, 40)
        }
    }
}
