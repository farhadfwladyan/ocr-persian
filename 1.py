# ocr_app.py
import sys
import os
import threading
from pathlib import Path
from PIL import Image
import pytesseract
import pyperclip

from PyQt5 import QtCore, QtGui, QtWidgets

APP_NAME = "ZenithFlow OCR"
SUPPORT_TG = "https://t.me/farhad182f"  # @farhad182f
BRAND = "ZenithFlow"

# If tesseract binary is not in PATH on Windows, optionally set here:
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

class Worker(QtCore.QObject):
    finished = QtCore.pyqtSignal(str)
    error = QtCore.pyqtSignal(str)

    def __init__(self, image_path, lang):
        super().__init__()
        self.image_path = image_path
        self.lang = lang

    @QtCore.pyqtSlot()
    def run(self):
        try:
            text = pytesseract.image_to_string(Image.open(self.image_path), lang=self.lang)
            self.finished.emit(text)
        except Exception as e:
            self.error.emit(str(e))

class OCRWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(880, 620)
        self.setWindowIcon(QtGui.QIcon("logo.png") if Path("logo.png").exists() else QtGui.QIcon())

        # Central widget layout
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        main_layout = QtWidgets.QVBoxLayout(central)
        main_layout.setContentsMargins(16, 12, 16, 12)
        main_layout.setSpacing(12)

        # Header (brand + support)
        header = QtWidgets.QHBoxLayout()
        logo_label = QtWidgets.QLabel()
        logo_label.setFixedSize(72,72)
        if Path("logo.png").exists():
            pix = QtGui.QPixmap("logo.png").scaled(72,72, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            logo_label.setPixmap(pix)
        title = QtWidgets.QLabel(f"<h2 style='margin:0'>{BRAND} <span style='font-size:12px;color:#777;'>— OCR</span></h2>")
        header.addWidget(logo_label, 0, QtCore.Qt.AlignLeft)
        header.addWidget(title, 0, QtCore.Qt.AlignVCenter)
        header.addStretch()
        contact_btn = QtWidgets.QPushButton("پشتیبانی تلگرام")
        contact_btn.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(SUPPORT_TG)))
        header.addWidget(contact_btn)
        main_layout.addLayout(header)

        # Content split: left image area, right text area
        content = QtWidgets.QHBoxLayout()
        content.setSpacing(12)

        # Left: Image preview + controls
        left_card = QtWidgets.QFrame()
        left_card.setFrameShape(QtWidgets.QFrame.StyledPanel)
        left_layout = QtWidgets.QVBoxLayout(left_card)
        left_layout.setSpacing(8)

        self.preview = QtWidgets.QLabel("عکس آپلود نشده\n(تصویر را اینجا بکشید یا دکمه 'باز کردن تصویر' را بزنید)")
        self.preview.setAlignment(QtCore.Qt.AlignCenter)
        self.preview.setFixedSize(420, 420)
        self.preview.setStyleSheet("""
            QLabel {
                border: 2px dashed #bbb;
                border-radius: 8px;
                background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #fafafa, stop:1 #ffffff);
                color: #666;
                padding: 10px;
            }
        """)
        self.preview.setAcceptDrops(True)
        left_layout.addWidget(self.preview, 0, QtCore.Qt.AlignCenter)

        # Buttons row
        btn_row = QtWidgets.QHBoxLayout()
        self.open_btn = QtWidgets.QPushButton("باز کردن تصویر")
        self.open_btn.clicked.connect(self.open_image)
        self.ocr_btn = QtWidgets.QPushButton("استخراج متن")
        self.ocr_btn.clicked.connect(self.start_ocr)
        self.ocr_btn.setEnabled(False)
        btn_row.addWidget(self.open_btn)
        btn_row.addWidget(self.ocr_btn)
        left_layout.addLayout(btn_row)

        # language select & status
        options_row = QtWidgets.QHBoxLayout()
        self.lang_combo = QtWidgets.QComboBox()
        self.lang_combo.addItems(["eng", "fas", "eng+fas"])  # depends on installed tessdata
        options_row.addWidget(QtWidgets.QLabel("زبان:"))
        options_row.addWidget(self.lang_combo)
        options_row.addStretch()
        self.status_label = QtWidgets.QLabel("")
        options_row.addWidget(self.status_label)
        left_layout.addLayout(options_row)

        content.addWidget(left_card, 0)

        # Right: Text output and controls
        right_card = QtWidgets.QFrame()
        right_card.setFrameShape(QtWidgets.QFrame.StyledPanel)
        right_layout = QtWidgets.QVBoxLayout(right_card)
        right_layout.setSpacing(8)

        self.text_edit = QtWidgets.QTextEdit()
        self.text_edit.setPlaceholderText("نتیجهٔ متن استخراج شده اینجا نمایش داده می‌شود...")
        right_layout.addWidget(self.text_edit)

        bottom_row = QtWidgets.QHBoxLayout()
        self.copy_btn = QtWidgets.QPushButton("کپی متن")
        self.copy_btn.clicked.connect(self.copy_text)
        self.copy_btn.setEnabled(False)
        self.save_btn = QtWidgets.QPushButton("ذخیره به فایل")
        self.save_btn.clicked.connect(self.save_text)
        self.save_btn.setEnabled(False)
        bottom_row.addWidget(self.copy_btn)
        bottom_row.addWidget(self.save_btn)
        bottom_row.addStretch()

        right_layout.addLayout(bottom_row)
        content.addWidget(right_card, 1)

        main_layout.addLayout(content)

        # Footer: tips
        footer = QtWidgets.QLabel(
            "نکته: برای فارسی، مطمئن شوید Tesseract با زبان 'fas' نصب شده است. "
            "برای خروجی بهتر از تصاویر با نور مناسب و رزولوشن بالاتر استفاده کنید."
        )
        footer.setWordWrap(True)
        footer.setStyleSheet("color:#666; font-size:12px;")
        main_layout.addWidget(footer)

        # internal state
        self.current_image_path = None
        self.thread = None

        # drag & drop events override
        self.preview.installEventFilter(self)

        # polish UI
        self.apply_styles()

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow { background: #f5f6f8; }
            QPushButton {
                background: #2d89ef; color: white; padding: 8px 12px; border-radius: 6px;
            }
            QPushButton:disabled { background: #9fbff6; color: #eee; }
            QTextEdit { background: white; border: 1px solid #ddd; border-radius: 6px; padding:8px; }
            QComboBox { padding:4px; }
        """)

    def eventFilter(self, obj, event):
        if obj is self.preview:
            if event.type() == QtCore.QEvent.DragEnter:
                if event.mimeData().hasUrls():
                    event.accept()
                    return True
            if event.type() == QtCore.QEvent.Drop:
                urls = event.mimeData().urls()
                if urls:
                    path = urls[0].toLocalFile()
                    if path:
                        self.load_image(path)
                return True
        return super().eventFilter(obj, event)

    def open_image(self):
        fname, _ = QtWidgets.QFileDialog.getOpenFileName(self, "باز کردن تصویر", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif)")
        if fname:
            self.load_image(fname)

    def load_image(self, path):
        try:
            pix = QtGui.QPixmap(path)
            if pix.isNull():
                raise ValueError("قابل باز کردن تصویر نیست.")
            self.current_image_path = path
            scaled = pix.scaled(self.preview.width()-10, self.preview.height()-10, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            self.preview.setPixmap(scaled)
            self.ocr_btn.setEnabled(True)
            self.status_label.setText("تصویر بارگذاری شد")
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "خطا", f"بارگذاری تصویر با خطا مواجه شد:\n{e}")

    def start_ocr(self):
        if not self.current_image_path:
            return
        self.ocr_btn.setEnabled(False)
        self.status_label.setText("در حال استخراج ...")
        lang = self.lang_combo.currentText()
        # start worker thread
        self.thread = QtCore.QThread()
        self.worker = Worker(self.current_image_path, lang)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_ocr_finished)
        self.worker.error.connect(self.on_ocr_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.start()

    def on_ocr_finished(self, text):
        self.text_edit.setPlainText(text.strip())
        self.status_label.setText("استخراج کامل شد")
        self.copy_btn.setEnabled(bool(text.strip()))
        self.save_btn.setEnabled(bool(text.strip()))
        self.ocr_btn.setEnabled(True)

    def on_ocr_error(self, msg):
        QtWidgets.QMessageBox.critical(self, "خطا در OCR", msg)
        self.status_label.setText("خطا")
        self.ocr_btn.setEnabled(True)

    def copy_text(self):
        txt = self.text_edit.toPlainText()
        if txt:
            pyperclip.copy(txt)
            QtWidgets.QToolTip.showText(QtGui.QCursor.pos(), "متن در کلیپ‌بورد کپی شد")

    def save_text(self):
        txt = self.text_edit.toPlainText()
        if not txt:
            return
        fname, _ = QtWidgets.QFileDialog.getSaveFileName(self, "ذخیره متن", f"{BRAND}_ocr_result.txt", "Text Files (*.txt)")
        if fname:
            with open(fname, "w", encoding="utf-8") as f:
                f.write(txt)
            QtWidgets.QMessageBox.information(self, "ذخیره شد", f"متن در فایل ذخیره شد:\n{fname}")

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = OCRWindow()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
