"""All in One • Windows companion for DaVinci Resolve."""
import ctypes
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import Qt, QEvent, QSettings, QStandardPaths, QTimer
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import (QApplication, QWidget, QLineEdit, QStackedWidget, QFileDialog,
                                QMessageBox, QProgressBar, QScrollArea)

from core import (DATA, AUDIO, QUALITIES, IMAGES, VIDEOS, Problem, check, span, clock,
                  output_path, remember, EDIT_INPUTS, EXPORTS)
from panels import Sidebar, EditPanel, TOOLS, DETAILS
from widgets import row, column, frame, Segments, Elided, DropZone, Result, Worker
from style import art, label, button, icon, CSS, MINT, MUTED, INK


class Window(QWidget):
    def __init__(self):
        super().__init__()
        DATA.mkdir(exist_ok=True, parents=True)
        self.settings = QSettings(str(DATA / 'preferences.ini'), QSettings.IniFormat)
        default = Path(QStandardPaths.writableLocation(QStandardPaths.MoviesLocation)) / 'All in One'
        self.folder = Path(self.settings.value('folder', str(default)))
        self.task = self.pending = self.temp = self.photo = self.local = None
        self.cancelled = False
        self.setObjectName('root')
        self.setWindowTitle('All in One')
        self.setWindowIcon(icon('logo', 64))
        self.setAcceptDrops(True)
        self.setMinimumSize(691, 505)
        outer = row(self, 0)
        self.tabs = Sidebar()
        outer.addWidget(self.tabs)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        self.body = QWidget()
        scroll.setWidget(self.body)
        main = column(self.body, 0, (24, 20, 24, 20))
        head = row(spacing=10)
        self.title = label(TOOLS[0][1], 'title')
        head.addWidget(self.title)
        head.addStretch()
        self.pin = button('', 'pin', 'bare', tip='Keep window on top')
        self.pin.setCheckable(True)
        self.pin.clicked.connect(self.toggle_pin)
        head.addWidget(self.pin)
        help_btn = button('', 'help', 'bare', tip='How to use All in One')
        help_btn.clicked.connect(self.help)
        head.addWidget(help_btn)
        main.addLayout(head)
        main.addSpacing(20)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.video_page())
        self.pages.addWidget(self.image_page())
        self.editors = {}
        for mode, _, _ in TOOLS[2:]:
            editor = EditPanel(mode, lambda: self.result.file)
            editor.changed.connect(self.refresh)
            editor.error.connect(lambda text: self.message(text, 'bad'))
            self.editors[mode] = editor
            self.pages.addWidget(editor)
        self.tabs.changed.connect(self.switch)
        main.addWidget(self.pages, 1)
        main.addSpacing(16)
        line = frame('divider')
        line.setFixedHeight(1)
        main.addWidget(line)
        main.addSpacing(11)
        save = row(spacing=10)
        save.addWidget(art('folder', 19))
        self.folder_label = Elided()
        self.folder_label.set(self.folder)
        save.addWidget(self.folder_label, 1)
        self.browse = button('Change', role='mini', tip='Choose output folder')
        self.browse.clicked.connect(self.change_folder)
        save.addWidget(self.browse)
        main.addLayout(save)
        main.addSpacing(12)
        self.go = button('Download video', 'download', 'main', INK)
        self.go.setFixedHeight(47)
        self.go.clicked.connect(self.start_or_cancel)
        main.addWidget(self.go)
        main.addSpacing(10)
        self.status = label('', 'helper')
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(20)
        main.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        main.addWidget(self.bar)
        self.bar.hide()
        self.result = Result()
        main.addWidget(self.result)
        self.result.hide()
        latest = DATA / 'latest.txt'
        try:
            path = Path(latest.read_text('utf-8'))
            if path.suffix.lower() in EXPORTS and path.is_file():
                self.result.updateFile(path)
                self.result.show()
        except (OSError, UnicodeError):
            pass
        self.refresh()
        self.resize(760, min(685 if self.result.isHidden() else 750,
                             max(440, self.screen().availableGeometry().height() - 95)))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setFocus()

    def video_page(self):
        page = QWidget()
        content = column(page, 0)
        top = row()
        top.addWidget(label('Video source', 'heading'))
        top.addStretch()
        local = button('Open file', 'folder', 'mini', MINT, 'Trim a local video')
        local.clicked.connect(self.open_video)
        top.addWidget(local)
        content.addLayout(top)
        content.addSpacing(8)
        self.source_box = frame('input')
        source = row(self.source_box, 9, (12, 6, 6, 6))
        source.addWidget(art('link', 18))
        self.url = QLineEdit()
        self.url.setObjectName('url')
        self.url.setPlaceholderText('Paste a video link')
        self.url.setClearButtonEnabled(True)
        self.url.installEventFilter(self)
        self.url.textChanged.connect(self.source_changed)
        source.addWidget(self.url, 1)
        paste = button('Paste', 'paste')
        paste.clicked.connect(lambda: self.url.setText(QApplication.clipboard().text().strip()))
        source.addWidget(paste)
        content.addWidget(self.source_box)
        content.addSpacing(9)
        brands = row(spacing=6)
        for name in ('YouTube', 'Facebook', 'Instagram'):
            brands.addWidget(art(name.lower(), 15))
            brands.addWidget(label(name, 'helper'))
            brands.addSpacing(9)
        brands.addStretch()
        content.addLayout(brands)
        content.addSpacing(23)
        tr = row()
        tr.addWidget(label('Time range', 'heading'))
        tr.addStretch()
        self.range = Segments(['Full video', 'Trim clip'])
        self.range.changed.connect(self.refresh)
        tr.addWidget(self.range)
        content.addLayout(tr)
        content.addSpacing(12)
        times = row(spacing=12)
        self.times = []
        for title, hint in [('Start', '00:00:00'), ('End', 'End of video')]:
            single = column(spacing=6)
            single.addWidget(label(title, 'muted'))
            entry = QLineEdit()
            entry.setObjectName('time')
            entry.setPlaceholderText(hint)
            entry.setMaxLength(18)
            entry.setAccessibleName(title + ' time')
            entry.setToolTip('Click to trim. Use seconds, MM:SS or HH:MM:SS. Milliseconds are optional.')
            entry.installEventFilter(self)
            entry.textEdited.connect(self.time_edited)
            single.addWidget(entry)
            self.times.append(entry)
            times.addLayout(single, 1)
            if len(self.times) == 1:
                mid = column()
                mid.addSpacing(22)
                mid.addWidget(art('arrow', 17))
                times.addLayout(mid)
        content.addLayout(times)
        content.addSpacing(8)
        self.time_hint = label('', 'helper')
        content.addWidget(self.time_hint)
        content.addStretch()
        content.addSpacing(18)
        quality_heading = row()
        quality_heading.addWidget(label('Maximum quality', 'heading'))
        quality_heading.addStretch()
        quality_heading.addWidget(label('MP4   /   H.264', 'helper'))
        content.addLayout(quality_heading)
        content.addSpacing(9)
        value = self.settings.value('quality', '1080p')
        index = list(QUALITIES).index(value) if value in QUALITIES else 1
        self.quality = Segments(list(QUALITIES), index)
        self.quality.changed.connect(lambda i: self.settings.setValue('quality', list(QUALITIES)[i]))
        content.addWidget(self.quality)
        return page

    def image_page(self):
        page = QWidget()
        content = column(page, 0)
        bar = row()
        bar.addWidget(label('Source image', 'heading'))
        bar.addStretch()
        choose = button('Choose image', 'folder', 'mini', MINT)
        choose.clicked.connect(self.open_image)
        bar.addWidget(choose)
        content.addLayout(bar)
        content.addSpacing(10)
        self.drop = DropZone()
        self.drop.clicked.connect(self.open_image)
        content.addWidget(self.drop, 1)
        content.addSpacing(10)
        footer = row()
        self.im_name = Elided()
        self.im_name.set('Original size  ·  Transparent PNG')
        footer.addWidget(self.im_name, 1)
        self.compare = button('Hold for original', 'eye')
        self.compare.pressed.connect(lambda: self.drop.showFile(self.photo))
        self.compare.released.connect(lambda: self.drop.showFile(self.cutout_result))
        self.compare.hide()
        footer.addWidget(self.compare)
        self.clear = button('', 'close', 'bare', tip='Clear image')
        self.clear.clicked.connect(self.clear_image)
        self.clear.hide()
        footer.addWidget(self.clear)
        content.addLayout(footer)
        return page

    def eventFilter(self, obj, event):
        if obj is getattr(self, 'url', None) and event.type() in (QEvent.FocusIn, QEvent.FocusOut):
            self.source_box.setProperty('active', event.type() == QEvent.FocusIn)
            self.restyle(self.source_box)
        if obj in getattr(self, 'times', []) and event.type() == QEvent.MouseButtonPress and not self.range.current():
            self.range.select(1)
            self.refresh()
        return super().eventFilter(obj, event)

    @staticmethod
    def restyle(widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def toggle_pin(self, checked):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
        self.pin.setIcon(icon('pin', 18, MINT if checked else MUTED))
        self.show()

    def help(self):
        QMessageBox.information(self, 'All in One   •   Quick guide',
            'VIDEO\nPaste a public video link or open a file. Choose Full video or Trim clip. '
            'Enter seconds, MM:SS or HH:MM:SS.sss. Leave End empty to keep the rest. '
            'Quality is an upper limit. Best keeps source dimensions when possible.\n\n'
            'Only use media you have permission to download. Some sites need a temporary full download. '
            'Sign-in, private and protected videos are not supported.\n\n'
            'IMAGE\nChoose a photo to save a new transparent PNG. Processing stays on this PC.\n\n'
            'LOCAL EDITS\nChoose a tool, then drop a compatible file or click Use last export. '
            'Remove silence before generating subtitles so the timings match. '
            'Subtitles use Whisper Base, downloaded once if missing. '
            'Click a palette swatch to copy its HEX code.\n\n'
            'RESOLVE\nDrag the green result row into the Media Pool, or choose Workspace → Scripts → '
            'All in One - Import latest. Keep exported files in place once imported.')

    def switch(self, i):
        mode, name, _ = TOOLS[i]
        self.title.setText(name)
        self.pages.setCurrentIndex(i)
        if mode in self.editors and not self.editors[mode].path:
            for file in (getattr(self, 'recent_source', None), self.local, self.photo):
                if file and file.suffix.lower() in EDIT_INPUTS[mode] and file.is_file():
                    self.editors[mode].set_source(file)
                    break
        self.refresh()

    def source_changed(self, text):
        if text != str(self.local):
            self.local = None
        self.refresh()

    def time_edited(self):
        self.range.select(1)
        self.refresh()

    def message(self, text, role='helper'):
        self.status.setObjectName(role)
        self.restyle(self.status)
        self.status.setText(text)

    def refresh(self, *_):
        if self.task:
            return
        mode, _, symbol = TOOLS[self.tabs.current()]
        self.go.setObjectName('main')
        self.restyle(self.go)
        if mode in self.editors:
            self.go.setIcon(icon(symbol, 19, INK))
            self.go.setText('  ' + DETAILS[mode][0])
            if self.editors[mode].path:
                self.recent_source = self.editors[mode].path
            self.message('First use downloads a 148 MB model. Speech stays local.' if mode == 'captions'
                         and not (DATA/'models'/'whisper-base'/'model.bin').is_file()
                         else 'Processed locally  ·  Your original stays unchanged')
            return
        image = self.tabs.current() == 1
        clip = bool(self.range.current())
        if not clip:
            for entry in self.times:
                entry.clear()
        try:
            start, end = span(self.job())
            hint = ('Duration   ' + clock(end-start)) if end is not None else (
                'From ' + clock(start) + ' to the end' if start else 'Enter seconds, MM:SS or HH:MM:SS')
        except Problem:
            hint = 'Enter seconds, MM:SS or HH:MM:SS'
        self.time_hint.setText(hint)
        self.go.setIcon(icon('cutout' if image else 'download', 19, INK))
        self.go.setText('  ' + ('Remove background' if image else
                        ('Export' if self.local else 'Download') + (' clip' if clip else ' video')))
        self.message('Processed locally  ·  Your original stays unchanged' if image else
                     ('A new MP4 will be saved alongside your other exports.' if self.local else
                      'Use only videos you have permission to download.'))

    def job(self):
        mode = TOOLS[self.tabs.current()][0]
        if mode in self.editors:
            return self.editors[mode].job()
        image = self.tabs.current() == 1
        return dict(mode='image' if image else ('local' if self.local else 'web'),
                    source=str(self.photo or '') if image else self.url.text().strip(),
                    trim=bool(self.range.current()), start=self.times[0].text(), end=self.times[1].text(),
                    quality=list(QUALITIES)[self.quality.current()])

    def change_folder(self):
        directory = QFileDialog.getExistingDirectory(self, 'Save exports to', str(self.folder if self.folder.exists() else self.folder.parent))
        if directory:
            self.folder = Path(directory)
            self.folder_label.set(self.folder)
            self.settings.setValue('folder', str(self.folder))
            self.refresh()

    def open_video(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose a video', '', 'Video (' + ' '.join('*'+x for x in VIDEOS) + ')')
        if path:
            self.choose(Path(path))

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Choose an image', '', 'Image (' + ' '.join('*'+x for x in IMAGES) + ')')
        if path:
            self.choose(Path(path))

    def clear_image(self):
        self.drop.showFile(None)
        self.photo = None
        self.compare.hide()
        self.clear.hide()
        self.im_name.set('Original size  ·  Transparent PNG')
        self.refresh()

    def choose(self, path):
        mode = TOOLS[self.tabs.current()][0]
        if mode in EDIT_INPUTS and path.suffix.lower() in EDIT_INPUTS[mode]:
            self.editors[mode].set_source(path)
            return
        if path.suffix.lower() in AUDIO:
            self.tabs.select(2)
            self.switch(2)
            self.editors['captions'].set_source(path)
            return
        if path.suffix.lower() in IMAGES:
            self.tabs.select(1)
            self.switch(1)
            self.clear_image()
            if not self.drop.showFile(path):
                self.message('Cannot preview this image. Try a smaller JPG or PNG.', 'bad')
                return
            self.photo = path
            self.recent_source = path
            self.im_name.set(path.name)
            self.clear.show()
        elif path.suffix.lower() in VIDEOS:
            self.tabs.select(0)
            self.switch(0)
            self.local = path
            self.recent_source = path
            self.url.setText(str(path))
            self.url.setCursorPosition(len(str(path)))
        else:
            self.message('Drop a supported image or video file.', 'bad')
            return
        self.refresh()

    def dragEnterEvent(self, event):
        if not self.task and event.mimeData().hasUrls() and len(event.mimeData().urls()) == 1:
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.task or not event.mimeData().hasUrls():
            return
        url = event.mimeData().urls()[0]
        if url.isLocalFile():
            self.choose(Path(url.toLocalFile()))
        else:
            self.tabs.select(0)
            self.switch(0)
            self.url.setText(url.toString())
        event.acceptProposedAction()

    def start_or_cancel(self):
        if self.task:
            self.cancelled = True
            self.message('Cancelling…')
            self.task.stop()
            return
        job = self.job()
        try:
            check(job)
            self.folder.mkdir(exist_ok=True, parents=True)
            self.temp = tempfile.TemporaryDirectory(prefix='.aio-', dir=self.folder, ignore_cleanup_errors=True)
            job['tmp'] = self.temp.name
            self.task = Worker(job)
        except Problem as exc:
            self.message(str(exc), 'bad')
            return
        except OSError:
            self.cleanup()
            self.message('Cannot start processing. Check the output folder and installation.', 'bad')
            return
        self.cancelled = False
        self.pending = None
        self.lock(True)
        self.go.setObjectName('stop')
        self.restyle(self.go)
        self.go.setIcon(icon('close', 18, '#ffc4b3'))
        self.go.setText('  Cancel')
        self.bar.setRange(0, 0)
        self.bar.show()
        self.message('Starting…', 'muted')
        self.task.message.connect(self.progress)
        self.task.ended.connect(self.finished)
        self.task.start()

    def lock(self, busy):
        for widget in (self.tabs, self.pages, self.browse):
            widget.setEnabled(not busy)

    def progress(self, msg):
        if self.cancelled:
            return
        if msg.get('done') or msg.get('error'):
            self.pending = msg
            return
        value = msg.get('progress', -1)
        self.bar.setRange(0, 100 if value >= 0 else 0)
        self.bar.setValue(max(0, value))
        self.message(msg.get('message', '') + (f'   {value}%' if value >= 0 else ''), 'muted')

    def finished(self):
        self.task.group.close()
        self.task = None
        self.lock(False)
        self.bar.hide()
        self.refresh()
        try:
            if self.cancelled:
                self.message('Cancelled. No new file was saved.')
                return
            if not self.pending or not self.pending.get('done'):
                self.message((self.pending or {}).get('error', 'The worker stopped. Check available memory and disk space.'), 'bad')
                return
            suffix = self.pending['suffix']
            final = output_path(self.folder, self.pending['title'], suffix)
            (Path(self.temp.name) / ('render' + suffix)).rename(final)
            if self.pending.get('colors'):
                self.editors['palette'].swatches(self.pending['colors'])
            elif suffix == '.png':
                if self.drop.showFile(final):
                    self.cutout_result = final
                    self.im_name.set('Transparent PNG  ·  ' + final.name)
                    self.compare.show()
            elif not self.compare.isHidden():
                self.drop.showFile(self.photo)
                self.compare.hide()
                self.im_name.set(self.photo.name)
            if self.result.isHidden():
                self.resize(self.width(), min(self.height()+66, self.screen().availableGeometry().height()-85))
            self.result.updateFile(final)
            self.result.show()
            self.message(self.pending.get('note') or f'Saved  ·  {final.stat().st_size / 1048576:.2f} MB', 'good')
            try:
                remember(final)
            except OSError:
                self.message('Saved. Drag the result into Resolve to import.', 'good')
            QTimer.singleShot(0, lambda: self.findChild(QScrollArea).ensureWidgetVisible(self.result))
        except (OSError, Problem):
            self.message('Cannot save this result. Check disk space or choose a shorter folder path.', 'bad')
        finally:
            self.cleanup()

    def cleanup(self):
        if self.temp:
            self.temp.cleanup()
            self.temp = None

    def closeEvent(self, event):
        if self.task:
            if QMessageBox.question(self, 'All in One', 'Cancel this job and close the window?',
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                event.ignore()
                return
            if self.task:
                self.cancelled = True
                self.task.stop()
                self.cleanup()
        event.accept()


def application():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(CSS)
    palette = app.palette()
    palette.setColor(QPalette.PlaceholderText, QColor('#8791a2'))
    palette.setColor(QPalette.Window, QColor('#14171d'))
    palette.setColor(QPalette.WindowText, QColor('#eef2f7'))
    app.setPalette(palette)
    return app


if __name__ == '__main__':
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AllInOne.Resolve.1')
    app = application()
    window = Window()
    if '--verify' in sys.argv:
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        window.show()
        app.processEvents()
        if window.grab().isNull():
            sys.exit(1)
        window.close()
    else:
        window.show()
        sys.exit(app.exec())
