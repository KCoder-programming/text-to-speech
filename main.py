__version__ = "v2.0"

"""
Edge-TTS Desktop Application

A PySide6-based desktop application for converting text to speech using
Microsoft Edge TTS. Supports multiple voices, adjustable speech parameters,
and subtitle (SRT) generation.

Features:
- Multi-language voice support
- Adjustable rate, pitch, and volume
- Audio generation and playback
- Subtitle (.srt) generation
- User settings persistence

Author: KCoder-programming
License: MIT
"""

from os import path, startfile
from shutil import copy
from tempfile import TemporaryDirectory
import json
import sys
import edge_tts
import asyncio
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QFileDialog, QMessageBox, QComboBox, QLabel, QPlainTextEdit,
    QSpinBox, QSlider, QMainWindow, QGridLayout
)
from PySide6.QtGui import QIcon, QFont
from PySide6.QtCore import Qt

async def refresh_voices():
    BASE_DIR = path.abspath("data")
    try:
        voices_list = await edge_tts.list_voices()
        voices = {}
        for voice in voices_list:
            name = voice['FriendlyName'].partition(' - ')
            if name[2].endswith(" (Preview)"):
                name = (name[0], ' - ', name[2].removesuffix(" (Preview)"))
            if name[2] not in voices:
                voices[name[2]] = []
            personality = str(voice.get("VoiceTag", ""))[9:].replace("'", "").replace("{", "").replace("}", "").replace("],", "],\n")
            voices[name[2]].append((f"{name[0].removeprefix('Microsoft ').removesuffix(' Online (Natural)')}\t{voice['Gender']}", voice["ShortName"], personality))
    except Exception as e:
        with open(path.join(BASE_DIR, "error.log"), "w", encoding="utf-8") as f:
            f.write(str(e))
        return str(e)
    
    with open(path.join(BASE_DIR, "voices.json"), "w", encoding="utf-8") as f:
        json.dump(voices, f)
    return voices
    
def format_signed(value, suffix):
    return f"+{value}{suffix}" if value >= 0 else f"{value}{suffix}"
    
class TTSApp(QMainWindow):
    """
    Main application window for the Edge-TTS desktop app.

    Handles:
    - UI layout and interactions
    - Voice selection and settings
    - Text-to-speech generation
    - Audio playback and saving
    - Subtitle generation
    """
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Edge-TTS Service")
        self.setWindowIcon(QIcon(path.join(path.abspath("data"), "icon.ico")))

        self.audio_path = None
        self.subtitle_path = None
        # Create temporary directory for runtime files
        self.temp_dir_obj = TemporaryDirectory("_temp", "Edge_TTS_", path.abspath("data"))
        self.temp_dir = self.temp_dir_obj.name
        BASE_DIR = path.join(path.abspath("data"), "voices.json")
        if not path.exists(BASE_DIR):
            result = asyncio.run(refresh_voices())
            if isinstance(result, str):
                self.voices_data = {}
                QMessageBox.critical(self, "Error", result)
            else:
                self.voices_data = result
                self.statusBar().showMessage("Ready")
        else:
            with open(BASE_DIR, 'r', encoding='utf-8') as f:
                self.voices_data = json.load(f)
                self.statusBar().showMessage("Ready")

        central_widget = QWidget()
        top_layout = QGridLayout()
        layout = QVBoxLayout()

        self.text_box = QPlainTextEdit()
        self.text_box.setPlaceholderText("Enter text here...")
        self.text_box.setFont(QFont("Arial", 13))
        self.text_box.wheelEvent = self.wheelEvent_textinput.__get__(self)

        layout.addSpacing(5)
        label1 = QLabel("Text-to-Speech Generator")
        label1.setFont(QFont('Halveta', 16, QFont.Weight.Bold))
        layout.addWidget(label1)
        layout.addSpacing(15)
        layout.addStretch(1)

        self.refresh_btn = QPushButton("Refresh Voices")
        self.refresh_btn.setFont(QFont("Arial", 12))
        layout.addWidget(self.refresh_btn)
        layout.addSpacing(8)

        label2 = QLabel("Select Language:\t")
        label2.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        layout.addWidget(label2)
        layout.addSpacing(2)
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(list(self.voices_data.keys())) # type: ignore 
        self.lang_combo.setFont(QFont("Arial", 11))
        layout.addWidget(self.lang_combo)
        layout.addSpacing(8)

        label3 = QLabel("Select Voice:\t")
        label3.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        layout.addWidget(label3)
        layout.addSpacing(2)
        self.voice_combo = QComboBox()
        self.voice_combo.setFont(QFont("Arial", 11))
        layout.addWidget(self.voice_combo)
        layout.addSpacing(1)
        self.voice_details = QLabel()
        self.voice_details.setFont(QFont("Arial", 8, QFont.Weight.Light))
        layout.addWidget(self.voice_details)
        layout.addSpacing(10)
        layout.addStretch(1)

        slider_grid = QGridLayout()
        self.rate_slider, self.rate_spin = self.add_slider_row(slider_grid, 0, "Rate:\t", -100, 100, "%")
        self.vol_slider, self.vol_spin = self.add_slider_row(slider_grid, 1, "Volume:\t", -100, 100, "%")
        self.pitch_slider, self.pitch_spin = self.add_slider_row(slider_grid, 2, "Pitch:\t", -100, 100, "Hz")
        slider_grid.setColumnStretch(1, 1)
        layout.addLayout(slider_grid)
        layout.addSpacing(10)
        layout.addStretch(2)

        hlayout = QHBoxLayout()
        self.generate_btn = QPushButton("Generate Voice")
        self.generate_btn.setFont(QFont("Arial", 12))
        self.play_btn = QPushButton("Play Audio")
        self.play_btn.setFont(QFont("Arial", 12))
        self.save_audio_btn = QPushButton("Save Audio")
        self.save_audio_btn.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.save_subtitle_btn = QPushButton("Save Subtitle")
        self.save_subtitle_btn.setFont(QFont("Arial", 12, QFont.Weight.Bold))

        layout.addWidget(self.generate_btn)
        layout.addSpacing(4)
        layout.addWidget(self.play_btn)
        layout.addSpacing(4)
        hlayout.addWidget(self.save_subtitle_btn)
        hlayout.addWidget(self.save_audio_btn)
        layout.addLayout(hlayout)
        layout.addStretch(1)

        top_layout.addLayout(layout, 0, 0)
        top_layout.addWidget(self.text_box, 0, 1)
        top_layout.setColumnStretch(1, 2)
        top_layout.setColumnStretch(0, 1)
        central_widget.setLayout(top_layout)
        self.setCentralWidget(central_widget)
        self.update_voices()

        self.lang_combo.currentTextChanged.connect(self.update_voices)
        self.voice_combo.currentTextChanged.connect(self.update_voice_details)
        self.refresh_btn.clicked.connect(self.refresh_audio)
        self.generate_btn.clicked.connect(lambda: asyncio.run(self.generate_clicked()))
        self.play_btn.clicked.connect(self.play_audio)
        self.save_audio_btn.clicked.connect(self.save_audio)
        self.save_subtitle_btn.clicked.connect(self.save_subtitle)

        if path.exists(path.join(path.abspath("data"), "data.json")):
            with open(path.join(path.abspath("data"), "data.json"), "r", encoding="utf-8") as f:
                user_data = json.load(f)
            self.showMaximized() if user_data.get("maximized", False) else self.showNormal()
            if user_data.get("language") in self.voices_data:
                self.lang_combo.setCurrentText(user_data["language"])
                if user_data.get("voice") in {v[0] for v in self.voices_data[user_data["language"]]}:
                    self.voice_combo.setCurrentText(user_data["voice"])
            self.rate_slider.setValue(user_data.get("rate", 0))
            self.vol_slider.setValue(user_data.get("volume", 0))
            self.pitch_slider.setValue(user_data.get("pitch", 0))

    def add_slider_row(self, grid, row, label_text, min_val, max_val, suffix):
        label = QLabel(label_text)
        slider = QSlider(Qt.Orientation.Horizontal)
        spinbox = QSpinBox()

        slider.setRange(min_val, max_val)
        spinbox.setRange(min_val, max_val)
        spinbox.setSuffix(suffix)

        slider.valueChanged.connect(spinbox.setValue)
        spinbox.valueChanged.connect(slider.setValue)

        grid.addWidget(label, row, 0)
        grid.addWidget(slider, row, 1)
        grid.addWidget(spinbox, row, 2)

        return slider, spinbox

    def update_voices(self):
        voice_list = self.voices_data.get(self.lang_combo.currentText(), [])
        self.voice_combo.clear()
        self.voice_combo.addItems([i[0] for i in voice_list])
        self.voice_details.setText(voice_list[0][2] if voice_list else "")

    def update_voice_details(self):
        lang = self.voices_data.get(self.lang_combo.currentText(), [])
        voice_name = self.voice_combo.currentText()
        for v in lang:
            if v[0] == voice_name:
                self.voice_details.setText(v[2])
                break

    async def generate_clicked(self):
        """
        Generates speech audio and subtitles from input text.

        Workflow:
        - Validates input text
        - Retrieves selected voice and parameters
        - Streams audio and subtitle data using edge-tts
        - Saves audio (.mp3) and subtitle (.srt) files

        Raises:
            Shows error box if generation fails
        """
        text = self.text_box.toPlainText().strip()
        if not text.strip() or not self.voice_combo.currentText().strip():
            QMessageBox.warning(self, "Warning", "No text!")
            return
        self.generate_btn.setEnabled(False)
        self.play_btn.setEnabled(False)
        voice = next((v[1] for v in self.voices_data[self.lang_combo.currentText()] if v[0] == self.voice_combo.currentText()), '')

        rate = format_signed(self.rate_slider.value(), "%")
        volume = format_signed(self.vol_slider.value(), "%")
        pitch = format_signed(self.pitch_slider.value(), "Hz")

        temp_dir = self.temp_dir
        self.audio_path = path.join(temp_dir, "tts_audio.mp3")
        self.subtitle_path = path.join(temp_dir, "tts_subtitle.srt")

        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, volume=volume, pitch=pitch)
            submaker = edge_tts.SubMaker()
            with open(self.audio_path, "wb") as audio_file:
                # Stream audio and subtitle data from edge-tts
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_file.write(chunk["data"]) # type: ignore
                    elif chunk["type"] == "SentenceBoundary":
                        submaker.feed(chunk)
            with open(self.subtitle_path, "w", encoding="utf-8") as f:
                f.write(submaker.get_srt())
            self.statusBar().showMessage("Done")
            QMessageBox.information(self, "Success", "Voice generated!")
        except Exception as e:
            self.audio_path, self.subtitle_path = None, None
            QMessageBox.critical(self, "Error", str(e))
            self.statusBar().showMessage("Error")
        finally:
            self.generate_btn.setEnabled(True)
            self.play_btn.setEnabled(True)
    def play_audio(self):
        """
        Plays the generated audio file using the system default media player.

        Displays an error if no audio file is available.
        """
        if self.audio_path and path.exists(self.audio_path):
            startfile(self.audio_path)
        else:
            QMessageBox.warning(self, "Error", "Generate audio first!")

    def save_audio(self):
        """
        Opens a file dialog to save the generated audio file to user-selected location.

        Copies the temporary audio file to the chosen destination.
        """
        if not self.audio_path or not path.exists(self.audio_path):
            QMessageBox.warning(self, "Error", "No audio to save")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Save Audio", "", "MP3 Files (*.mp3)")

        if file_path:
            copy(self.audio_path, file_path)
            QMessageBox.information(self, "Saved", "File saved successfully!")

    def save_subtitle(self):
        """
        Saves the generated subtitle (.srt) file to a user-selected location.

        Displays an error if subtitle file is not available.
        """
        if not self.subtitle_path or not path.exists(self.subtitle_path):
            QMessageBox.warning(self, "Error", "No subtitles to save")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Save Subtitle", "", "SubRip Subtitle files (*.srt)")

        if file_path:
            copy(self.subtitle_path, file_path)
            QMessageBox.information(self, "Saved", "File saved successfully!")

    def refresh_audio(self):
        """
        Loads available voices from JSON or external source.

        Updates:
        - Language dropdown
        - Voice selection dropdown

        Ensures UI reflects current available voices.
        """
        result = asyncio.run(refresh_voices())
        if isinstance(result, str):
            QMessageBox.critical(self, "Error", result)
        else:
            self.voices_data = result
            self.lang_combo.clear()
            self.lang_combo.addItems(list(self.voices_data.keys()))
            self.update_voices()
            QMessageBox.information(self, "Success", "Voice list refreshed")

    def wheelEvent_textinput(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.text_box.zoomIn(1)
            else:
                self.text_box.zoomOut(1)
        else:
            QPlainTextEdit.wheelEvent(self.text_box, event)

    def closeEvent(self, event):
        reply = QMessageBox.question(self, "Exit", "Unsaved audio will be lost. Continue?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            user_data = {
                "maximized": self.isMaximized(),
                "language": self.lang_combo.currentText(),
                "voice": self.voice_combo.currentText(),
                "rate": self.rate_slider.value(),
                "volume": self.vol_slider.value(),
                "pitch": self.pitch_slider.value()
            }
            with open(path.join(path.abspath("data"), "data.json"), "w", encoding="utf-8") as f:
                json.dump(user_data, f)
            self.temp_dir_obj.cleanup()
            event.accept()
        else:
            event.ignore()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TTSApp()
    window.show()
    sys.exit(app.exec())