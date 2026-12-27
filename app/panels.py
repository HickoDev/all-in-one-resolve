"""Tool selection and editors. Keep every local edit on the same source until changed."""
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QFrame, QButtonGroup, QWidget, QFileDialog

from core import ASPECTS, EDIT_INPUTS, LANGUAGES, AUDIO
from widgets import row, column, frame, Segments
from style import art, label, button, icon, MINT, MUTED

TOOLS = [
    ('download', 'Video downloader', 'film'),
    ('image', 'Remove background', 'cutout'),
    ('captions', 'AI subtitles', 'captions'),
    ('silence', 'Silence remover', 'scissors'),
    ('voice', 'Voice cleaner', 'voice'),
    ('reframe', 'Auto reframe', 'reframe'),
    ('palette', 'Color palette', 'palette'),
]

# Each control entry is (job key, caption, visible choices, default index, optional values).
OPTIONS = {
    'captions': [
        ('language', 'Spoken language', list(LANGUAGES), 0, None),
        ('lines', 'Caption length', ['Standard', 'Short'], 0, None)],
    'silence': [
        ('room', 'Background noise', ['Quiet', 'Normal', 'Noisy'], 1, None),
        ('pause', 'Minimum pause', ['0.4 s', '0.7 s', '1.2 s', '2 s'], 1, [.4, .7, 1.2, 2]),
        ('padding', 'Space around speech', ['Tight', 'Natural', 'Relaxed'], 1, None)],
    'voice': [
        ('strength', 'Noise reduction', ['Light', 'Balanced', 'Strong'], 1, None),
        ('output', 'Export', ['Keep video', 'Audio only  ·  WAV'], 0, ['Video', 'WAV'])],
    'reframe': [
        ('ratio', 'Aspect ratio', list(ASPECTS), 0, None),
        ('focus', 'Follow', ['Auto', 'Motion', 'Center'], 0, None)],
    'palette': [
        ('colors', 'Maximum colors', ['3 colors', '5 colors', '7 colors'], 1, [3, 5, 7])],
}

DETAILS = {
    'captions': ('Generate subtitles', 'Editable SRT  ·  Whisper Base',
                 'Auto detects the spoken language. Short captions work well on vertical videos. '
                 'Review the text and timing before delivery.'),
    'silence': ('Remove silence', 'MP4 or WAV  ·  Matched cuts',
                'Quiet, Normal and Noisy use −45, −35 and −28 dB. Natural leaves 0.15 s on each side of speech.'),
    'voice': ('Clean voice', '48 kHz  ·  MP4 or WAV',
              'Reduce steady background noise and low rumble, then even out the voice level. '
              'Start with Light for clean recordings.'),
    'reframe': ('Reframe video', 'MP4  ·  Original audio included when available',
                'Auto follows prominent faces, then motion and contrast. Center locks the crop. '
                'Check the result when several people share the shot.'),
    'palette': ('Extract palette', 'PNG reference card  ·  Copyable HEX colors',
                'Find the dominant colors in an image or across 12 video frames. Transparent areas are ignored.'),
}


class Sidebar(QFrame):
    changed = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName('nav')
        self.setFixedWidth(207)
        self.group = QButtonGroup(self)
        panel = column(self, 4, (10, 21, 10, 17))
        top = row(spacing=9, margins=(10, 0, 0, 0))
        top.addWidget(art('logo', 33))
        top.addWidget(label('All in One', 'brand'))
        top.addStretch()
        panel.addLayout(top)
        panel.addSpacing(12)
        for i, (key, name, symbol) in enumerate(TOOLS):
            if i in (0, 2, 5):
                panel.addSpacing(14)
                panel.addWidget(label({0: 'MEDIA', 2: 'SPEECH', 5: 'PICTURE'}[i], 'group'))
                panel.addSpacing(3)
            b = button(name, symbol, 'navItem')
            b.setCheckable(True)
            b.toggled.connect(lambda on, key=symbol, target=b: target.setIcon(icon(key, 18, MINT if on else MUTED)))
            self.group.addButton(b, i)
            panel.addWidget(b)
        panel.addStretch()
        footer = row(margins=(10, 12, 8, 0))
        footer.addWidget(label('v1.1', 'tag'))
        footer.addWidget(label('DaVinci Resolve', 'helper'))
        footer.addStretch()
        panel.addLayout(footer)
        self.select(0)
        self.group.idClicked.connect(self.changed)

    def current(self):
        return self.group.checkedId()

    def select(self, i):
        self.group.button(i).setChecked(True)


class EditPanel(QWidget):
    changed = Signal()
    error = Signal(str)

    def __init__(self, mode, get_latest):
        super().__init__()
        self.mode = mode
        self.path = None
        self.get_latest = get_latest
        self.controls = {}
        self.buttons = []
        layout = column(self, 0)
        source = row()
        kind = {'reframe': 'video', 'palette': 'image or video'}.get(mode, 'audio or video')
        source.addWidget(label('Source ' + kind, 'heading'))
        source.addStretch()
        latest = button('Use last export', 'file', 'mini', MINT)
        latest.clicked.connect(self.last)
        source.addWidget(latest)
        layout.addLayout(source)
        layout.addSpacing(9)
        self.browse = button('Drop a file here or click to browse', 'upload', 'filePick', MINT)
        self.browse.setFixedHeight(68 if mode != 'silence' else 54)
        self.browse.clicked.connect(self.pick)
        layout.addWidget(self.browse)
        for key, name, choices, current, values in OPTIONS[mode]:
            layout.addSpacing(13 if mode == 'silence' else 20)
            layout.addWidget(label(name, 'heading'))
            layout.addSpacing(7)
            controls = Segments(choices, current)
            controls.changed.connect(lambda _: self.changed.emit())
            self.controls[key] = (controls, values or choices)
            layout.addWidget(controls)
        if mode == 'palette':
            layout.addSpacing(18)
            self.samples = row(spacing=5)
            self.hint = label('Your swatches will appear here.', 'muted')
            self.samples.addWidget(self.hint, 1, Qt.AlignCenter)
            self.samples.setContentsMargins(0, 6, 0, 6)
            layout.addLayout(self.samples)
        layout.addStretch()
        layout.addSpacing(15)
        note = frame('note')
        inner = column(note, 4, (13, 10, 13, 10))
        inner.addWidget(label(DETAILS[mode][1], 'good'))
        detail = label(DETAILS[mode][2], 'helper')
        detail.setWordWrap(True)
        inner.addWidget(detail)
        layout.addWidget(note)

    def last(self):
        file = self.get_latest()
        if file and file.suffix.lower() in EDIT_INPUTS[self.mode] and file.is_file():
            self.set_source(file)
        else:
            self.error.emit('No compatible last export. Choose a file from disk.')

    def pick(self):
        types = ' '.join('*'+x for x in EDIT_INPUTS[self.mode])
        path, _ = QFileDialog.getOpenFileName(self, 'Choose source', '', 'Supported files ('+types+')')
        if path:
            self.set_source(Path(path))

    def set_source(self, file):
        self.path = file
        self.browse.setIcon(icon('file', 18, MINT))
        self.browse.setText('  ' + self.browse.fontMetrics().elidedText(file.name, Qt.ElideMiddle, 325))
        self.browse.setToolTip(str(file))
        if self.mode == 'voice':
            controls, _ = self.controls['output']
            audio = file.suffix.lower() in AUDIO
            controls.group.button(0).setEnabled(not audio)
            controls.select(1 if audio else 0)
        if self.mode == 'palette':
            self.swatches([])
        self.changed.emit()

    def job(self):
        fields = {key: values[seg.current()] for key, (seg, values) in self.controls.items()}
        return dict(mode=self.mode, source=str(self.path or ''), **fields)

    def swatches(self, colors):
        for b in self.buttons:
            self.samples.removeWidget(b)
            b.deleteLater()
        self.buttons.clear()
        self.hint.setVisible(not colors)
        for code in colors:
            r, g, b = (int(code[i:i+2], 16) for i in (1, 3, 5))
            ink = '#111722' if .299*r + .587*g + .114*b > 145 else '#ffffff'
            swatch = button(code, tip='Copy '+code)
            swatch.setStyleSheet('QPushButton {background:'+code+';color:'+ink+';padding:2px;'
                                 'font:600 12px Consolas;min-height:65px;border:1px solid #47505b;}'
                                 'QPushButton:hover{border:2px solid #ffffff;}')
            swatch.setFixedHeight(80)
            swatch.clicked.connect(lambda _, c=code: self.copy_color(c))
            self.samples.addWidget(swatch, 1)
            self.buttons.append(swatch)

    def copy_color(self, code):
        QApplication.clipboard().setText(code)
        self.hint.setToolTip('Copied ' + code)
        from PySide6.QtWidgets import QToolTip
        from PySide6.QtGui import QCursor
        QToolTip.showText(QCursor.pos(), 'Copied ' + code, self)
