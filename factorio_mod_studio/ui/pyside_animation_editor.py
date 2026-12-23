"""Spritesheet preview and frame extraction dialog."""

from pathlib import Path
import re
import shutil

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from .pyside_common import PixmapLabel, resolve_project_path


def _project_image(project, selected, folder="graphics/entities"):
    path = Path(selected).expanduser()
    if not path.is_absolute():
        path = project.path / path
    try:
        return path.relative_to(project.path).as_posix()
    except ValueError:
        destination_folder = project.path / folder
        destination_folder.mkdir(parents=True, exist_ok=True)
        destination = destination_folder / path.name
        if path.resolve() != destination.resolve():
            shutil.copy2(path, destination)
        return destination.relative_to(project.path).as_posix()


class AnimationEditorDialog(QDialog):
    def __init__(self, project, field_key, fields, parent=None):
        super().__init__(parent)
        self.project = project
        self.field_key = field_key
        self.frame_field = (
            "animation_frame_count" if field_key == "animation_path"
            else "run_animation_frame_count"
        )
        self.fields = fields
        self.result_values = {}
        self.pixmap = QPixmap()
        self.frame_index = 0
        self.frame_width = 0
        self.frame_height = 0
        self.columns = 1
        self.available_frames = 0
        self.setWindowTitle("Éditeur d'animation")
        self.resize(850, 700)
        layout = QVBoxLayout(self)
        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(fields[field_key].text())
        self.path_edit.setObjectName("animation-path")
        self.path_edit.editingFinished.connect(self.load_image)
        path_row.addWidget(self.path_edit)
        browse = QPushButton("Parcourir")
        browse.setObjectName("animation-browse")
        browse.clicked.connect(self.browse)
        path_row.addWidget(browse)
        layout.addLayout(path_row)
        geometry = QHBoxLayout()
        geometry.addWidget(QLabel("Frames"))
        self.frames_spin = QSpinBox()
        self.frames_spin.setObjectName("animation-frames")
        self.frames_spin.setRange(1, 256)
        frame_editor = fields.get(self.frame_field)
        try:
            initial_frames = int(frame_editor.text() if frame_editor else 2)
        except (TypeError, ValueError):
            initial_frames = 2
        self.frames_spin.blockSignals(True)
        self.frames_spin.setValue(max(1, initial_frames))
        self.frames_spin.blockSignals(False)
        self.frames_spin.valueChanged.connect(self.load_image)
        geometry.addWidget(self.frames_spin)
        geometry.addWidget(QLabel("Largeur frame"))
        self.width_spin = QSpinBox()
        self.width_spin.setObjectName("animation-width")
        self.width_spin.setRange(0, 4096)
        self.width_spin.setSpecialValueText("Auto")
        self.width_spin.valueChanged.connect(self.load_image)
        geometry.addWidget(self.width_spin)
        geometry.addWidget(QLabel("Hauteur frame"))
        self.height_spin = QSpinBox()
        self.height_spin.setObjectName("animation-height")
        self.height_spin.setRange(0, 4096)
        self.height_spin.setSpecialValueText("Auto")
        self.height_spin.valueChanged.connect(self.load_image)
        geometry.addWidget(self.height_spin)
        geometry.addStretch()
        layout.addLayout(geometry)
        self.preview = PixmapLabel("Sélectionne une spritesheet")
        self.preview.setObjectName("animation-preview")
        layout.addWidget(self.preview)
        self.frame_label = QLabel()
        self.frame_label.setObjectName("animation-frame-label")
        layout.addWidget(self.frame_label)
        self.status = QLabel()
        self.status.setObjectName("animation-status")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        controls = QHBoxLayout()
        previous = QPushButton("←")
        previous.setObjectName("animation-prev")
        previous.clicked.connect(self.previous_frame)
        controls.addWidget(previous)
        self.play_button = QPushButton("Lecture")
        self.play_button.setObjectName("animation-play")
        self.play_button.clicked.connect(self.toggle_play)
        controls.addWidget(self.play_button)
        next_button = QPushButton("→")
        next_button.setObjectName("animation-next")
        next_button.clicked.connect(self.next_frame)
        controls.addWidget(next_button)
        extract = QPushButton("Extraire les frames")
        extract.setObjectName("animation-extract")
        extract.clicked.connect(self.extract_frames)
        controls.addWidget(extract)
        controls.addStretch()
        layout.addLayout(controls)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("animation-save")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setObjectName("animation-cancel")
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.timer = QTimer(self)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.next_frame)
        self.load_image()

    def browse(self):
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Choisir une spritesheet",
            str(self.project.path),
            "Images (*.png *.jpg *.jpeg *.webp)",
        )
        if selected:
            self.path_edit.setText(_project_image(self.project, selected))
            self.load_image()

    def load_image(self, *args):
        self.timer.stop()
        self.play_button.setText("Lecture")
        value = self.path_edit.text().strip()
        if not value:
            self.pixmap = QPixmap()
            self.preview.show_pixmap(None)
            self.frame_label.clear()
            self.status.clear()
            return
        path = resolve_project_path(self.project, value)
        if path is None or not path.is_file():
            self.status.setText(
                "Choisis une image du projet ou importe une image du jeu de base via Parcourir."
            )
            return
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            self.status.setText(f"Image illisible : {path}")
            return
        self.pixmap = pixmap
        self.frame_index = 0
        self.update_geometry()
        self.show_frame()

    def update_geometry(self):
        if self.pixmap.isNull():
            self.available_frames = 0
            return
        frames = self.frames_spin.value()
        self.frame_width = self.width_spin.value() or max(1, self.pixmap.width() // frames)
        self.frame_height = self.height_spin.value() or max(1, self.pixmap.height())
        self.columns = max(1, self.pixmap.width() // self.frame_width)
        rows = max(1, self.pixmap.height() // self.frame_height)
        self.available_frames = max(1, self.columns * rows)
        if frames > self.available_frames:
            self.status.setText(
                f"La spritesheet contient {self.available_frames} frames lisibles ; "
                f"seules elles seront extraites."
            )
        else:
            self.status.clear()

    def current_rect(self, index=None):
        index = self.frame_index if index is None else index
        return QRect(
            (index % self.columns) * self.frame_width,
            (index // self.columns) * self.frame_height,
            self.frame_width,
            self.frame_height,
        )

    def show_frame(self):
        if self.pixmap.isNull() or not self.available_frames:
            return
        self.update_geometry()
        self.frame_index = max(0, min(self.frame_index, self.available_frames - 1))
        frame = self.pixmap.copy(self.current_rect())
        self.preview.show_pixmap(
            frame.scaled(
                256, 256,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.frame_label.setText(f"Frame {self.frame_index + 1}/{self.available_frames}")

    def next_frame(self):
        if not self.available_frames:
            return
        self.frame_index = (self.frame_index + 1) % self.available_frames
        self.show_frame()

    def previous_frame(self):
        if not self.available_frames:
            return
        self.frame_index = (self.frame_index - 1) % self.available_frames
        self.show_frame()

    def toggle_play(self):
        if self.timer.isActive():
            self.timer.stop()
            self.play_button.setText("Lecture")
        elif self.available_frames > 1:
            self.timer.start()
            self.play_button.setText("Pause")

    def extract_frames(self):
        if self.pixmap.isNull() or not self.available_frames:
            self.status.setText("Charges d'abord une spritesheet valide.")
            return []
        self.update_geometry()
        stem = Path(self.path_edit.text()).stem
        stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-").lower() or "animation"
        destination = self.project.path / "graphics" / "entities" / "frames" / stem
        destination.mkdir(parents=True, exist_ok=True)
        count = min(self.frames_spin.value(), self.available_frames)
        extracted = []
        for index in range(count):
            target = destination / f"frame_{index + 1:03d}.png"
            if not self.pixmap.copy(self.current_rect(index)).save(str(target)):
                self.status.setText(f"Impossible d'écrire {target}")
                return extracted
            extracted.append(target)
        self.status.setText(f"{len(extracted)} frames extraites dans {destination}")
        return extracted

    def save(self):
        value = self.path_edit.text().strip()
        if value:
            path = resolve_project_path(self.project, value)
            if path is None or not path.is_file():
                self.status.setText("La spritesheet sélectionnée est introuvable.")
                return
            if QPixmap(str(path)).isNull():
                self.status.setText("La spritesheet sélectionnée est illisible.")
                return
            value = _project_image(self.project, path)
        self.result_values = {
            self.field_key: value,
            self.frame_field: str(self.frames_spin.value()),
        }
        self.accept()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)
