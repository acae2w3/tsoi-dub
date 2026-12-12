"""XP 风格的图形界面。

    python -m tsoi_dub.gui            # 打开界面
    python -m tsoi_dub.gui --shot a.png   # 渲染一张截图（自检用）

界面只做三件事：选稿 → 选声音 → 出片。所有重活交给 cli 子进程，
这样界面不会因为加载模型而卡死。
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- XP 配色 / 样式
XP_QSS = """
QWidget {
    background-color: #ECE9D8;
    color: #000000;
    font-family: "SimSun", "Tahoma", "MS Shell Dlg 2";
    font-size: 9pt;
}

QGroupBox {
    background-color: #ECE9D8;
    border: 1px solid #D4D0C8;
    border-radius: 4px;
    margin-top: 13px;
    padding: 10px 8px 8px 8px;
    font-weight: bold;
    color: #0A246A;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}

QPushButton {
    background-color: #ECE9D8;
    background-image: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FDFDFC, stop:0.5 #F2F0E7, stop:1 #DCD7C6);
    border: 1px solid #003C74;
    border-radius: 3px;
    padding: 4px 14px;
    min-height: 20px;
}
QPushButton:hover {
    border-color: #F0A30A;
    background-image: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FFFFFF, stop:1 #E8E2CD);
}
QPushButton:pressed {
    background-image: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #D6D2C2, stop:1 #B8B3A0);
    border-style: inset;
}
QPushButton:disabled {
    color: #A0A0A0;
    border-color: #B8B4A6;
    background-image: none;
    background-color: #E4E1D4;
}

QPushButton#primary {
    font-weight: bold;
    min-width: 116px;
    border: 1px solid #003C74;
    outline: 1px solid #7BA2D0;
    outline-offset: -3px;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #7F9DB9;
    padding: 2px 4px;
    min-height: 18px;
    selection-background-color: #316AC5;
    selection-color: #FFFFFF;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
QDoubleSpinBox:disabled {
    background-color: #F4F3EC;
    color: #808080;
}

QComboBox::drop-down {
    width: 17px;
    border-left: 1px solid #7F9DB9;
    background-color: #ECE9D8;
    background-image: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FDFDFC, stop:1 #DCD7C6);
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #7F9DB9;
    selection-background-color: #316AC5;
    selection-color: #FFFFFF;
}

QProgressBar {
    background-color: #FFFFFF;
    border: 1px solid #7F9DB9;
    height: 18px;
    text-align: center;
    font-size: 8pt;
}
QProgressBar::chunk {
    background-color: #3DBE3A;
    background-image: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #9BE49B, stop:1 #2E9B2B);
    margin: 1px;
}

QTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #7F9DB9;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 8pt;
}

QLabel#status { color: #000080; }
QLabel#hint   { color: #666666; font-size: 8pt; }
"""

TITLE_H = 28


class TitleBar:
    """自绘的 XP Luna 蓝色标题栏（无边框窗口，可拖动）。"""

    def __init__(self, QtWidgets, QtCore, QtGui, win, title: str):
        self.QtGui = QtGui
        self.QtCore = QtCore
        self.win = win

        self.bar = QtWidgets.QWidget(win)
        self.bar.setFixedHeight(TITLE_H)
        self.bar.setObjectName("titlebar")
        self._painter_title = title
        self._drag = None

        lay = QtWidgets.QHBoxLayout(self.bar)
        lay.setContentsMargins(8, 3, 4, 3)
        lay.setSpacing(3)

        self.label = QtWidgets.QLabel(title)
        f = self.label.font()
        f.setBold(True)
        f.setPointSize(9)
        self.label.setFont(f)
        self.label.setStyleSheet("color: #FFFFFF; background: transparent;")
        lay.addWidget(self.label)
        lay.addStretch(1)

        btn_qss = """
        QPushButton {
            color: #FFFFFF; font-size: 9pt; font-weight: bold;
            border: 1px solid #FFFFFF; border-radius: 3px;
            background-color: #1E6FD9; min-width: 20px; max-width: 20px;
            min-height: 16px; max-height: 16px; padding: 0;
        }
        QPushButton:hover { background-color: #3F8BEA; }
        QPushButton:pressed { background-color: #0B4FB0; }
        """
        close_qss = """
        QPushButton {
            color: #FFFFFF; font-size: 9pt; font-weight: bold;
            border: 1px solid #FFFFFF; border-radius: 3px;
            background-color: #C43B1C; min-width: 20px; max-width: 20px;
            min-height: 16px; max-height: 16px; padding: 0;
        }
        QPushButton:hover { background-color: #E05A2B; }
        QPushButton:pressed { background-color: #8E2A12; }
        """
        self.btn_min = QtWidgets.QPushButton("—")
        self.btn_close = QtWidgets.QPushButton("✕")
        self.btn_min.setStyleSheet(btn_qss)
        self.btn_close.setStyleSheet(close_qss)
        for b in (self.btn_min, self.btn_close):
            b.setFocusPolicy(QtCore.Qt.NoFocus)
            lay.addWidget(b)

        self.btn_min.clicked.connect(win.showMinimized)
        self.btn_close.clicked.connect(win.close)

        self._paint = self._make_paint()
        self.bar.paintEvent = self._paint
        self.bar.mousePressEvent = self._press
        self.bar.mouseMoveEvent = self._move
        self.bar.mouseReleaseEvent = self._release

    def _make_paint(self):
        QPainter, QLinearGradient, QColor = self.QtGui.QPainter, self.QtGui.QLinearGradient, self.QtGui.QColor

        def paint(event):  # noqa: ANN001
            p = QPainter(self.bar)
            g = QLinearGradient(0, 0, 0, TITLE_H)
            g.setColorAt(0.0, QColor(0x0A, 0x59, 0xD8))
            g.setColorAt(0.5, QColor(0x3C, 0x8B, 0xF0))
            g.setColorAt(1.0, QColor(0x0B, 0x4F, 0xB0))
            p.fillRect(self.bar.rect(), g)
            p.end()

        return paint

    def _press(self, e) -> None:  # noqa: ANN001
        self._drag = e.globalPos() - self.win.frameGeometry().topLeft()

    def _move(self, e) -> None:  # noqa: ANN001
        if self._drag is not None and (e.buttons() & self.QtCore.Qt.LeftButton):
            self.win.move(e.globalPos() - self._drag)

    def _release(self, _e) -> None:  # noqa: ANN001
        self._drag = None


class MainWindow:
    def __init__(self, QtWidgets, QtCore, QtGui):
        self.QtWidgets = QtWidgets
        self.QtCore = QtCore
        self.QtGui = QtGui

        W = QtWidgets
        self.win = W.QWidget()
        self.win.setWindowTitle("崔嗓子 · 俄语解说配音")
        self.win.setWindowFlags(QtCore.Qt.FramelessWindowHint)
        self.win.setFixedSize(566, 706)
        self.win.setStyleSheet(XP_QSS)

        self.proc = QtCore.QProcess(self.win)
        self.proc.setProcessChannelMode(QtCore.QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._on_out)
        self.proc.finished.connect(self._on_finished)

        self._build()

    # ------------------------------------------------------------ UI
    def _build(self) -> None:
        W = self.QtWidgets
        outer = W.QVBoxLayout(self.win)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # 标题栏
        self.titlebar = TitleBar(self.QtWidgets, self.QtCore, self.QtGui,
                                 self.win, "崔嗓子 · 俄语解说配音")
        outer.addWidget(self.titlebar.bar)

        body = W.QWidget()
        outer.addWidget(body, 1)
        lay = W.QVBoxLayout(body)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)

        # ① 解说稿
        g1 = W.QGroupBox("① 解说稿（俄语）")
        l1 = W.QHBoxLayout(g1)
        self.txt_in = W.QLineEdit()
        self.txt_in.setPlaceholderText("选择一个 .txt 文件……")
        b1 = W.QPushButton("浏览…")
        b1.clicked.connect(self._pick_text)
        l1.addWidget(self.txt_in, 1)
        l1.addWidget(b1)
        lay.addWidget(g1)

        # ② 声音
        g2 = W.QGroupBox("② 声音")
        f2 = W.QGridLayout(g2)
        f2.setHorizontalSpacing(10)
        f2.setVerticalSpacing(6)

        f2.addWidget(W.QLabel("换声引擎"), 0, 0)
        self.engine = W.QComboBox()
        self.engine.addItems(["RVC（最像，推荐）", "Seed-VC（备选）"])
        self.engine.currentIndexChanged.connect(self._sync_enable)
        f2.addWidget(self.engine, 0, 1, 1, 3)

        f2.addWidget(W.QLabel("音色强度"), 1, 0)
        self.index_rate = W.QDoubleSpinBox()
        self.index_rate.setRange(0.0, 1.0)
        self.index_rate.setSingleStep(0.05)
        self.index_rate.setValue(0.75)
        f2.addWidget(self.index_rate, 1, 1)

        f2.addWidget(W.QLabel("辅音保护"), 1, 2)
        self.protect = W.QDoubleSpinBox()
        self.protect.setRange(0.0, 0.5)
        self.protect.setSingleStep(0.05)
        self.protect.setValue(0.33)
        f2.addWidget(self.protect, 1, 3)

        f2.addWidget(W.QLabel("移调（半音）"), 2, 0)
        self.pitch = W.QSpinBox()
        self.pitch.setRange(-12, 12)
        self.pitch.setValue(0)
        f2.addWidget(self.pitch, 2, 1)

        f2.addWidget(W.QLabel("TTS 音色"), 2, 2)
        self.voice = W.QComboBox()
        self.voice.addItems(["dmitry（男）", "svetlana（女）"])
        f2.addWidget(self.voice, 2, 3)

        hint = W.QLabel("音色强度越高越像崔，太高会含糊；移调 -2 更低沉。")
        hint.setObjectName("hint")
        f2.addWidget(hint, 3, 0, 1, 4)
        lay.addWidget(g2)

        # ③ 输出
        g3 = W.QGroupBox("③ 输出音轨")
        l3 = W.QHBoxLayout(g3)
        self.out_in = W.QLineEdit()
        self.out_in.setPlaceholderText("成品 .wav 保存位置……")
        b3 = W.QPushButton("另存为…")
        b3.clicked.connect(self._pick_out)
        l3.addWidget(self.out_in, 1)
        l3.addWidget(b3)
        lay.addWidget(g3)

        # 进度
        self.bar = W.QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        lay.addWidget(self.bar)
        self.status = W.QLabel("就绪")
        self.status.setObjectName("status")
        lay.addWidget(self.status)

        # 按钮行
        row = W.QHBoxLayout()
        self.btn_start = W.QPushButton("开始生成")
        self.btn_start.setObjectName("primary")
        self.btn_start.clicked.connect(self._start)
        self.btn_stop = W.QPushButton("停止")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop)
        self.btn_open = W.QPushButton("打开输出目录")
        self.btn_open.clicked.connect(self._open_dir)
        row.addWidget(self.btn_start)
        row.addWidget(self.btn_stop)
        row.addStretch(1)
        row.addWidget(self.btn_open)
        lay.addLayout(row)

        # 日志
        g4 = W.QGroupBox("日志")
        l4 = W.QVBoxLayout(g4)
        self.log = W.QTextEdit()
        self.log.setReadOnly(True)
        l4.addWidget(self.log)
        lay.addWidget(g4, 1)

        self._sync_enable()

    # ------------------------------------------------------------ 交互
    def _sync_enable(self) -> None:
        is_rvc = self.engine.currentIndex() == 0
        for w in (self.index_rate, self.protect, self.pitch):
            w.setEnabled(is_rvc)

    def _pick_text(self) -> None:
        W = self.QtWidgets
        p, _ = W.QFileDialog.getOpenFileName(
            self.win, "选择解说稿", str(ROOT / "samples"), "文本文件 (*.txt);;所有文件 (*)")
        if p:
            self.txt_in.setText(p)
            if not self.out_in.text():
                self.out_in.setText(str(ROOT / "out" / (Path(p).stem + ".wav")))

    def _pick_out(self) -> None:
        W = self.QtWidgets
        default = self.out_in.text() or str(ROOT / "out" / "output.wav")
        p, _ = W.QFileDialog.getSaveFileName(self.win, "保存成品", default, "WAV 音频 (*.wav)")
        if p:
            self.out_in.setText(p)

    def _open_dir(self) -> None:
        out = self.out_in.text().strip()
        d = Path(out).parent if out else (ROOT / "out")
        d.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(d))  # noqa: S606
        except Exception as e:  # noqa: BLE001
            self._append(f"[无法打开目录] {e}")

    # ------------------------------------------------------------ 运行
    def _start(self) -> None:
        text = self.txt_in.text().strip()
        out = self.out_in.text().strip()
        if not text or not Path(text).exists():
            self._append("！请先选择一个存在的文稿文件")
            return
        if not out:
            self._append("！请先指定输出路径")
            return

        Path(out).parent.mkdir(parents=True, exist_ok=True)
        self.log.clear()
        self.bar.setValue(0)

        args = [sys.executable, "-m", "tsoi_dub.cli", "dub", text, "-o", out]
        if self.engine.currentIndex() == 0:
            args += ["--engine", "rvc",
                     "--index-rate", f"{self.index_rate.value():.2f}",
                     "--protect", f"{self.protect.value():.2f}",
                     "--pitch", str(self.pitch.value())]
        else:
            args += ["--engine", "seedvc"]
        args += ["--voice", "dmitry" if self.voice.currentIndex() == 0 else "svetlana"]

        self._append("> " + " ".join(args[2:]))
        self.status.setText("正在生成……")
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.proc.setWorkingDirectory(str(ROOT))
        self.proc.start(args[0], args[1:])

    def _stop(self) -> None:
        if self.proc.state() != self.QtCore.QProcess.NotRunning:
            self.proc.kill()
            self._append("已中断")

    def _on_out(self) -> None:
        raw = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        for line in re.split(r"[\r\n]+", raw):
            line = line.strip()
            if not line:
                continue
            if re.match(r"^\d+%\|", line) or line.endswith("it/s]"):
                continue
            self._append(line)
            m = re.search(r"TTS (\d+)/(\d+)", line)
            if m:
                cur, tot = int(m.group(1)), int(m.group(2))
                self.bar.setValue(int(10 + 60 * cur / max(tot, 1)))
                self.status.setText(f"合成语音 {cur}/{tot}")
                continue
            if "2/3" in line:
                self.bar.setValue(72)
                self.status.setText("换成崔的音色……")
            elif "3/3" in line:
                self.bar.setValue(92)
                self.status.setText("响度标准化……")
            elif line.startswith("完成"):
                self.bar.setValue(100)

    def _on_finished(self, code: int, _status) -> None:
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        if code == 0:
            self.bar.setValue(100)
            self.status.setText("完成")
            self._append("✔ 已生成：" + self.out_in.text())
        else:
            self.status.setText("失败")
            self._append(f"✘ 进程退出码 {code}")

    def _append(self, s: str) -> None:
        self.log.append(s)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def run(self) -> None:
        self.win.show()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    shot = None
    if "--shot" in argv:
        i = argv.index("--shot")
        shot = argv[i + 1] if i + 1 < len(argv) else "shot.png"

    from PyQt5 import QtCore, QtGui, QtWidgets

    app = QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Windows")
    win = MainWindow(QtWidgets, QtCore, QtGui)
    win.run()

    if shot:
        def grab():
            win.win.grab().save(shot)
            print(f"截图已保存: {shot}")
            app.quit()

        QtCore.QTimer.singleShot(700, grab)

    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
