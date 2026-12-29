from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .Helpers.VersionHelper import PROJECT_URL, get_program_version


class AboutWidget(QDialog):
    def __init__(self, *args):
        super().__init__(*args)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(QApplication.translate("About", "About"))
        self.resize(480, 200)

        icon = QLabel()
        icon.setMinimumSize(128, 128)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(QPixmap("./assets/icons/icon.png").scaledToWidth(128))

        title = QLabel(f"HyperDrive v{get_program_version()}")
        font = title.font()
        font.setPointSize(16)
        title.setFont(font)
        description = QLabel(
            QApplication.translate("About", "A stream helper for fighting game tournaments.")
        )
        description.setWordWrap(True)

        pages = [
            (QApplication.translate("About", "Source Code"), PROJECT_URL),
            (QApplication.translate("About", "Releases"), f"{PROJECT_URL}/releases"),
            (QApplication.translate("About", "Report an Issue"), f"{PROJECT_URL}/issues"),
        ]
        links = QLabel(" · ".join(f'<a href="{url}">{text}</a>' for text, url in pages))
        links.setTextFormat(Qt.TextFormat.RichText)
        links.setOpenExternalLinks(True)
        license = QLabel(QApplication.translate("About", "Released under the MIT License."))

        layout = QHBoxLayout(self)
        layout.setSpacing(24)
        layout.addWidget(icon)
        text = QVBoxLayout()
        for label in (title, description, links, license):
            text.addWidget(label)
        text.addStretch()
        layout.addLayout(text)
