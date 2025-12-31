"""
GUI principale con PySide6
"""
import sys
import os
from pathlib import Path
from typing import Optional
import threading

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QLineEdit, QTextEdit, QCheckBox,
    QProgressBar, QFileDialog, QMessageBox, QGroupBox, QScrollArea,
    QDialog, QTextBrowser
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QWheelEvent

from .pipeline import TranslationPipeline
from .book_pipeline import BookPipeline
from .utils import (
    get_file_info, is_supported_file, check_dependencies,
    check_openai_key, format_size, check_all_dependencies,
    install_all_dependencies, check_python_packages
)
from .config import Config
from .dependency_dialog import DependencyDialog


class NoWheelComboBox(QComboBox):
    """ComboBox che ignora la rotellina del mouse"""
    def wheelEvent(self, event: QWheelEvent):
        """Ignora eventi rotellina del mouse"""
        event.ignore()


class FileDropLabel(QLabel):
    """QLabel con supporto drag & drop e click"""
    file_dropped = Signal(str)
    clicked = Signal()
    
    def __init__(self, text=""):
        super().__init__(text)
        self.setAcceptDrops(True)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """Gestisce drag enter"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        """Gestisce drop file"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            self.file_dropped.emit(file_path)
    
    def mousePressEvent(self, event):
        """Gestisce click"""
        self.clicked.emit()
        super().mousePressEvent(event)


class TranslationThread(QThread):
    """Thread per esecuzione traduzione"""
    progress_updated = Signal(float, str, object)  # progress, step, estimated_time
    log_message = Signal(str)
    finished = Signal(str)  # output_path
    error = Signal(str)
    
    def __init__(self, pipeline: TranslationPipeline):
        super().__init__()
        self.pipeline = pipeline
        # Crea wrapper per i callback che emettono signal
        self.pipeline.progress_callback = lambda p, s, t=None: self.progress_updated.emit(p, s, t)
        self.pipeline.log_callback = lambda m: self.log_message.emit(m)
    
    def run(self):
        try:
            output_path = self.pipeline.run()
            self.finished.emit(output_path)
        except InterruptedError:
            self.error.emit("Operazione annullata")
        except Exception as e:
            self.error.emit(str(e))
    
    def cancel(self):
        if self.pipeline.cancel_flag:
            self.pipeline.cancel_flag.set()


class MainWindow(QMainWindow):
    """Finestra principale"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DocTranslator Local")
        self.setMinimumSize(900, 700)
        self.resize(1000, 800)
        
        self.input_file: Optional[str] = None
        self.translation_thread: Optional[TranslationThread] = None
        self.api_key: Optional[str] = None  # Chiave API inserita manualmente
        self.config = Config()  # Configurazione persistente
        
        # Applica stile moderno globale
        self._apply_modern_style()
        
        self.init_ui()
        
        # Carica impostazioni salvate prima dei controlli
        self.load_saved_settings()
        
        # Verifica setup iniziale (dopo che la finestra è stata mostrata da app.py)
        # Usa QTimer per evitare problemi durante l'inizializzazione
        QTimer.singleShot(100, self.check_initial_setup)
    
    def _ensure_visible(self):
        """Helper per assicurarsi che la finestra sia visibile (evita chiamate duplicate)"""
        if not self.isVisible():
            self.show()
        if not self.isActiveWindow():
            self.raise_()
            self.activateWindow()
    
    def _apply_modern_style(self):
        """Applica stile moderno all'applicazione"""
        modern_stylesheet = """
        /* Stile globale moderno */
        QMainWindow {
            background-color: #f5f7fa;
        }
        
        QWidget {
            font-family: 'Segoe UI', 'Arial', sans-serif;
            font-size: 10pt;
        }
        
        /* GroupBox moderno */
        QGroupBox {
            font-weight: 600;
            font-size: 11pt;
            color: #2c3e50;
            border: 2px solid #e1e8ed;
            border-radius: 12px;
            margin-top: 12px;
            padding-top: 20px;
            background-color: #ffffff;
            padding: 15px;
        }
        
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 15px;
            padding: 0 8px;
            background-color: #ffffff;
            color: #3498db;
        }
        
        /* Label moderni */
        QLabel {
            color: #34495e;
            font-size: 10pt;
        }
        
        /* LineEdit moderno */
        QLineEdit {
            border: 2px solid #e1e8ed;
            border-radius: 8px;
            padding: 8px 12px;
            background-color: #ffffff;
            font-size: 10pt;
            selection-background-color: #3498db;
        }
        
        QLineEdit:focus {
            border: 2px solid #3498db;
            background-color: #f8f9fa;
        }
        
        QLineEdit:hover {
            border: 2px solid #bdc3c7;
        }
        
        /* ComboBox moderno */
        QComboBox {
            border: 2px solid #e1e8ed;
            border-radius: 8px;
            padding: 8px 12px;
            background-color: #ffffff;
            font-size: 10pt;
            min-width: 150px;
        }
        
        QComboBox:hover {
            border: 2px solid #bdc3c7;
        }
        
        QComboBox:focus {
            border: 2px solid #3498db;
        }
        
        QComboBox::drop-down {
            border: none;
            width: 30px;
        }
        
        QComboBox::down-arrow {
            image: none;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid #7f8c8d;
            width: 0;
            height: 0;
        }
        
        QComboBox QAbstractItemView {
            border: 2px solid #3498db;
            border-radius: 8px;
            background-color: #ffffff;
            selection-background-color: #3498db;
            selection-color: #ffffff;
            padding: 4px;
        }
        
        /* TextEdit moderno */
        QTextEdit {
            border: 2px solid #e1e8ed;
            border-radius: 8px;
            padding: 8px;
            background-color: #ffffff;
            font-size: 10pt;
            selection-background-color: #3498db;
        }
        
        QTextEdit:focus {
            border: 2px solid #3498db;
            background-color: #f8f9fa;
        }
        
        QTextEdit:hover {
            border: 2px solid #bdc3c7;
        }
        
        /* CheckBox moderno */
        QCheckBox {
            color: #34495e;
            font-size: 10pt;
            spacing: 8px;
        }
        
        QCheckBox::indicator {
            width: 20px;
            height: 20px;
            border: 2px solid #bdc3c7;
            border-radius: 4px;
            background-color: #ffffff;
        }
        
        QCheckBox::indicator:hover {
            border: 2px solid #3498db;
        }
        
        QCheckBox::indicator:checked {
            background-color: #3498db;
            border: 2px solid #3498db;
            image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTYiIGhlaWdodD0iMTYiIHZpZXdCb3g9IjAgMCAxNiAxNiIgZmlsbD0ibm9uZSIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj4KPHBhdGggZD0iTTEzLjMzMzMgNEw2IDEyTDIuNjY2NjcgOC42NjY2NyIgc3Ryb2tlPSJ3aGl0ZSIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiLz4KPC9zdmc+);
        }
        
        /* PushButton moderno - Primary (Avvia) */
        QPushButton {
            border: none;
            border-radius: 8px;
            padding: 12px 24px;
            font-weight: 600;
            font-size: 10pt;
            min-height: 40px;
        }
        
        QPushButton[class="primary"] {
            background-color: #3498db;
            color: #ffffff;
        }
        
        QPushButton[class="primary"]:hover {
            background-color: #2980b9;
        }
        
        QPushButton[class="primary"]:pressed {
            background-color: #21618c;
        }
        
        QPushButton[class="primary"]:disabled {
            background-color: #bdc3c7;
            color: #7f8c8d;
        }
        
        /* PushButton moderno - Success (Avvia) */
        QPushButton[class="success"] {
            background-color: #27ae60;
            color: #ffffff;
        }
        
        QPushButton[class="success"]:hover {
            background-color: #229954;
        }
        
        QPushButton[class="success"]:pressed {
            background-color: #1e8449;
        }
        
        QPushButton[class="success"]:disabled {
            background-color: #bdc3c7;
            color: #7f8c8d;
        }
        
        /* PushButton moderno - Danger (Annulla) */
        QPushButton[class="danger"] {
            background-color: #e74c3c;
            color: #ffffff;
        }
        
        QPushButton[class="danger"]:hover {
            background-color: #c0392b;
        }
        
        QPushButton[class="danger"]:pressed {
            background-color: #a93226;
        }
        
        QPushButton[class="danger"]:disabled {
            background-color: #bdc3c7;
            color: #7f8c8d;
        }
        
        /* PushButton moderno - Secondary */
        QPushButton[class="secondary"] {
            background-color: #95a5a6;
            color: #ffffff;
        }
        
        QPushButton[class="secondary"]:hover {
            background-color: #7f8c8d;
        }
        
        /* ProgressBar moderno */
        QProgressBar {
            border: 2px solid #e1e8ed;
            border-radius: 8px;
            text-align: center;
            font-weight: 600;
            color: #2c3e50;
            background-color: #ecf0f1;
            height: 30px;
        }
        
        QProgressBar::chunk {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #3498db, stop:1 #2980b9);
            border-radius: 6px;
        }
        
        /* ScrollArea moderno */
        QScrollArea {
            border: none;
            background-color: #f5f7fa;
        }
        
        QScrollBar:vertical {
            border: none;
            background-color: #ecf0f1;
            width: 12px;
            margin: 0;
        }
        
        QScrollBar::handle:vertical {
            background-color: #bdc3c7;
            border-radius: 6px;
            min-height: 30px;
            margin: 2px;
        }
        
        QScrollBar::handle:vertical:hover {
            background-color: #95a5a6;
        }
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
        }
        
        QScrollBar:horizontal {
            border: none;
            background-color: #ecf0f1;
            height: 12px;
            margin: 0;
        }
        
        QScrollBar::handle:horizontal {
            background-color: #bdc3c7;
            border-radius: 6px;
            min-width: 30px;
            margin: 2px;
        }
        
        QScrollBar::handle:horizontal:hover {
            background-color: #95a5a6;
        }
        
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0;
        }
        """
        self.setStyleSheet(modern_stylesheet)
    
    def init_ui(self):
        """Inizializza interfaccia"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout()
        central_widget.setLayout(layout)
        
        # Scroll area per contenuto
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout()
        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)
        
        # === SEZIONE API KEY ===
        api_group = QGroupBox("🔑 Configurazione Provider API")
        api_layout = QVBoxLayout()
        api_layout.setSpacing(12)
        
        # Selettore provider
        provider_layout = QHBoxLayout()
        provider_layout.setSpacing(10)
        provider_label = QLabel("Provider:")
        provider_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        provider_layout.addWidget(provider_label)
        
        self.provider_combo = NoWheelComboBox()
        self.provider_combo.addItem("ChatGPT (OpenAI)", "openai")
        self.provider_combo.addItem("DeepSeek", "deepseek")
        self.provider_combo.addItem("Google Gemini", "gemini")
        self.provider_combo.setStyleSheet("min-width: 200px;")
        self.provider_combo.setToolTip("Seleziona il provider AI da utilizzare per la traduzione")
        provider_layout.addWidget(self.provider_combo)
        provider_layout.addStretch()
        api_layout.addLayout(provider_layout)
        
        # Info provider
        self.provider_info = QLabel("ChatGPT supporta traduzione immagini, miglioramento immagini e generazione immagini. DeepSeek supporta solo traduzione testi. Gemini supporta traduzione e miglioramento immagini.")
        self.provider_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; font-style: italic;")
        self.provider_info.setWordWrap(True)
        api_layout.addWidget(self.provider_info)
        
        # Campo chiave API OpenAI
        openai_key_layout = QVBoxLayout()
        openai_key_layout.setSpacing(5)
        openai_key_label = QLabel("Chiave API OpenAI:")
        openai_key_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        openai_key_layout.addWidget(openai_key_label)
        
        openai_key_input_layout = QHBoxLayout()
        openai_key_input_layout.setSpacing(10)
        self.openai_key_edit = QLineEdit()
        self.openai_key_edit.setPlaceholderText("sk-... (lascia vuoto se già impostata come variabile d'ambiente)")
        self.openai_key_edit.setEchoMode(QLineEdit.Password)
        openai_key_input_layout.addWidget(self.openai_key_edit)
        
        show_openai_btn = QPushButton("👁")
        show_openai_btn.setProperty("class", "secondary")
        show_openai_btn.setMaximumWidth(50)
        show_openai_btn.setToolTip("Mostra/Nascondi chiave API OpenAI")
        show_openai_btn.clicked.connect(lambda: self.openai_key_edit.setEchoMode(
            QLineEdit.Normal if self.openai_key_edit.echoMode() == QLineEdit.Password else QLineEdit.Password
        ))
        openai_key_input_layout.addWidget(show_openai_btn)
        openai_key_layout.addLayout(openai_key_input_layout)
        
        # Campo chiave API DeepSeek
        deepseek_key_layout = QVBoxLayout()
        deepseek_key_layout.setSpacing(5)
        deepseek_key_label = QLabel("Chiave API DeepSeek:")
        deepseek_key_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        deepseek_key_layout.addWidget(deepseek_key_label)
        
        deepseek_key_input_layout = QHBoxLayout()
        deepseek_key_input_layout.setSpacing(10)
        self.deepseek_key_edit = QLineEdit()
        self.deepseek_key_edit.setPlaceholderText("sk-... (lascia vuoto se già impostata come variabile d'ambiente)")
        self.deepseek_key_edit.setEchoMode(QLineEdit.Password)
        deepseek_key_input_layout.addWidget(self.deepseek_key_edit)
        
        show_deepseek_btn = QPushButton("👁")
        show_deepseek_btn.setProperty("class", "secondary")
        show_deepseek_btn.setMaximumWidth(50)
        show_deepseek_btn.setToolTip("Mostra/Nascondi chiave API DeepSeek")
        show_deepseek_btn.clicked.connect(lambda: self.deepseek_key_edit.setEchoMode(
            QLineEdit.Normal if self.deepseek_key_edit.echoMode() == QLineEdit.Password else QLineEdit.Password
        ))
        deepseek_key_input_layout.addWidget(show_deepseek_btn)
        deepseek_key_layout.addLayout(deepseek_key_input_layout)
        
        # Campo chiave API Gemini
        gemini_key_layout = QVBoxLayout()
        gemini_key_layout.setSpacing(5)
        gemini_key_label = QLabel("Chiave API Google Gemini:")
        gemini_key_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        gemini_key_layout.addWidget(gemini_key_label)
        
        gemini_key_input_layout = QHBoxLayout()
        gemini_key_input_layout.setSpacing(10)
        self.gemini_key_edit = QLineEdit()
        self.gemini_key_edit.setPlaceholderText("AIzaSy... (lascia vuoto se già impostata come variabile d'ambiente)")
        self.gemini_key_edit.setEchoMode(QLineEdit.Password)
        gemini_key_input_layout.addWidget(self.gemini_key_edit)
        
        show_gemini_btn = QPushButton("👁")
        show_gemini_btn.setProperty("class", "secondary")
        show_gemini_btn.setMaximumWidth(50)
        show_gemini_btn.setToolTip("Mostra/Nascondi chiave API Google Gemini")
        show_gemini_btn.clicked.connect(lambda: self.gemini_key_edit.setEchoMode(
            QLineEdit.Normal if self.gemini_key_edit.echoMode() == QLineEdit.Password else QLineEdit.Password
        ))
        gemini_key_input_layout.addWidget(show_gemini_btn)
        gemini_key_layout.addLayout(gemini_key_input_layout)
        
        # Container per chiavi API (mostra/nascondi in base al provider)
        self.openai_key_widget = QWidget()
        self.openai_key_widget.setLayout(openai_key_layout)
        self.deepseek_key_widget = QWidget()
        self.deepseek_key_widget.setLayout(deepseek_key_layout)
        self.gemini_key_widget = QWidget()
        self.gemini_key_widget.setLayout(gemini_key_layout)
        
        api_layout.addWidget(self.openai_key_widget)
        api_layout.addWidget(self.deepseek_key_widget)
        
        # Connetti cambio provider per mostrare/nascondere campi e opzioni
        def on_provider_changed():
            provider = self.provider_combo.currentData()
            if provider == "openai":
                self.openai_key_widget.setVisible(True)
                self.deepseek_key_widget.setVisible(False)
                self.gemini_key_widget.setVisible(False)
                self.provider_info.setText("ChatGPT supporta traduzione immagini, miglioramento immagini e generazione immagini.")
            elif provider == "deepseek":
                self.openai_key_widget.setVisible(False)
                self.deepseek_key_widget.setVisible(True)
                self.gemini_key_widget.setVisible(False)
                self.provider_info.setText("DeepSeek supporta solo traduzione testi. Le funzionalità di immagini non sono disponibili.")
            else:  # gemini
                self.openai_key_widget.setVisible(False)
                self.deepseek_key_widget.setVisible(False)
                self.gemini_key_widget.setVisible(True)
                self.provider_info.setText("Gemini supporta traduzione immagini e miglioramento immagini. Non supporta generazione immagini.")
            
            # Aggiorna stato opzioni immagini in base al provider
            self._update_image_options_availability()
        
        self.provider_combo.currentIndexChanged.connect(on_provider_changed)
        
        # Verifica se le chiavi sono già nelle variabili d'ambiente o salvate
        import os
        saved_openai_key = self.config.get_api_key("openai")
        saved_deepseek_key = self.config.get_api_key("deepseek")
        saved_gemini_key = self.config.get_api_key("gemini")
        env_openai_key = os.getenv('OPENAI_API_KEY')
        env_deepseek_key = os.getenv('DEEPSEEK_API_KEY')
        env_gemini_key = os.getenv('GEMINI_API_KEY')
        
        # Status label per chiavi API
        self.api_status_label = QLabel("")
        self.api_status_label.setWordWrap(True)
        api_layout.addWidget(self.api_status_label)
        
        # Funzione per aggiornare status
        def update_api_status():
            provider = self.provider_combo.currentData()
            if provider == "openai":
                saved_key = self.config.get_api_key("openai")
                env_key = os.getenv('OPENAI_API_KEY')
                key_text = self.openai_key_edit.text().strip()
                
                if env_key or saved_key or key_text:
                    self.api_status_label.setText("✓ Chiave API OpenAI trovata")
                    self.api_status_label.setStyleSheet("color: #27ae60; font-weight: 600; padding: 8px; background-color: #d5f4e6; border-radius: 6px;")
                else:
                    self.api_status_label.setText("⚠ Chiave API OpenAI non trovata - inseriscila manualmente")
                    self.api_status_label.setStyleSheet("color: #e67e22; font-weight: 600; padding: 8px; background-color: #fdebd0; border-radius: 6px;")
            elif provider == "deepseek":
                saved_key = self.config.get_api_key("deepseek")
                env_key = os.getenv('DEEPSEEK_API_KEY')
                key_text = self.deepseek_key_edit.text().strip()
                
                if env_key or saved_key or key_text:
                    self.api_status_label.setText("✓ Chiave API DeepSeek trovata")
                    self.api_status_label.setStyleSheet("color: #27ae60; font-weight: 600; padding: 8px; background-color: #d5f4e6; border-radius: 6px;")
                else:
                    self.api_status_label.setText("⚠ Chiave API DeepSeek non trovata - inseriscila manualmente")
                    self.api_status_label.setStyleSheet("color: #e67e22; font-weight: 600; padding: 8px; background-color: #fdebd0; border-radius: 6px;")
            else:  # gemini
                saved_key = self.config.get_api_key("gemini")
                env_key = os.getenv('GEMINI_API_KEY')
                key_text = self.gemini_key_edit.text().strip()
                
                if env_key or saved_key or key_text:
                    self.api_status_label.setText("✓ Chiave API Gemini trovata")
                    self.api_status_label.setStyleSheet("color: #27ae60; font-weight: 600; padding: 8px; background-color: #d5f4e6; border-radius: 6px;")
                else:
                    self.api_status_label.setText("⚠ Chiave API Gemini non trovata - inseriscila manualmente")
                    self.api_status_label.setStyleSheet("color: #e67e22; font-weight: 600; padding: 8px; background-color: #fdebd0; border-radius: 6px;")
        
        # Connetti aggiornamenti
        self.provider_combo.currentIndexChanged.connect(update_api_status)
        self.openai_key_edit.textChanged.connect(update_api_status)
        self.deepseek_key_edit.textChanged.connect(update_api_status)
        self.gemini_key_edit.textChanged.connect(update_api_status)
        
        # Carica chiavi salvate e imposta provider (posticipato per evitare repaint ricorsivi)
        def initialize_provider_and_keys():
            # Carica chiavi salvate
            if saved_openai_key:
                self.openai_key_edit.setText(saved_openai_key)
            if saved_deepseek_key:
                self.deepseek_key_edit.setText(saved_deepseek_key)
            if saved_gemini_key:
                self.gemini_key_edit.setText(saved_gemini_key)
            elif env_gemini_key:
                # Se c'è una chiave nell'ambiente ma non salvata, usa quella
                self.gemini_key_edit.setText(env_gemini_key)
            
            # Imposta provider salvato o default
            saved_provider = self.config.get_provider()
            if saved_provider == "deepseek":
                self.provider_combo.setCurrentIndex(1)
            elif saved_provider == "gemini":
                self.provider_combo.setCurrentIndex(2)
            else:
                self.provider_combo.setCurrentIndex(0)
            
            # Aggiorna status iniziale
            on_provider_changed()
            update_api_status()
        
        # Esegui dopo che il layout è completato
        QTimer.singleShot(50, initialize_provider_and_keys)
        
        api_group.setLayout(api_layout)
        scroll_layout.addWidget(api_group)
        
        # === SEZIONE FILE ===
        file_group = QGroupBox("📄 File Input")
        file_layout = QVBoxLayout()
        file_layout.setSpacing(12)
        
        # Drag & drop area
        self.file_label = FileDropLabel("📎 Trascina qui un file o clicca per selezionare\n\nFormati supportati: PDF, DOCX, PPTX")
        self.file_label.setAlignment(Qt.AlignCenter)
        self.file_label.setMinimumHeight(90)
        self.file_label.setStyleSheet("""
            QLabel {
                border: 3px dashed #bdc3c7;
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f8f9fa, stop:1 #ecf0f1);
                padding: 30px;
                color: #7f8c8d;
                font-size: 11pt;
            }
            QLabel:hover {
                border: 3px dashed #3498db;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ebf5fb, stop:1 #d6eaf8);
                color: #3498db;
            }
        """)
        self.file_label.file_dropped.connect(self.set_input_file)
        self.file_label.clicked.connect(self.select_file)
        
        file_info_layout = QVBoxLayout()
        file_info_layout.setSpacing(6)
        self.file_path_label = QLabel("Nessun file selezionato")
        self.file_path_label.setStyleSheet("color: #7f8c8d; font-style: italic;")
        self.file_size_label = QLabel("")
        self.file_type_label = QLabel("")
        
        file_info_layout.addWidget(self.file_path_label)
        file_info_layout.addWidget(self.file_size_label)
        file_info_layout.addWidget(self.file_type_label)
        
        file_layout.addWidget(self.file_label)
        file_layout.addLayout(file_info_layout)
        
        file_buttons_layout = QHBoxLayout()
        file_buttons_layout.setSpacing(10)
        
        select_btn = QPushButton("📂 Seleziona file")
        select_btn.setProperty("class", "secondary")
        select_btn.setToolTip("Seleziona un file PDF, DOCX o PPTX da tradurre")
        select_btn.clicked.connect(self.select_file)
        file_buttons_layout.addWidget(select_btn)
        
        clear_file_btn = QPushButton("✕ Rimuovi")
        clear_file_btn.setProperty("class", "secondary")
        clear_file_btn.setToolTip("Rimuovi il file selezionato")
        clear_file_btn.setMaximumWidth(100)
        clear_file_btn.clicked.connect(self.clear_input_file)
        clear_file_btn.setVisible(False)  # Nascosto finché non c'è un file
        self.clear_file_btn = clear_file_btn
        file_buttons_layout.addWidget(clear_file_btn)
        
        file_buttons_layout.addStretch()
        file_layout.addLayout(file_buttons_layout)
        
        file_group.setLayout(file_layout)
        scroll_layout.addWidget(file_group)
        
        # === SEZIONE LINGUE ===
        lang_group = QGroupBox("🌐 Lingue")
        lang_layout = QHBoxLayout()
        lang_layout.setSpacing(20)
        
        source_layout = QVBoxLayout()
        source_layout.setSpacing(8)
        source_label = QLabel("Lingua sorgente:")
        source_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        source_layout.addWidget(source_label)
        self.source_lang_combo = NoWheelComboBox()
        self.source_lang_combo.addItems([
            "Auto", "IT", "EN", "FR", "ES", "DE", "PT", "NL", "PL", "RO", "TR", "AR"
        ])
        self.source_lang_combo.setToolTip("Auto: rileva automaticamente la lingua del documento originale")
        source_layout.addWidget(self.source_lang_combo)
        
        target_layout = QVBoxLayout()
        target_layout.setSpacing(8)
        target_label = QLabel("Lingua destinazione:")
        target_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        target_layout.addWidget(target_label)
        self.target_lang_combo = NoWheelComboBox()
        self.target_lang_combo.addItems([
            "IT", "EN", "FR", "ES", "DE", "PT", "NL", "PL", "RO", "TR", "AR"
        ])
        self.target_lang_combo.setToolTip("Seleziona la lingua in cui tradurre il documento")
        target_layout.addWidget(self.target_lang_combo)
        
        lang_layout.addLayout(source_layout)
        lang_layout.addLayout(target_layout)
        lang_group.setLayout(lang_layout)
        scroll_layout.addWidget(lang_group)
        
        # === SEZIONE OUTPUT ===
        output_group = QGroupBox("💾 Output")
        output_layout = QVBoxLayout()
        output_layout.setSpacing(12)
        
        format_layout = QHBoxLayout()
        format_layout.setSpacing(10)
        format_label = QLabel("Formato output:")
        format_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        format_layout.addWidget(format_label)
        self.output_format_combo = NoWheelComboBox()
        self.output_format_combo.addItems(["DOCX", "PDF", "PPTX"])
        self.output_format_combo.currentTextChanged.connect(self.on_output_format_changed)
        format_layout.addWidget(self.output_format_combo)
        format_layout.addStretch()
        output_layout.addLayout(format_layout)
        
        # Template selection (solo per DOCX)
        self.template_widget = QWidget()
        template_layout = QVBoxLayout()
        template_layout.setSpacing(8)
        self.template_widget.setLayout(template_layout)
        
        template_label = QLabel("📋 Template di formattazione:")
        template_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 11pt;")
        template_layout.addWidget(template_label)
        
        self.template_combo = NoWheelComboBox()
        self.template_combo.addItem("Nessuno (mantieni formattazione originale)", None)
        self.template_combo.addItem("📚 Dispensa Formativa", "dispensa_formativa")
        self.template_combo.addItem("📖 Libro Semplificato", "libro_semplificato")
        self.template_combo.addItem("🔧 Manuale Tecnico", "manuale_tecnico")
        self.template_combo.setCurrentIndex(0)  # Default: nessun template
        self.template_combo.currentIndexChanged.connect(self.on_template_changed)
        template_layout.addWidget(self.template_combo)
        
        # Info box con dettagli template
        self.template_info_box = QLabel("💡 Seleziona un template per riformattare il documento secondo uno stile predefinito")
        self.template_info_box.setStyleSheet("""
            color: #7f8c8d; 
            font-size: 9pt; 
            padding: 10px; 
            background-color: #f8f9fa; 
            border-radius: 6px;
            border-left: 3px solid #3498db;
        """)
        self.template_info_box.setWordWrap(True)
        template_layout.addWidget(self.template_info_box)
        
        # Dettagli template (mostrati quando selezionato)
        self.template_details = QLabel("")
        self.template_details.setStyleSheet("""
            color: #2c3e50; 
            font-size: 9pt; 
            padding: 12px; 
            background-color: #e8f4f8; 
            border-radius: 6px;
            border: 1px solid #bdc3c7;
        """)
        self.template_details.setWordWrap(True)
        self.template_details.hide()
        template_layout.addWidget(self.template_details)
        
        output_layout.addWidget(self.template_widget)
        
        # Book Mode widget
        self.book_mode_widget = QWidget()
        book_mode_layout = QVBoxLayout()
        book_mode_layout.setSpacing(8)
        self.book_mode_widget.setLayout(book_mode_layout)
        
        book_mode_check = QCheckBox("📖 Book Mode (genera documento in formato libro)")
        book_mode_check.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 11pt;")
        book_mode_check.setToolTip("Genera un documento completo in formato libro con Markdown, HTML e PDF professionale")
        self.book_mode_check = book_mode_check
        book_mode_layout.addWidget(book_mode_check)
        
        book_mode_info = QLabel("💡 Book Mode genera un documento completo in formato libro con Markdown, HTML e PDF. Ideale per dispense, manuali e libri.")
        book_mode_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding: 10px; background-color: #f8f9fa; border-radius: 6px;")
        book_mode_info.setWordWrap(True)
        book_mode_layout.addWidget(book_mode_info)
        
        # PDF Renderer selection (visibile solo in Book Mode)
        pdf_renderer_widget = QWidget()
        pdf_renderer_layout = QVBoxLayout()
        pdf_renderer_layout.setSpacing(8)
        pdf_renderer_layout.setContentsMargins(25, 0, 0, 0)
        
        pdf_renderer_label = QLabel("PDF Renderer:")
        pdf_renderer_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        pdf_renderer_layout.addWidget(pdf_renderer_label)
        
        self.pdf_renderer_combo = NoWheelComboBox()
        self.pdf_renderer_combo.addItem("Playwright (HTML/CSS) – Moderno", "playwright")
        self.pdf_renderer_combo.addItem("LaTeX (Pandoc) – Editoriale", "latex")
        self.pdf_renderer_combo.addItem("ReportLab – Base", "reportlab")
        self.pdf_renderer_combo.setToolTip("Playwright: moderno con CSS. LaTeX: qualità editoriale. ReportLab: base senza dipendenze")
        
        # Carica renderer salvato o usa default
        saved_renderer = self.config.get_pdf_renderer()
        for i in range(self.pdf_renderer_combo.count()):
            if self.pdf_renderer_combo.itemData(i) == saved_renderer:
                self.pdf_renderer_combo.setCurrentIndex(i)
                break
        
        pdf_renderer_layout.addWidget(self.pdf_renderer_combo)
        
        # Hint per Playwright
        self.playwright_hint = QLabel("⚠️ Richiede Chromium Playwright installato (pip install playwright && python -m playwright install chromium)")
        self.playwright_hint.setStyleSheet("color: #e67e22; font-size: 9pt; padding: 8px; background-color: #fff3cd; border-radius: 4px; border-left: 3px solid #f39c12;")
        self.playwright_hint.setWordWrap(True)
        self.playwright_hint.hide()
        pdf_renderer_layout.addWidget(self.playwright_hint)
        
        pdf_renderer_widget.setLayout(pdf_renderer_layout)
        pdf_renderer_widget.setVisible(False)
        self.pdf_renderer_widget = pdf_renderer_widget
        book_mode_layout.addWidget(pdf_renderer_widget)
        
        # Connetti checkbox Book Mode
        def on_book_mode_toggled(checked):
            pdf_renderer_widget.setVisible(checked)
            
            # Mostra/nascondi nota Book Mode nella sezione Contenuti Aggiuntivi
            if hasattr(self, 'additional_content_book_note'):
                self.additional_content_book_note.setVisible(checked)
            
            # In Book Mode, rendi template sempre visibile e obbligatorio
            if checked:
                # Mostra template widget se nascosto
                if hasattr(self, 'template_widget'):
                    self.template_widget.setVisible(True)
                    # Aggiorna label per indicare che è obbligatorio
                    if hasattr(self, 'template_info_box'):
                        self.template_info_box.setText("💡 Seleziona un template per Book Mode (obbligatorio)")
                
                # Se nessun template selezionato, imposta default
                if hasattr(self, 'template_combo'):
                    if self.template_combo.currentIndex() == 0:  # "Nessuno"
                        # Imposta "Libro Semplificato" come default
                        for i in range(self.template_combo.count()):
                            if self.template_combo.itemData(i) == "libro_semplificato":
                                self.template_combo.setCurrentIndex(i)
                                break
            else:
                # Quando Book Mode è disattivato, ripristina visibilità normale template
                if hasattr(self, 'template_widget') and hasattr(self, 'output_format_combo'):
                    format_text = self.output_format_combo.currentText()
                    is_docx = format_text.upper() == "DOCX"
                    self.template_widget.setVisible(is_docx)
                    if hasattr(self, 'template_info_box'):
                        self.template_info_box.setText("💡 Seleziona un template per riformattare il documento secondo uno stile predefinito")
        
        def on_pdf_renderer_changed():
            renderer = self.pdf_renderer_combo.currentData()
            # Salva scelta
            self.config.set_pdf_renderer(renderer)
            # Mostra/nascondi hint Playwright solo se Chromium non è installato
            if renderer == "playwright":
                from .renderers import PlaywrightPDFRenderer
                if not PlaywrightPDFRenderer.check_playwright_available() or not PlaywrightPDFRenderer.check_chromium_installed():
                    self.playwright_hint.show()
                else:
                    self.playwright_hint.hide()
            else:
                self.playwright_hint.hide()
        
        book_mode_check.toggled.connect(on_book_mode_toggled)
        self.pdf_renderer_combo.currentIndexChanged.connect(on_pdf_renderer_changed)
        # Inizializza hint dopo che il layout è completato
        QTimer.singleShot(50, on_pdf_renderer_changed)
        
        output_layout.addWidget(self.book_mode_widget)
        
        # Inizialmente mostra/nascondi in base al formato selezionato
        # Verifica formato iniziale (DOCX è il primo, quindi default)
        initial_format = self.output_format_combo.currentText()
        is_docx = initial_format.upper() == "DOCX"
        # Imposta visibilità immediatamente
        self.template_widget.setVisible(is_docx)
        
        # Forza aggiornamento layout per assicurarsi che sia visibile
        if is_docx:
            self.template_widget.setVisible(True)
            # Verifica visibilità dopo che il layout è stato completato
            QTimer.singleShot(150, self._check_template_visibility)
        
        folder_layout = QHBoxLayout()
        folder_layout.setSpacing(10)
        folder_label = QLabel("Cartella output:")
        folder_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        folder_layout.addWidget(folder_label)
        self.output_folder_edit = QLineEdit()
        self.output_folder_edit.setPlaceholderText("Seleziona cartella...")
        folder_layout.addWidget(self.output_folder_edit)
        folder_btn = QPushButton("📁 Sfoglia")
        folder_btn.setProperty("class", "secondary")
        folder_btn.setToolTip("Seleziona la cartella dove salvare i file tradotti")
        folder_btn.clicked.connect(self.select_output_folder)
        folder_layout.addWidget(folder_btn)
        output_layout.addLayout(folder_layout)
        
        # Salva cartella quando cambia
        self.output_folder_edit.textChanged.connect(self.on_output_folder_changed)
        
        # Nome file personalizzato
        filename_layout = QVBoxLayout()
        filename_layout.setSpacing(8)
        
        filename_header_layout = QHBoxLayout()
        filename_checkbox = QCheckBox("Usa nome file personalizzato")
        filename_checkbox.setStyleSheet("font-weight: 600; color: #2c3e50;")
        self.use_custom_filename = filename_checkbox
        filename_header_layout.addWidget(filename_checkbox)
        filename_header_layout.addStretch()
        filename_layout.addLayout(filename_header_layout)
        
        filename_input_layout = QHBoxLayout()
        filename_input_layout.setSpacing(10)
        filename_label = QLabel("Nome file (senza estensione):")
        filename_label.setStyleSheet("color: #7f8c8d; font-size: 9.5pt;")
        filename_input_layout.addWidget(filename_label)
        self.output_filename_edit = QLineEdit()
        self.output_filename_edit.setPlaceholderText("Lascia vuoto per nome automatico")
        self.output_filename_edit.setEnabled(False)
        filename_input_layout.addWidget(self.output_filename_edit)
        
        # Connetti checkbox per abilitare/disabilitare campo
        filename_checkbox.toggled.connect(self.output_filename_edit.setEnabled)
        
        filename_layout.addLayout(filename_input_layout)
        
        filename_info = QLabel("💡 Se lasciato vuoto, verrà usato il nome automatico: NOMEFILE__SRC-DST__YYYYMMDD_HHMM")
        filename_info.setStyleSheet("color: #7f8c8d; font-size: 8.5pt; font-style: italic;")
        filename_layout.addWidget(filename_info)
        
        output_layout.addLayout(filename_layout)
        
        output_group.setLayout(output_layout)
        scroll_layout.addWidget(output_group)
        
        # === SEZIONE OPZIONI ===
        options_group = QGroupBox("⚙️ Opzioni")
        options_layout = QVBoxLayout()
        options_layout.setSpacing(10)
        
        # Gestione immagini - Sezione migliorata
        images_group = QGroupBox("🖼️ Gestione Immagini")
        images_group_layout = QVBoxLayout()
        images_group_layout.setSpacing(12)
        
        # Opzione 1: Mantieni immagini originali
        keep_images_check = QCheckBox("✅ Mantieni immagini originali (non modificare)")
        keep_images_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        keep_images_check.setToolTip("Le immagini originali verranno preservate senza modifiche")
        keep_images_check.setChecked(True)  # Default
        self.keep_images_check = keep_images_check
        images_group_layout.addWidget(keep_images_check)
        
        keep_images_info = QLabel("💡 Le immagini del documento originale verranno mantenute così come sono, senza modifiche.")
        keep_images_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        images_group_layout.addWidget(keep_images_info)
        
        # Opzione 2: Traduci testi nelle immagini
        translate_images_check = QCheckBox("🔤 Traduci testi nelle immagini (GPT-4 Vision)")
        translate_images_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        translate_images_check.setToolTip("Usa AI per rilevare e tradurre testo presente nelle immagini (richiede OpenAI)")
        self.translate_images_check = translate_images_check
        images_group_layout.addWidget(translate_images_check)
        
        translate_images_info = QLabel("💡 Usa GPT-4 Vision per rilevare e tradurre automaticamente il testo presente nelle immagini.\n"
                                      "   Utile per grafici, diagrammi, screenshot con testo, ecc.")
        translate_images_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        images_group_layout.addWidget(translate_images_info)
        
        # Opzione 3: Migliora/Trasforma immagini
        improve_images_check = QCheckBox("✨ Migliora/Trasforma immagini con AI")
        improve_images_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        improve_images_check.setToolTip("Usa DALL-E per migliorare o trasformare le immagini (richiede OpenAI)")
        self.improve_images_check = improve_images_check
        images_group_layout.addWidget(improve_images_check)
        
        improve_images_info = QLabel("💡 Usa DALL-E per migliorare o trasformare le immagini esistenti.")
        improve_images_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        images_group_layout.addWidget(improve_images_info)
        
        # Widget per opzioni miglioramento (nascosto di default)
        improve_images_widget = QWidget()
        improve_images_widget_layout = QVBoxLayout()
        improve_images_widget_layout.setSpacing(8)
        improve_images_widget_layout.setContentsMargins(25, 0, 0, 0)
        
        improve_level_label = QLabel("Livello di miglioramento:")
        improve_level_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        improve_images_widget_layout.addWidget(improve_level_label)
        
        self.improve_level_combo = NoWheelComboBox()
        self.improve_level_combo.addItem("🎨 Leggero - Rendi più moderna (stile, colori, qualità)", "light")
        self.improve_level_combo.addItem("🔄 Medio - Rielabora mantenendo contenuto", "medium")
        self.improve_level_combo.addItem("✨ Completo - Trasforma completamente", "full")
        self.improve_level_combo.setCurrentIndex(0)
        improve_images_widget_layout.addWidget(self.improve_level_combo)
        
        improve_level_info = QLabel("💡 Leggero: migliora qualità e stile. Medio: rielabora mantenendo il contenuto. Completo: trasforma completamente.")
        improve_level_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        improve_images_widget_layout.addWidget(improve_level_info)
        
        improve_images_widget.setLayout(improve_images_widget_layout)
        improve_images_widget.setVisible(False)
        self.improve_images_widget = improve_images_widget
        images_group_layout.addWidget(improve_images_widget)
        
        # Connetti checkbox per mostrare/nascondere widget
        improve_images_check.toggled.connect(improve_images_widget.setVisible)
        
        # Opzione 4: Rimuovi immagini
        remove_images_check = QCheckBox("🗑️ Rimuovi tutte le immagini dal documento")
        remove_images_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        remove_images_check.setToolTip("Elimina tutte le immagini dal documento tradotto")
        self.remove_images_check = remove_images_check
        images_group_layout.addWidget(remove_images_check)
        
        remove_images_info = QLabel("💡 Tutte le immagini verranno eliminate dal documento tradotto.")
        remove_images_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        images_group_layout.addWidget(remove_images_info)
        
        # Separatore
        separator = QLabel("─" * 50)
        separator.setStyleSheet("color: #bdc3c7; padding: 10px 0;")
        images_group_layout.addWidget(separator)
        
        # Opzione 5: Genera immagini AI contestualizzate
        generate_images_check = QCheckBox("🎨 Genera immagini AI contestualizzate")
        generate_images_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        self.generate_images_check = generate_images_check
        images_group_layout.addWidget(generate_images_check)
        
        generate_images_info = QLabel("💡 Genera automaticamente nuove immagini AI basate sul contenuto del documento tradotto.")
        generate_images_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        images_group_layout.addWidget(generate_images_info)
        
        # Widget per opzioni generazione (nascosto di default)
        generate_images_widget = QWidget()
        generate_images_widget_layout = QVBoxLayout()
        generate_images_widget_layout.setSpacing(8)
        generate_images_widget_layout.setContentsMargins(25, 0, 0, 0)
        
        generate_mode_label = QLabel("Modalità generazione:")
        generate_mode_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        generate_images_widget_layout.addWidget(generate_mode_label)
        
        self.generate_mode_combo = NoWheelComboBox()
        self.generate_mode_combo.addItem("📑 Una immagine per ogni capitolo/sezione", "per_chapter")
        self.generate_mode_combo.addItem("🤖 Automatica - quando il sistema prevede necessaria", "auto")
        self.generate_mode_combo.setCurrentIndex(0)
        generate_images_widget_layout.addWidget(self.generate_mode_combo)
        
        generate_mode_info = QLabel("💡 Per capitolo: genera un'immagine contestualizzata per ogni sezione principale.\n"
                                   "   Automatica: il sistema analizza il contenuto e genera immagini quando necessario.")
        generate_mode_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        generate_images_widget_layout.addWidget(generate_mode_info)
        
        generate_images_widget.setLayout(generate_images_widget_layout)
        generate_images_widget.setVisible(False)
        self.generate_images_widget = generate_images_widget
        images_group_layout.addWidget(generate_images_widget)
        
        # Connetti checkbox per mostrare/nascondere widget
        generate_images_check.toggled.connect(generate_images_widget.setVisible)
        
        # Gestione mutua esclusività delle opzioni principali
        # NOTA: "Migliora immagini" e "Genera immagini" possono essere usate insieme
        def on_keep_images_toggled(checked):
            if checked:
                translate_images_check.setChecked(False)
                improve_images_check.setChecked(False)
                remove_images_check.setChecked(False)
                # NON disabilitare generate_images_check - può essere usata con "mantieni"
        
        def on_translate_images_toggled(checked):
            if checked:
                keep_images_check.setChecked(False)
                improve_images_check.setChecked(False)
                remove_images_check.setChecked(False)
                # NON disabilitare generate_images_check - può essere usata con "traduci"
        
        def on_improve_images_toggled(checked):
            if checked:
                keep_images_check.setChecked(False)
                translate_images_check.setChecked(False)
                remove_images_check.setChecked(False)
                # NON disabilitare generate_images_check - possono essere usate insieme
        
        def on_remove_images_toggled(checked):
            if checked:
                keep_images_check.setChecked(False)
                translate_images_check.setChecked(False)
                improve_images_check.setChecked(False)
                generate_images_check.setChecked(False)  # Rimuovi immagini esclude generazione
        
        keep_images_check.toggled.connect(on_keep_images_toggled)
        translate_images_check.toggled.connect(on_translate_images_toggled)
        improve_images_check.toggled.connect(on_improve_images_toggled)
        remove_images_check.toggled.connect(on_remove_images_toggled)
        
        images_group.setLayout(images_group_layout)
        options_layout.addWidget(images_group)
        
        # Sezione OCR
        ocr_widget = QWidget()
        ocr_layout = QHBoxLayout()
        ocr_layout.setContentsMargins(0, 0, 0, 0)
        ocr_layout.setSpacing(8)
        
        self.auto_ocr_check = QCheckBox("🔍 Se PDF è scansionato, esegui OCR automatico")
        self.auto_ocr_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        self.auto_ocr_check.setToolTip("Usa Tesseract OCR per estrarre testo da PDF scansionati o immagini")
        self.auto_ocr_check.setChecked(True)
        ocr_layout.addWidget(self.auto_ocr_check)
        
        ocr_status = QLabel("")
        ocr_status.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        self.ocr_status_label = ocr_status
        ocr_layout.addWidget(ocr_status)
        ocr_layout.addStretch()
        
        ocr_widget.setLayout(ocr_layout)
        options_layout.addWidget(ocr_widget)
        
        # Verifica disponibilità Tesseract
        from .utils import check_dependencies
        ok, missing = check_dependencies()
        if "Tesseract" in str(missing):
            self.ocr_status_label.setText("⚠️ Tesseract non trovato")
            self.ocr_status_label.setStyleSheet("color: #e67e22; font-size: 9pt;")
            self.auto_ocr_check.setToolTip("Tesseract OCR non è installato. Installa le dipendenze per abilitare OCR.")
        
        # Sezione Modalità Traduzione
        translation_mode_group = QGroupBox("📝 Modalità Traduzione")
        translation_mode_layout = QVBoxLayout()
        translation_mode_layout.setSpacing(12)
        
        # Opzione 1: Traduzione letterale (default)
        literal_translation_check = QCheckBox("✅ Traduzione letterale (solo testo, fedele all'originale)")
        literal_translation_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        literal_translation_check.setChecked(True)  # Default
        self.literal_translation_check = literal_translation_check
        translation_mode_layout.addWidget(literal_translation_check)
        
        literal_info = QLabel("💡 Traduce il testo mantenendo fedeltà assoluta all'originale, senza rielaborazioni o adattamenti.")
        literal_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        translation_mode_layout.addWidget(literal_info)
        
        # Opzione 2: Rielaborazione con script
        script_translation_check = QCheckBox("🔄 Rielaborazione con script (adattamento, localizzazione, stile personalizzato)")
        script_translation_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        self.script_translation_check = script_translation_check
        translation_mode_layout.addWidget(script_translation_check)
        
        script_info = QLabel("💡 Rielabora il testo tradotto secondo istruzioni personalizzate: adattamento culturale, cambio stile, localizzazione, ecc.")
        script_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        translation_mode_layout.addWidget(script_info)
        
        # Widget per opzioni rielaborazione (nascosto di default)
        script_options_widget = QWidget()
        script_options_layout = QVBoxLayout()
        script_options_layout.setSpacing(10)
        script_options_layout.setContentsMargins(25, 0, 0, 0)
        
        # Preset rapidi per rielaborazione
        preset_label = QLabel("Preset rapidi (clicca per applicare):")
        preset_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        script_options_layout.addWidget(preset_label)
        
        preset_buttons_layout = QVBoxLayout()
        preset_buttons_layout.setSpacing(5)
        
        # Preset come pulsanti più grandi e chiari
        presets = [
            ("📝 Letterale", "Traduzione letterale: mantieni ogni parola fedelmente, senza modifiche"),
            ("🇮🇹 Adattamento Italia", "Adatta espressioni, modi di dire e riferimenti culturali al contesto italiano"),
            ("🇪🇸 Adattamento Spagna", "Adatta espressioni, modi di dire e riferimenti culturali al contesto spagnolo"),
            ("👔 Stile Formale", "Rielabora in stile formale e professionale, usa linguaggio aulico"),
            ("😊 Stile Informale", "Rielabora in stile colloquiale e amichevole, usa linguaggio quotidiano"),
            ("🌍 Localizzazione Completa", "Localizza completamente: unità di misura, date, formati numerici, riferimenti culturali"),
            ("📚 Adattamento Didattico", "Semplifica e adatta per uso didattico, rendi più chiaro e accessibile"),
            ("🔬 Adattamento Tecnico", "Mantieni precisione tecnica ma adatta terminologia e spiegazioni al pubblico target"),
        ]
        
        self.preset_buttons = []
        for preset_name, preset_value in presets:
            preset_btn = QPushButton(preset_name)
            preset_btn.setProperty("class", "secondary")
            preset_btn.setMaximumHeight(35)
            preset_btn.setStyleSheet("font-size: 9.5pt; padding: 6px 12px; text-align: left;")
            preset_btn.setToolTip(f"Clicca per applicare questo preset:\n\n{preset_value}")
            preset_btn.clicked.connect(lambda checked, val=preset_value: self._apply_preset(val))
            preset_buttons_layout.addWidget(preset_btn)
            self.preset_buttons.append(preset_btn)
        
        script_options_layout.addLayout(preset_buttons_layout)
        
        # Campo per script personalizzato
        custom_script_label = QLabel("Script personalizzato (opzionale, sovrascrive preset):")
        custom_script_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt; margin-top: 10px;")
        script_options_layout.addWidget(custom_script_label)
        
        custom_script_info = QLabel("💡 Scrivi istruzioni dettagliate su come rielaborare il testo. Puoi combinare più istruzioni.")
        custom_script_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        script_options_layout.addWidget(custom_script_info)
        
        self.translation_script_edit = QTextEdit()
        self.translation_script_edit.setPlaceholderText(
            "Esempi di istruzioni:\n"
            "- Adatta unità di misura: converte unità imperiali al sistema metrico\n"
            "- Mantieni riferimenti culturali originali ma spiega il contesto\n"
            "- Localizza date: converte al formato locale (GG/MM/AAAA per Italia)\n"
            "- Semplifica terminologia tecnica per pubblico generale\n"
            "- Aggiungi spiegazioni brevi per concetti complessi\n"
            "- Mantieni tono originale ma adatta registro linguistico"
        )
        self.translation_script_edit.setMaximumHeight(100)
        self.translation_script_edit.setEnabled(False)  # Disabilitato di default
        script_options_layout.addWidget(self.translation_script_edit)
        
        script_options_widget.setLayout(script_options_layout)
        script_options_widget.setVisible(False)
        self.script_options_widget = script_options_widget
        translation_mode_layout.addWidget(script_options_widget)
        
        # Connetti checkbox per mostrare/nascondere
        script_translation_check.toggled.connect(script_options_widget.setVisible)
        script_translation_check.toggled.connect(self.translation_script_edit.setEnabled)
        script_translation_check.toggled.connect(lambda checked: [btn.setEnabled(checked) for btn in self.preset_buttons])
        
        # Gestione mutua esclusività
        def on_literal_toggled(checked):
            if checked:
                script_translation_check.setChecked(False)
        
        def on_script_toggled(checked):
            if checked:
                literal_translation_check.setChecked(False)
        
        literal_translation_check.toggled.connect(on_literal_toggled)
        script_translation_check.toggled.connect(on_script_toggled)
        
        translation_mode_group.setLayout(translation_mode_layout)
        options_layout.addWidget(translation_mode_group)
        
        # Sezione Contenuti Aggiuntivi
        additional_content_group = QGroupBox("📚 Contenuti Aggiuntivi")
        additional_content_layout = QVBoxLayout()
        additional_content_layout.setSpacing(12)
        
        # Nota Book Mode
        book_mode_note = QLabel("📖 Queste opzioni funzionano meglio con Book Mode attivato")
        book_mode_note.setStyleSheet("color: #3498db; font-size: 9pt; font-style: italic; padding: 8px; background-color: #ebf5fb; border-radius: 4px; border-left: 3px solid #3498db;")
        book_mode_note.setVisible(False)
        self.additional_content_book_note = book_mode_note
        additional_content_layout.addWidget(book_mode_note)
        
        # Opzione 1: Domande a fine capitolo
        questions_check = QCheckBox("❓ Aggiungi domande di verifica a fine capitolo")
        questions_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        questions_check.setToolTip("Genera domande di verifica per testare la comprensione del contenuto")
        self.add_questions_check = questions_check
        additional_content_layout.addWidget(questions_check)
        
        questions_info = QLabel("💡 Genera automaticamente domande di verifica alla fine di ogni capitolo/sezione principale per testare la comprensione del contenuto.")
        questions_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        additional_content_layout.addWidget(questions_info)
        
        # Widget per opzioni domande (nascosto di default)
        questions_widget = QWidget()
        questions_widget_layout = QVBoxLayout()
        questions_widget_layout.setSpacing(8)
        questions_widget_layout.setContentsMargins(25, 0, 0, 0)
        
        questions_type_label = QLabel("Tipo di domande:")
        questions_type_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        questions_widget_layout.addWidget(questions_type_label)
        
        self.questions_type_combo = NoWheelComboBox()
        self.questions_type_combo.addItem("📝 Verifica comprensione - Domande aperte e a scelta multipla", "comprehensive")
        self.questions_type_combo.addItem("✅ Quiz rapido - Domande a scelta multipla", "quiz")
        self.questions_type_combo.addItem("💭 Riflessione - Domande aperte per approfondimento", "reflection")
        self.questions_type_combo.setCurrentIndex(0)
        questions_widget_layout.addWidget(self.questions_type_combo)
        
        questions_type_info = QLabel("💡 Verifica: mix di domande. Quiz: solo scelta multipla. Riflessione: domande aperte per pensiero critico.")
        questions_type_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        questions_widget_layout.addWidget(questions_type_info)
        
        questions_widget.setLayout(questions_widget_layout)
        questions_widget.setVisible(False)
        self.questions_widget = questions_widget
        additional_content_layout.addWidget(questions_widget)
        
        # Connetti checkbox per mostrare/nascondere widget
        questions_check.toggled.connect(questions_widget.setVisible)
        
        # Opzione 2: Approfondimenti
        insights_check = QCheckBox("🔍 Aggiungi approfondimenti e note esplicative")
        insights_check.setStyleSheet("font-weight: 600; color: #2c3e50;")
        insights_check.setToolTip("Genera approfondimenti, note e collegamenti per arricchire il contenuto")
        self.add_insights_check = insights_check
        additional_content_layout.addWidget(insights_check)
        
        insights_info = QLabel("💡 Genera automaticamente approfondimenti, note esplicative e collegamenti a concetti correlati per arricchire il contenuto.")
        insights_info.setStyleSheet("color: #7f8c8d; font-size: 9pt; padding-left: 25px;")
        additional_content_layout.addWidget(insights_info)
        
        # Widget per opzioni approfondimenti (nascosto di default)
        insights_widget = QWidget()
        insights_widget_layout = QVBoxLayout()
        insights_widget_layout.setSpacing(8)
        insights_widget_layout.setContentsMargins(25, 0, 0, 0)
        
        insights_type_label = QLabel("Tipo di approfondimenti:")
        insights_type_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        insights_widget_layout.addWidget(insights_type_label)
        
        self.insights_type_combo = NoWheelComboBox()
        self.insights_type_combo.addItem("📖 Note esplicative - Spiegazioni aggiuntive di concetti chiave", "explanatory")
        self.insights_type_combo.addItem("🔗 Collegamenti - Riferimenti a concetti correlati e approfondimenti", "connections")
        self.insights_type_combo.addItem("💡 Approfondimenti completi - Note esplicative + collegamenti + esempi", "comprehensive")
        self.insights_type_combo.setCurrentIndex(2)
        insights_widget_layout.addWidget(self.insights_type_combo)
        
        insights_type_info = QLabel("💡 Note: spiegazioni aggiuntive. Collegamenti: riferimenti incrociati. Completi: tutto incluso.")
        insights_type_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        insights_widget_layout.addWidget(insights_type_info)
        
        insights_widget.setLayout(insights_widget_layout)
        insights_widget.setVisible(False)
        self.insights_widget = insights_widget
        additional_content_layout.addWidget(insights_widget)
        
        # Connetti checkbox per mostrare/nascondere widget
        insights_check.toggled.connect(insights_widget.setVisible)
        
        additional_content_group.setLayout(additional_content_layout)
        options_layout.addWidget(additional_content_group)
        
        # Contesto di traduzione con checkbox (separato, può essere usato con entrambe le modalità)
        context_checkbox = QCheckBox("Aggiungi contesto di traduzione (opzionale)")
        context_checkbox.setStyleSheet("font-weight: 600; color: #2c3e50;")
        self.use_context = context_checkbox
        options_layout.addWidget(context_checkbox)
        
        context_layout = QVBoxLayout()
        context_layout.setSpacing(8)
        context_layout.setContentsMargins(20, 0, 0, 0)  # Indentazione
        
        context_label = QLabel("Contesto del documento:")
        context_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 10pt;")
        context_layout.addWidget(context_label)
        
        context_info = QLabel("💡 Specifica il contesto del documento per migliorare la traduzione (es: documento tecnico, stile formale, settore medico, manuale utente...)")
        context_info.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        context_layout.addWidget(context_info)
        
        self.context_edit = QTextEdit()
        self.context_edit.setPlaceholderText("Es: documento tecnico, stile formale, settore medico, manuale utente...")
        self.context_edit.setMaximumHeight(60)
        self.context_edit.setEnabled(False)  # Disabilitato di default
        context_layout.addWidget(self.context_edit)
        
        # Widget contenitore per contesto
        self.context_widget = QWidget()
        self.context_widget.setLayout(context_layout)
        self.context_widget.setVisible(False)  # Nascosto di default
        options_layout.addWidget(self.context_widget)
        
        # Connetti checkbox per mostrare/nascondere
        context_checkbox.toggled.connect(self.context_edit.setEnabled)
        context_checkbox.toggled.connect(self.context_widget.setVisible)
        
        glossary_layout = QVBoxLayout()
        glossary_layout.setSpacing(8)
        glossary_label = QLabel("Glossario terminologico (una regola per riga, formato: X = Y):")
        glossary_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        glossary_layout.addWidget(glossary_label)
        self.glossary_edit = QTextEdit()
        self.glossary_edit.setPlaceholderText("Es:\nCPU = processore\nRAM = memoria")
        self.glossary_edit.setMaximumHeight(70)
        glossary_layout.addWidget(self.glossary_edit)
        options_layout.addLayout(glossary_layout)
        
        options_group.setLayout(options_layout)
        scroll_layout.addWidget(options_group)
        
        # === SEZIONE ESECUZIONE ===
        exec_group = QGroupBox("🚀 Esecuzione")
        exec_layout = QVBoxLayout()
        exec_layout.setSpacing(15)
        
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        self.start_btn = QPushButton("▶ Avvia Traduzione")
        self.start_btn.setProperty("class", "success")
        self.start_btn.setToolTip("Avvia il processo di traduzione con le impostazioni selezionate")
        self.start_btn.clicked.connect(self.start_translation)
        
        self.cancel_btn = QPushButton("⏹ Annulla")
        self.cancel_btn.setProperty("class", "danger")
        self.cancel_btn.setToolTip("Annulla la traduzione in corso")
        self.cancel_btn.clicked.connect(self.cancel_translation)
        self.cancel_btn.setEnabled(False)
        
        button_layout.addWidget(self.start_btn)
        button_layout.addWidget(self.cancel_btn)
        exec_layout.addLayout(button_layout)
        
        # Progress bar con indicatore di attività
        progress_main_container = QVBoxLayout()
        progress_main_container.setSpacing(5)
        
        progress_container = QHBoxLayout()
        progress_container.setSpacing(10)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p% - %v/%m")
        progress_container.addWidget(self.progress_bar)
        
        # Indicatore di attività animato
        self.activity_indicator = QLabel("●")
        self.activity_indicator.setStyleSheet("color: #3498db; font-size: 16pt; font-weight: bold;")
        self.activity_indicator.setAlignment(Qt.AlignCenter)
        self.activity_indicator.setFixedWidth(30)
        self.activity_indicator.hide()  # Nascosto inizialmente
        progress_container.addWidget(self.activity_indicator)
        
        progress_main_container.addLayout(progress_container)
        
        # Etichetta per tempo stimato
        self.estimated_time_label = QLabel("")
        self.estimated_time_label.setStyleSheet("color: #7f8c8d; font-size: 9pt; font-style: italic;")
        self.estimated_time_label.setAlignment(Qt.AlignRight)
        progress_main_container.addWidget(self.estimated_time_label)
        
        exec_layout.addLayout(progress_main_container)
        
        # Label con dettagli progresso
        self.progress_label = QLabel("Pronto")
        self.progress_label.setStyleSheet("font-weight: 600; color: #2c3e50; font-size: 11pt;")
        self.progress_label.setAlignment(Qt.AlignCenter)
        exec_layout.addWidget(self.progress_label)
        
        # Label secondaria con dettagli aggiuntivi
        self.progress_details = QLabel("")
        self.progress_details.setStyleSheet("color: #7f8c8d; font-size: 9pt;")
        self.progress_details.setAlignment(Qt.AlignCenter)
        exec_layout.addWidget(self.progress_details)
        
        log_layout = QVBoxLayout()
        log_layout.setSpacing(8)
        log_label = QLabel("📋 Log:")
        log_label.setStyleSheet("font-weight: 600; color: #2c3e50;")
        log_layout.addWidget(log_label)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        self.log_text.setFont(QFont("Consolas", 9))
        self.log_text.setStyleSheet("background-color: #2c3e50; color: #ecf0f1; border-radius: 8px; padding: 8px;")
        log_layout.addWidget(self.log_text)
        exec_layout.addLayout(log_layout)
        
        exec_group.setLayout(exec_layout)
        scroll_layout.addWidget(exec_group)
        
        # === SEZIONE STRUMENTI ===
        tools_group = QGroupBox("🛠️ Strumenti e Comandi")
        tools_layout = QVBoxLayout()
        tools_layout.setSpacing(12)
        
        # Pulsante principale: Installa e Verifica Tutto (IN CIMA)
        install_all_btn = QPushButton("✨ Installa e Verifica Tutto")
        install_all_btn.setProperty("class", "primary")
        install_all_btn.setStyleSheet("""
            QPushButton[class="primary"] {
                background-color: #3498db;
                color: white;
                font-weight: bold;
                padding: 12px;
                border-radius: 6px;
                font-size: 11pt;
            }
            QPushButton[class="primary"]:hover {
                background-color: #2980b9;
            }
        """)
        install_all_btn.setToolTip("Verifica e installa automaticamente tutte le dipendenze Python, Playwright e Chromium con un solo click")
        install_all_btn.clicked.connect(self.install_and_verify_all)
        tools_layout.addWidget(install_all_btn)
        
        # Riga pulsanti essenziali
        tools_row = QHBoxLayout()
        tools_row.setSpacing(10)
        
        setup_deps_btn = QPushButton("📦 Setup Dipendenze Esterne")
        setup_deps_btn.setProperty("class", "secondary")
        setup_deps_btn.setToolTip("Avvia lo script di installazione automatica per Tesseract OCR e Poppler (richiesto per OCR e PDF)")
        setup_deps_btn.clicked.connect(self.setup_dependencies)
        tools_row.addWidget(setup_deps_btn)
        
        verify_config_btn = QPushButton("⚙️ Verifica Configurazione")
        verify_config_btn.setProperty("class", "secondary")
        verify_config_btn.setToolTip("Verifica la configurazione completa: chiavi API, dipendenze e cartelle")
        verify_config_btn.clicked.connect(self.verify_configuration)
        tools_row.addWidget(verify_config_btn)
        
        clean_temp_btn = QPushButton("🧹 Pulisci Temp")
        clean_temp_btn.setProperty("class", "secondary")
        clean_temp_btn.setToolTip("Elimina tutti i file temporanei dalla cartella temp (utile per liberare spazio)")
        clean_temp_btn.clicked.connect(self.clean_temp_folder)
        tools_row.addWidget(clean_temp_btn)
        
        open_logs_btn = QPushButton("📋 Apri Log")
        open_logs_btn.setProperty("class", "secondary")
        open_logs_btn.setToolTip("Apre la cartella di output dove sono salvati i log JSON delle traduzioni")
        open_logs_btn.clicked.connect(self.open_logs_folder)
        tools_row.addWidget(open_logs_btn)
        
        tools_layout.addLayout(tools_row)
        
        tools_group.setLayout(tools_layout)
        scroll_layout.addWidget(tools_group)
        
        scroll_layout.addStretch()
    
    def check_initial_setup(self):
        """Verifica setup iniziale"""
        # Verifica OpenAI key
        ok, msg = check_openai_key()
        if not ok:
            msg_box = QMessageBox(self)
            msg_box.setIcon(QMessageBox.Warning)
            msg_box.setWindowTitle("Configurazione mancante")
            msg_box.setText(f"{msg}\n\nImposta la variabile d'ambiente OPENAI_API_KEY prima di usare l'app.")
            msg_box.setStandardButtons(QMessageBox.Ok)
            msg_box.exec()
        
        # Verifica dipendenze (solo avviso, non bloccante)
        ok, missing = check_dependencies()
        if not ok:
            from .utils import get_setup_script_path
            setup_script = get_setup_script_path()
            
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle("Dipendenze mancanti")
            msg.setText(f"{missing} non trovato.\n\nAlcune funzionalità potrebbero non funzionare.")
            
            install_btn = msg.addButton("Installa automaticamente", QMessageBox.ActionRole)
            msg.addButton("OK", QMessageBox.AcceptRole)
            
            msg.exec()
            
            if msg.clickedButton() == install_btn:
                # Avvia script di setup
                import subprocess
                import sys
                try:
                    subprocess.Popen([sys.executable, setup_script], 
                                   creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0)
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Information)
                    msg_box.setWindowTitle("Installazione")
                    msg_box.setText("Lo script di installazione è stato avviato in una nuova finestra.\n"
                                   "Segui le istruzioni per completare l'installazione.\n\n"
                                   "Dopo l'installazione, riavvia l'applicazione.")
                    msg_box.setStandardButtons(QMessageBox.Ok)
                    msg_box.exec()
                except Exception as e:
                    msg_box = QMessageBox(self)
                    msg_box.setIcon(QMessageBox.Critical)
                    msg_box.setWindowTitle("Errore")
                    msg_box.setText(f"Impossibile avviare lo script di installazione:\n{e}\n\n"
                                   f"Esegui manualmente: python {setup_script}")
                    msg_box.setStandardButtons(QMessageBox.Ok)
                    msg_box.exec()
    
    def select_file(self):
        """Seleziona file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleziona file",
            "",
            "Documenti (*.pdf *.docx *.pptx);;PDF (*.pdf);;Word (*.docx);;PowerPoint (*.pptx)"
        )
        
        if file_path:
            self.set_input_file(file_path)
    
    def select_images_to_add(self):
        """Seleziona immagini da aggiungere al documento"""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Seleziona immagini da aggiungere",
            "",
            "Immagini (*.png *.jpg *.jpeg *.gif *.bmp *.tiff *.webp);;Tutti i file (*.*)"
        )
        
        if file_paths:
            self.selected_images_files = file_paths
            # Aggiorna label con lista immagini
            if len(file_paths) == 1:
                img_name = Path(file_paths[0]).name
                self.added_images_list.setText(f"📎 {img_name}")
            else:
                self.added_images_list.setText(f"📎 {len(file_paths)} immagini selezionate:\n" + 
                                               "\n".join([f"  • {Path(f).name}" for f in file_paths[:5]]))
                if len(file_paths) > 5:
                    self.added_images_list.setText(self.added_images_list.text() + f"\n  ... e altre {len(file_paths) - 5}")
    
    def set_input_file(self, file_path: str):
        """Imposta file input"""
        if not is_supported_file(file_path):
            QMessageBox.warning(self, "File non supportato", "Formato file non supportato. Usa PDF, DOCX o PPTX.")
            return
        
        self.input_file = file_path
        info = get_file_info(file_path)
        
        self.file_path_label.setText(f"File: {info.get('name', 'N/A')}")
        self.file_size_label.setText(f"Dimensione: {format_size(info.get('size', 0))}")
        self.file_type_label.setText(f"Tipo: {info.get('type', 'N/A')}")
        
        self.file_label.setText(f"✓ {info.get('name', 'File selezionato')}")
        self.file_label.setStyleSheet("""
            QLabel {
                border: 3px solid #27ae60;
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #d5f4e6, stop:1 #a8e6cf);
                padding: 30px;
                color: #1e8449;
                font-weight: 600;
                font-size: 12pt;
            }
        """)
        
        # Mostra pulsante Rimuovi
        if hasattr(self, 'clear_file_btn'):
            self.clear_file_btn.setVisible(True)
        
        # Aggiorna suggerimento nome file se non è già personalizzato
        if not self.use_custom_filename.isChecked():
            self._update_filename_suggestion()
    
    def clear_input_file(self):
        """Rimuove il file selezionato"""
        self.input_file = None
        
        # Reset label
        self.file_path_label.setText("Nessun file selezionato")
        self.file_path_label.setStyleSheet("color: #7f8c8d; font-style: italic;")
        self.file_size_label.setText("")
        self.file_type_label.setText("")
        
        # Reset area drag & drop
        self.file_label.setText("📎 Trascina qui un file o clicca per selezionare\n\nFormati supportati: PDF, DOCX, PPTX")
        self.file_label.setStyleSheet("""
            QLabel {
                border: 3px dashed #bdc3c7;
                border-radius: 12px;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f8f9fa, stop:1 #ecf0f1);
                padding: 30px;
                color: #7f8c8d;
                font-size: 11pt;
            }
            QLabel:hover {
                border: 3px dashed #3498db;
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ebf5fb, stop:1 #d6eaf8);
                color: #3498db;
            }
        """)
        
        # Nascondi pulsante Rimuovi
        if hasattr(self, 'clear_file_btn'):
            self.clear_file_btn.setVisible(False)
        
        # Reset suggerimento nome file
        if hasattr(self, 'output_filename_edit'):
            self.output_filename_edit.setPlaceholderText("Lascia vuoto per nome automatico")
    
    def select_output_folder(self):
        """Seleziona cartella output"""
        # Usa ultima cartella se disponibile
        last_dir = self.config.get_output_dir()
        folder = QFileDialog.getExistingDirectory(self, "Seleziona cartella output", last_dir or "")
        if folder:
            self.output_folder_edit.setText(folder)
            self.config.set_output_dir(folder)
    
    def on_output_folder_changed(self, text: str):
        """Callback quando cambia cartella output"""
        if text:
            self.config.set_output_dir(text)
    
    def _insert_example(self, example_text: str):
        """Inserisce un esempio nello script di traduzione (deprecato, usa _apply_preset)"""
        self._apply_preset(example_text)
    
    def _apply_preset(self, preset_text: str):
        """Applica preset al campo script, sostituendo il contenuto"""
        if hasattr(self, 'translation_script_edit'):
            # Sostituisci completamente il contenuto con il preset
            self.translation_script_edit.setPlainText(preset_text)
            # Sposta cursore alla fine
            cursor = self.translation_script_edit.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            self.translation_script_edit.setTextCursor(cursor)
            # Assicurati che la checkbox sia selezionata
            if hasattr(self, 'script_translation_check'):
                self.script_translation_check.setChecked(True)
    
    def _check_template_visibility(self):
        """Verifica e aggiorna visibilità template dopo inizializzazione"""
        if hasattr(self, 'template_widget') and hasattr(self, 'output_format_combo'):
            format_text = self.output_format_combo.currentText()
            is_docx = format_text.upper() == "DOCX"
            book_mode_active = hasattr(self, 'book_mode_check') and self.book_mode_check.isChecked()
            
            # Template visibile per DOCX o Book Mode
            self.template_widget.setVisible(is_docx or book_mode_active)
            
            # Se DOCX/Book Mode e template selezionato, mostra dettagli
            if (is_docx or book_mode_active) and hasattr(self, 'template_combo'):
                if self.template_combo.currentIndex() > 0:
                    self.on_template_changed(self.template_combo.currentIndex())
    
    def _update_image_options_availability(self):
        """Aggiorna disponibilità opzioni immagini AI in base al provider selezionato"""
        provider = self.provider_combo.currentData() if hasattr(self, 'provider_combo') else "openai"
        
        # Provider capabilities
        supports_translate = provider in ["openai", "gemini"]  # GPT-4 Vision, Gemini Vision
        supports_improve = provider in ["openai", "gemini"]    # DALL-E, Gemini
        supports_generate = provider == "openai"               # Solo DALL-E
        
        # Stili per opzioni disabilitate
        disabled_style = "font-weight: 600; color: #95a5a6;"  # Grigio
        enabled_style = "font-weight: 600; color: #2c3e50;"   # Normale
        
        # Traduci immagini
        if hasattr(self, 'translate_images_check'):
            self.translate_images_check.setEnabled(supports_translate)
            self.translate_images_check.setStyleSheet(enabled_style if supports_translate else disabled_style)
            if not supports_translate and self.translate_images_check.isChecked():
                self.translate_images_check.setChecked(False)
        
        # Migliora immagini
        if hasattr(self, 'improve_images_check'):
            self.improve_images_check.setEnabled(supports_improve)
            self.improve_images_check.setStyleSheet(enabled_style if supports_improve else disabled_style)
            if not supports_improve and self.improve_images_check.isChecked():
                self.improve_images_check.setChecked(False)
        
        # Genera immagini
        if hasattr(self, 'generate_images_check'):
            self.generate_images_check.setEnabled(supports_generate)
            self.generate_images_check.setStyleSheet(enabled_style if supports_generate else disabled_style)
            if not supports_generate and self.generate_images_check.isChecked():
                self.generate_images_check.setChecked(False)
    
    def on_output_format_changed(self, format_text: str):
        """Callback quando cambia formato output"""
        # Mostra/nascondi template solo per DOCX, MA sempre visibile se Book Mode è attivo
        if hasattr(self, 'template_widget'):
            is_docx = format_text.upper() == "DOCX"
            book_mode_active = hasattr(self, 'book_mode_check') and self.book_mode_check.isChecked()
            
            # Template sempre disponibile in Book Mode, altrimenti solo per DOCX
            self.template_widget.setVisible(is_docx or book_mode_active)
            
            if book_mode_active:
                # In Book Mode, aggiorna label template
                if hasattr(self, 'template_info_box'):
                    self.template_info_box.setText("💡 Seleziona un template per Book Mode (obbligatorio)")
            elif not is_docx:
                self.template_details.hide()
                if hasattr(self, 'template_info_box'):
                    self.template_info_box.setText("💡 Seleziona un template per riformattare il documento secondo uno stile predefinito")
        
        # Aggiorna suggerimento nome file se non è personalizzato
        if not self.use_custom_filename.isChecked():
            self._update_filename_suggestion()
    
    def on_template_changed(self, index: int):
        """Callback quando cambia template selezionato"""
        from src.template_manager import TemplateManager
        
        if index == 0:  # Nessuno
            self.template_info_box.setText("💡 Seleziona un template per riformattare il documento secondo uno stile predefinito")
            self.template_details.hide()
            return
        
        # Ottieni nome template
        template_name = self.template_combo.itemData(index)
        if not template_name:
            # Fallback: estrai dal testo
            template_text = self.template_combo.currentText()
            template_map = {
                "📚 Dispensa Formativa": "dispensa_formativa",
                "📖 Libro Semplificato": "libro_semplificato",
                "🔧 Manuale Tecnico": "manuale_tecnico"
            }
            template_name = template_map.get(template_text)
        
        if not template_name:
            return
        
        # Ottieni configurazione template
        template = TemplateManager.get_template(template_name)
        if not template:
            return
        
        # Costruisci testo informativo
        info_text = f"<b>{template['name']}</b><br>"
        info_text += f"{template['description']}<br><br>"
        
        # Dettagli formattazione
        styles = template.get('styles', {})
        margins = template.get('margins', {})
        
        info_text += "<b>Formattazione:</b><br>"
        if 'normal' in styles:
            normal = styles['normal']
            info_text += f"• Font normale: {normal.get('font_size', 'N/A')}pt"
            if 'line_spacing' in normal:
                info_text += f", interlinea: {normal['line_spacing']}"
            info_text += "<br>"
        
        if 'title' in styles:
            title = styles['title']
            info_text += f"• Titoli: {title.get('font_size', 'N/A')}pt"
            if title.get('bold'):
                info_text += ", grassetto"
            info_text += "<br>"
        
        if 'heading1' in styles:
            h1 = styles['heading1']
            info_text += f"• Heading 1: {h1.get('font_size', 'N/A')}pt"
            if h1.get('bold'):
                info_text += ", grassetto"
            info_text += "<br>"
        
        info_text += "<br><b>Margini pagina:</b><br>"
        top_margin = margins.get('top', 0)
        left_margin = margins.get('left', 0)
        info_text += f"• Superiore/Inferiore: {top_margin / 72:.2f}\" ({top_margin}pt)<br>"
        info_text += f"• Sinistro/Destro: {left_margin / 72:.2f}\" ({left_margin}pt)<br>"
        
        if 'page_size' in template:
            info_text += f"<br><b>Formato pagina:</b> {template['page_size']}"
        
        # Aggiungi informazioni su heading2 e heading3 se presenti
        if 'heading2' in styles:
            h2 = styles['heading2']
            info_text += f"<br>• Heading 2: {h2.get('font_size', 'N/A')}pt"
            if h2.get('bold'):
                info_text += ", grassetto"
        
        if 'heading3' in styles:
            h3 = styles['heading3']
            info_text += f"<br>• Heading 3: {h3.get('font_size', 'N/A')}pt"
            if h3.get('bold'):
                info_text += ", grassetto"
        
        # Mostra informazioni
        self.template_info_box.setText(f"✅ Template selezionato: <b>{template['name']}</b>")
        self.template_details.setText(info_text)
        self.template_details.show()
    
    def _update_filename_suggestion(self):
        """Aggiorna il suggerimento del nome file basato su file input e formato"""
        if not self.input_file:
            return
        
        from .utils import generate_output_filename
        from pathlib import Path
        
        input_path = Path(self.input_file)
        source_lang = self.source_lang_combo.currentText()
        target_lang = self.target_lang_combo.currentText()
        output_format = self.output_format_combo.currentText()
        
        suggested_name = generate_output_filename(
            str(input_path),
            source_lang,
            target_lang,
            output_format
        )
        
        # Rimuovi estensione per mostrare solo il nome
        suggested_name_no_ext = Path(suggested_name).stem
        
        # Aggiorna placeholder
        self.output_filename_edit.setPlaceholderText(
            f"Es: {suggested_name_no_ext} (lascia vuoto per usare questo nome)"
        )
    
    def load_saved_settings(self):
        """Carica impostazioni salvate"""
        # Carica cartella output salvata
        saved_output_dir = self.config.get_output_dir()
        if saved_output_dir:
            self.output_folder_edit.setText(saved_output_dir)
    
    def start_translation(self):
        """Avvia traduzione"""
        # Validazione
        if not self.input_file:
            QMessageBox.warning(self, "Errore", "Seleziona un file da tradurre.")
            return
        
        if not self.output_folder_edit.text():
            QMessageBox.warning(self, "Errore", "Seleziona una cartella di output.")
            return
        
        # Verifica/Imposta chiave API in base al provider selezionato
        provider = self.provider_combo.currentData()
        api_key = None
        
        if provider == "openai":
            if self.openai_key_edit.text().strip():
                # Usa chiave inserita manualmente
                api_key = self.openai_key_edit.text().strip()
                os.environ['OPENAI_API_KEY'] = api_key
                # Salva chiave per prossime sessioni
                self.config.set_api_key(api_key, "openai")
            else:
                # Verifica variabile d'ambiente o chiave salvata
                saved_key = self.config.get_api_key("openai")
                if saved_key:
                    os.environ['OPENAI_API_KEY'] = saved_key
                    api_key = saved_key
                else:
                    ok, msg = check_openai_key()
                    if not ok:
                        QMessageBox.warning(self, "Chiave API mancante", 
                            f"Chiave API OpenAI non trovata.\n\n{msg}\n\nInserisci la chiave nel campo sopra o imposta la variabile d'ambiente OPENAI_API_KEY.")
                        return
                    api_key = os.getenv('OPENAI_API_KEY')
        elif provider == "deepseek":
            if self.deepseek_key_edit.text().strip():
                # Usa chiave inserita manualmente
                api_key = self.deepseek_key_edit.text().strip()
                os.environ['DEEPSEEK_API_KEY'] = api_key
                # Salva chiave per prossime sessioni
                self.config.set_api_key(api_key, "deepseek")
            else:
                # Verifica variabile d'ambiente o chiave salvata
                saved_key = self.config.get_api_key("deepseek")
                if saved_key:
                    os.environ['DEEPSEEK_API_KEY'] = saved_key
                    api_key = saved_key
                else:
                    env_key = os.getenv('DEEPSEEK_API_KEY')
                    if not env_key:
                        QMessageBox.warning(self, "Chiave API mancante", 
                            "Chiave API DeepSeek non trovata.\n\nInserisci la chiave nel campo sopra o imposta la variabile d'ambiente DEEPSEEK_API_KEY.")
                        return
                    api_key = env_key
        elif provider == "gemini":
            if self.gemini_key_edit.text().strip():
                # Usa chiave inserita manualmente
                api_key = self.gemini_key_edit.text().strip()
                os.environ['GEMINI_API_KEY'] = api_key
                # Salva chiave per prossime sessioni
                self.config.set_api_key(api_key, "gemini")
            else:
                # Verifica variabile d'ambiente o chiave salvata
                saved_key = self.config.get_api_key("gemini")
                if saved_key:
                    os.environ['GEMINI_API_KEY'] = saved_key
                    api_key = saved_key
                else:
                    env_key = os.getenv('GEMINI_API_KEY')
                    if not env_key:
                        msg_box = QMessageBox(self)
                        msg_box.setIcon(QMessageBox.Warning)
                        msg_box.setWindowTitle("Chiave API mancante")
                        msg_box.setText("Chiave API Gemini non trovata.\n\nInserisci la chiave nel campo sopra o imposta la variabile d'ambiente GEMINI_API_KEY.")
                        msg_box.setStandardButtons(QMessageBox.Ok)
                        msg_box.exec()
                        return
                    api_key = env_key
        
        # Salva provider selezionato
        self.config.set_provider(provider)
        
        # Verifica se DeepSeek è selezionato e ci sono funzionalità immagini richieste
        if provider == "deepseek":
            if (self.translate_images_check.isChecked() or 
                self.improve_images_check.isChecked() or 
                self.generate_images_check.isChecked()):
                reply = QMessageBox.warning(
                    self, 
                    "Funzionalità non supportate",
                    "DeepSeek non supporta traduzione, miglioramento o generazione di immagini.\n\n"
                    "Vuoi continuare senza queste funzionalità?",
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply == QMessageBox.No:
                    return
                # Disabilita funzionalità immagini
                self.translate_images_check.setChecked(False)
                self.improve_images_check.setChecked(False)
                self.generate_images_check.setChecked(False)
        
        # Verifica se Gemini è selezionato
        if provider == "gemini":
            # Verifica che google-generativeai sia installato
            try:
                import google.generativeai as genai
            except ImportError:
                msg_box = QMessageBox(self)
                msg_box.setIcon(QMessageBox.Warning)
                msg_box.setWindowTitle("Dipendenze mancanti")
                msg_box.setText("google-generativeai non è installato per il provider Gemini.\n\n"
                               "Vuoi installarlo ora? (richiede connessione internet)\n\n"
                               "Oppure seleziona un altro provider (OpenAI o DeepSeek).")
                msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                reply = msg_box.exec()
                if reply == QMessageBox.Yes:
                    # Prova a installare
                    try:
                        import subprocess
                        import sys
                        self.log("Installazione google-generativeai...")
                        result = subprocess.run(
                            [sys.executable, "-m", "pip", "install", "google-generativeai"],
                            capture_output=True,
                            text=True,
                            timeout=120
                        )
                        if result.returncode == 0:
                            msg_box = QMessageBox(self)
                            msg_box.setIcon(QMessageBox.Information)
                            msg_box.setWindowTitle("Installazione completata")
                            msg_box.setText("google-generativeai installato con successo!\n\n"
                                          "Riprova la traduzione.")
                            msg_box.setStandardButtons(QMessageBox.Ok)
                            msg_box.exec()
                            return
                        else:
                            msg_box = QMessageBox(self)
                            msg_box.setIcon(QMessageBox.Critical)
                            msg_box.setWindowTitle("Errore installazione")
                            msg_box.setText(f"Impossibile installare google-generativeai:\n{result.stderr}\n\n"
                                          "Installa manualmente con: pip install google-generativeai")
                            msg_box.setStandardButtons(QMessageBox.Ok)
                            msg_box.exec()
                            return
                    except Exception as e:
                        msg_box = QMessageBox(self)
                        msg_box.setIcon(QMessageBox.Critical)
                        msg_box.setWindowTitle("Errore")
                        msg_box.setText(f"Errore durante installazione:\n{e}\n\n"
                                      "Installa manualmente con: pip install google-generativeai")
                        msg_box.setStandardButtons(QMessageBox.Ok)
                        msg_box.exec()
                        return
                else:
                    return
            
            # Verifica generazione immagini
            if self.generate_images_check.isChecked():
                msg_box = QMessageBox(self)
                msg_box.setIcon(QMessageBox.Warning)
                msg_box.setWindowTitle("Generazione immagini non disponibile")
                msg_box.setText("Gemini non supporta la generazione di immagini.\n"
                               "La generazione di immagini verrà ignorata durante la traduzione.\n\n"
                               "Vuoi continuare?")
                msg_box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
                reply = msg_box.exec()
                if reply == QMessageBox.No:
                    return
                # Disabilita generazione immagini
                self.generate_images_check.setChecked(False)
        
        # Verifica chiave API (fallback per OpenAI)
        if not api_key:
            ok, msg = check_openai_key()
            if not ok:
                    QMessageBox.critical(
                        self, 
                        "Errore", 
                        f"{msg}\n\nInserisci la chiave API nel campo 'Configurazione OpenAI API' sopra."
                    )
                    return
        
        # Disabilita controlli
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.progress_details.setText("")
        self.estimated_time_label.setText("")
        self.log_text.clear()
        self._stop_activity_animation()
        
        # Prepara parametri
        source_lang = self.source_lang_combo.currentText()
        target_lang = self.target_lang_combo.currentText()
        output_format = self.output_format_combo.currentText()
        output_dir = self.output_folder_edit.text()
        
        # Nome file personalizzato (se abilitato)
        custom_filename = None
        if self.use_custom_filename.isChecked():
            custom_filename = self.output_filename_edit.text().strip()
            if not custom_filename:
                QMessageBox.warning(self, "Errore", "Hai abilitato il nome file personalizzato ma non hai inserito un nome.")
                return
        
        # Ottieni contesto e script solo se abilitati
        context = None
        if hasattr(self, 'use_context') and self.use_context.isChecked():
            context = self.context_edit.toPlainText().strip() or None
        
        translation_script = None
        if hasattr(self, 'script_translation_check') and self.script_translation_check.isChecked():
            translation_script = self.translation_script_edit.toPlainText().strip() or None
            if not translation_script:
                # Se checkbox selezionata ma campo vuoto, usa default
                translation_script = "Rielabora il testo tradotto adattandolo al contesto e migliorando la leggibilità."
        glossary_text = self.glossary_edit.toPlainText().strip()
        glossary = [line.strip() for line in glossary_text.split('\n') if line.strip()] if glossary_text else None
        
        # Determina modalità immagini dalle checkbox
        translate_images = self.translate_images_check.isChecked()
        remove_images = self.remove_images_check.isChecked()
        improve_images = self.improve_images_check.isChecked()
        generate_images = self.generate_images_check.isChecked()
        keep_images = self.keep_images_check.isChecked()
        
        # Livello miglioramento immagini
        improve_level = None
        if improve_images:
            improve_level = self.improve_level_combo.currentData()
            if not improve_level:
                # Fallback: estrai dal testo
                level_text = self.improve_level_combo.currentText()
                if "Leggero" in level_text:
                    improve_level = "light"
                elif "Medio" in level_text:
                    improve_level = "medium"
                elif "Completo" in level_text:
                    improve_level = "full"
        
        # Modalità generazione immagini
        generate_mode = None
        if generate_images:
            generate_mode = self.generate_mode_combo.currentData()
            if not generate_mode:
                # Fallback: estrai dal testo
                mode_text = self.generate_mode_combo.currentText()
                if "capitolo" in mode_text.lower():
                    generate_mode = "per_chapter"
                elif "automatica" in mode_text.lower() or "auto" in mode_text.lower():
                    generate_mode = "auto"
        
        # Se nessuna opzione è selezionata, default: mantieni immagini
        if not translate_images and not remove_images and not improve_images:
            keep_images = True
        
        # Log per debug
        if improve_images:
            self.log(f"✨ Miglioramento immagini attivato: livello {improve_level}")
        if generate_images:
            self.log(f"🎨 Generazione immagini AI attivata: modalità {generate_mode}")
        
        # Ottieni opzioni contenuti aggiuntivi
        add_questions = False
        questions_type = None
        if hasattr(self, 'add_questions_check') and self.add_questions_check.isChecked():
            add_questions = True
            questions_type = self.questions_type_combo.currentData()
            if not questions_type:
                # Fallback: estrai dal testo
                type_text = self.questions_type_combo.currentText()
                if "Verifica" in type_text:
                    questions_type = "comprehensive"
                elif "Quiz" in type_text:
                    questions_type = "quiz"
                elif "Riflessione" in type_text:
                    questions_type = "reflection"
        
        add_insights = False
        insights_type = None
        if hasattr(self, 'add_insights_check') and self.add_insights_check.isChecked():
            add_insights = True
            insights_type = self.insights_type_combo.currentData()
            if not insights_type:
                # Fallback: estrai dal testo
                type_text = self.insights_type_combo.currentText()
                if "Note" in type_text and "Collegamenti" not in type_text:
                    insights_type = "explanatory"
                elif "Collegamenti" in type_text and "Note" not in type_text:
                    insights_type = "connections"
                else:
                    insights_type = "comprehensive"
        
        # Verifica se Book Mode è attivo
        book_mode = hasattr(self, 'book_mode_check') and self.book_mode_check.isChecked()
        
        if book_mode:
            # Book Mode: usa BookPipeline
            self.log("📖 Book Mode attivato")
            
            # Ottieni template (obbligatorio per Book Mode)
            template_index = self.template_combo.currentIndex()
            template_name = self.template_combo.itemData(template_index)
            if not template_name and template_index > 0:
                # Fallback: estrai dal testo
                template_text = self.template_combo.currentText()
                import re
                clean_text = re.sub(r'[📚📖🔧]', '', template_text).strip()
                template_map = {
                    "Dispensa Formativa": "dispensa_formativa",
                    "Libro Semplificato": "libro_semplificato",
                    "Manuale Tecnico": "manuale_tecnico"
                }
                template_name = template_map.get(clean_text)
            
            # Default template se nessuno selezionato
            if not template_name:
                template_name = "libro_semplificato"
                self.log(f"📋 Usando template di default: {template_name}")
            
            # Ottieni renderer PDF
            pdf_renderer = self.pdf_renderer_combo.currentData()
            if not pdf_renderer:
                pdf_renderer = "playwright"  # Default
            
            self.log(f"🎨 PDF Renderer: {pdf_renderer}")
            
            # Verifica disponibilità renderer
            if pdf_renderer == "playwright":
                from .renderers import PlaywrightPDFRenderer
                if not PlaywrightPDFRenderer.check_playwright_available():
                    reply = QMessageBox.warning(
                        self,
                        "Playwright non disponibile",
                        "Playwright non è installato.\n\n"
                        "Vuoi usare ReportLab come fallback?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    if reply == QMessageBox.Yes:
                        pdf_renderer = "reportlab"
                        self.log("⚠️ Fallback su ReportLab")
                    else:
                        return
                elif not PlaywrightPDFRenderer.check_chromium_installed():
                    reply = QMessageBox.warning(
                        self,
                        "Chromium non installato",
                        "Chromium non è installato per Playwright.\n\n"
                        "Esegui: python -m playwright install chromium\n\n"
                        "Vuoi usare ReportLab come fallback?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    if reply == QMessageBox.Yes:
                        pdf_renderer = "reportlab"
                        self.log("⚠️ Fallback su ReportLab")
                    else:
                        return
            
            # Crea BookPipeline
            pipeline = BookPipeline(
                input_file=self.input_file,
                source_lang=source_lang,
                target_lang=target_lang,
                output_dir=output_dir,
                template_name=template_name,
                pdf_renderer=pdf_renderer,
                provider=provider,
                provider_api_key=api_key,
                translate_images=translate_images,
                remove_images=remove_images,
                improve_images=improve_images,
                improve_images_level=improve_level if improve_level else "light",
                generate_images=generate_images,
                auto_ocr=self.auto_ocr_check.isChecked(),
                context=context,
                translation_script=translation_script,
                add_questions=add_questions,
                questions_type=questions_type if hasattr(self, 'questions_type_combo') else None,
                add_insights=add_insights,
                insights_type=insights_type if hasattr(self, 'insights_type_combo') else None,
                progress_callback=self.on_progress,
                log_callback=self.log
            )
            
            # Crea QThread per BookPipeline
            class BookModeThread(QThread):
                finished = Signal(dict)  # Passa risultato con dict
                error = Signal(str)
                progress_updated = Signal(float, str, object)
                log_message = Signal(str)
                
                def __init__(self, pipeline):
                    super().__init__()
                    self.pipeline = pipeline
                    # Crea wrapper per i callback
                    self.pipeline.progress_callback = lambda p, s, t=None: self.progress_updated.emit(p, s, t)
                    self.pipeline.log_callback = lambda m: self.log_message.emit(m)
                
                def run(self):
                    try:
                        result = self.pipeline.run()
                        self.finished.emit(result)
                    except Exception as e:
                        self.error.emit(str(e))
            
            # Crea e avvia thread Qt
            self.translation_thread = BookModeThread(pipeline)
            self.translation_thread.log_message.connect(self.log)
            self.translation_thread.progress_updated.connect(self.on_progress, Qt.QueuedConnection)
            self.translation_thread.finished.connect(self.on_book_mode_finished, Qt.QueuedConnection)
            self.translation_thread.error.connect(self.on_translation_error, Qt.QueuedConnection)
            self.translation_thread.start()
            return
        
        # Modalità normale: usa TranslationPipeline
        # Ottieni template (solo per DOCX)
        template_name = None
        if output_format.upper() == "DOCX":
            template_index = self.template_combo.currentIndex()
            if template_index > 0:  # 0 è "Nessuno"
                template_name = self.template_combo.itemData(template_index)
                if not template_name:
                    # Fallback: usa il testo dell'item (rimuovi emoji)
                    template_text = self.template_combo.currentText()
                    if template_text != "Nessuno (mantieni formattazione originale)":
                        # Rimuovi emoji e spazi extra
                        clean_text = template_text.strip()
                        # Rimuovi emoji comuni
                        import re
                        clean_text = re.sub(r'[📚📖🔧]', '', clean_text).strip()
                        
                        # Mappa testo a nome template
                        template_map = {
                            "Dispensa Formativa": "dispensa_formativa",
                            "Libro Semplificato": "libro_semplificato",
                            "Manuale Tecnico": "manuale_tecnico"
                        }
                        template_name = template_map.get(clean_text)
                
                # Log per debug
                if template_name:
                    self.log(f"📋 Template selezionato: {template_name}")
                else:
                    self.log("⚠️ Nessun template selezionato o template non riconosciuto")
        
        # Crea pipeline
        pipeline = TranslationPipeline(
            input_file=self.input_file,
            source_lang=source_lang,
            target_lang=target_lang,
            output_format=output_format,
            output_dir=output_dir,
            custom_filename=custom_filename,
            provider=provider,
            provider_api_key=api_key,
            translate_images=translate_images,
            remove_images=remove_images,
            auto_ocr=self.auto_ocr_check.isChecked(),
            context=context,
            translation_script=translation_script,
            glossary=glossary,
            template_name=template_name,
            improve_images=improve_images,
            improve_level=improve_level,
            generate_images=generate_images,
            generate_mode=generate_mode,
            add_questions=add_questions,
            questions_type=questions_type,
            add_insights=add_insights,
            insights_type=insights_type,
            progress_callback=self.on_progress,
            log_callback=self.log,
            cancel_flag=threading.Event()
        )
        
        # Avvia thread
        self.translation_thread = TranslationThread(pipeline)
        # Usa Qt.QueuedConnection per assicurare che i signal vengano gestiti nel thread principale
        self.translation_thread.progress_updated.connect(self.on_progress, Qt.QueuedConnection)
        self.translation_thread.log_message.connect(self.log, Qt.QueuedConnection)
        self.translation_thread.finished.connect(self.on_translation_finished, Qt.QueuedConnection)
        self.translation_thread.error.connect(self.on_translation_error, Qt.QueuedConnection)
        self.translation_thread.start()
        
        # Inizializza contatore log
        self._log_update_counter = 0
    
    def cancel_translation(self):
        """Annulla traduzione"""
        if self.translation_thread and self.translation_thread.isRunning():
            self.translation_thread.cancel()
            self.log("Annullamento in corso...")
    
    def on_progress(self, progress: float, step: str = "", estimated_time: Optional[float] = None):
        """Callback progresso"""
        try:
            # Aggiorna progress bar (thread-safe)
            self.progress_bar.setValue(int(progress))
            
            # Mostra/nascondi indicatore di attività
            if 0 < progress < 100:
                if not self.activity_indicator.isVisible():
                    self.activity_indicator.show()
                    self._start_activity_animation()
            elif progress >= 100:
                self.activity_indicator.hide()
                self._stop_activity_animation()
            
            # Aggiorna tempo stimato
            if estimated_time is not None and estimated_time > 0 and progress < 100:
                # Formatta tempo in modo leggibile
                if estimated_time < 60:
                    time_str = f"Tempo stimato: {int(estimated_time)}s"
                elif estimated_time < 3600:
                    minutes = int(estimated_time // 60)
                    seconds = int(estimated_time % 60)
                    time_str = f"Tempo stimato: {minutes}m {seconds}s"
                else:
                    hours = int(estimated_time // 3600)
                    minutes = int((estimated_time % 3600) // 60)
                    time_str = f"Tempo stimato: {hours}h {minutes}m"
                self.estimated_time_label.setText(time_str)
            elif progress >= 100:
                self.estimated_time_label.setText("")
            elif estimated_time is None and progress > 0:
                # Nascondi se non abbiamo ancora una stima
                self.estimated_time_label.setText("")
            
            if step:
                self.progress_label.setText(step)
                # Estrai dettagli dal messaggio se presenti
                if "chunk" in step.lower():
                    # Mostra dettagli chunk
                    try:
                        import re
                        match = re.search(r'(\d+)/(\d+)', step)
                        if match:
                            current = match.group(1)
                            total = match.group(2)
                            self.progress_details.setText(f"Chunk {current} di {total} - Traduzione in corso...")
                        else:
                            self.progress_details.setText("Traduzione in corso...")
                    except:
                        self.progress_details.setText("Elaborazione...")
                elif "OCR" in step:
                    self.progress_details.setText("Analisi documento...")
                elif "Estrazione" in step:
                    self.progress_details.setText("Lettura contenuto...")
                elif "Ricostruzione" in step or "Salvataggio" in step:
                    self.progress_details.setText("Creazione documento...")
                else:
                    self.progress_details.setText("")
            
            # Limita frequenza aggiornamenti per evitare repaint ricorsivi
            # Aggiorna solo se necessario (cambio significativo o widget visibile)
            if not hasattr(self, '_last_progress_update'):
                self._last_progress_update = 0
                self._last_progress_value = -1
            
            import time
            current_time = time.time()
            # Aggiorna massimo ogni 50ms o se il valore è cambiato significativamente
            if (current_time - self._last_progress_update > 0.05 or 
                abs(progress - self._last_progress_value) > 1.0 or
                not self.progress_bar.isVisible()):
                # Usa update() invece di repaint() per evitare repaint ricorsivi
                self.progress_bar.update()
                self._last_progress_update = current_time
                self._last_progress_value = progress
        except Exception as e:
            print(f"Errore aggiornamento progresso: {e}")
    
    def _start_activity_animation(self):
        """Avvia animazione indicatore attività"""
        if not hasattr(self, '_activity_timer'):
            # Crea QTimer con parent per assicurare thread safety
            self._activity_timer = QTimer(self)
            self._activity_timer.timeout.connect(self._update_activity_indicator)
            self._activity_counter = 0
        if not self._activity_timer.isActive():
            self._activity_timer.start(500)  # Aggiorna ogni 500ms
    
    def _stop_activity_animation(self):
        """Ferma animazione indicatore attività"""
        if hasattr(self, '_activity_timer'):
            self._activity_timer.stop()
        self.activity_indicator.setText("●")
        self.activity_indicator.setStyleSheet("color: #27ae60; font-size: 16pt; font-weight: bold;")
    
    def _update_activity_indicator(self):
        """Aggiorna indicatore attività con animazione"""
        # Verifica che il widget esista e sia visibile
        if not hasattr(self, 'activity_indicator') or not self.activity_indicator.isVisible():
            return
        
        if not hasattr(self, '_activity_counter'):
            self._activity_counter = 0
        
        # Ciclo di animazione: ● → ○ → ◐ → ◑
        symbols = ["●", "○", "◐", "◑"]
        self._activity_counter = (self._activity_counter + 1) % len(symbols)
        
        # Aggiorna testo e stile insieme per evitare doppio repaint
        color = ["#3498db", "#2980b9", "#5dade2", "#3498db"][self._activity_counter % 4]
        self.activity_indicator.setText(symbols[self._activity_counter])
        self.activity_indicator.setStyleSheet(f"color: {color}; font-size: 16pt; font-weight: bold;")
    
    def log(self, message: str):
        """Aggiunge messaggio al log"""
        try:
            # Limita la frequenza degli aggiornamenti per evitare repaint ricorsivi
            self.log_text.append(message)
            # Auto-scroll solo periodicamente per evitare troppi repaint
            if hasattr(self, '_log_update_counter'):
                self._log_update_counter += 1
            else:
                self._log_update_counter = 0
            
            # Aggiorna scrollbar solo ogni 5 messaggi o se è un messaggio importante
            if self._log_update_counter % 5 == 0 or 'ERRORE' in message or 'completata' in message.lower():
                scrollbar = self.log_text.verticalScrollBar()
                scrollbar.setValue(scrollbar.maximum())
        except Exception as e:
            print(f"Errore aggiornamento log: {e}")
    
    def on_book_mode_finished(self, result: dict):
        """Callback quando Book Mode è completato"""
        try:
            self.log(f"✅ Book Mode completato!")
            
            # Mostra messaggio di successo con file generati (nel thread principale)
            files_msg = "\n".join([f"  • {k}: {v}" for k, v in result.items()])
            msg_box = QMessageBox(self)
            msg_box.setIcon(QMessageBox.Information)
            msg_box.setWindowTitle("Book Mode completato")
            msg_box.setText(f"Documento generato con successo!\n\nFile generati:\n{files_msg}")
            msg_box.setStandardButtons(QMessageBox.Ok)
            msg_box.exec()
            
            # Assicurati che la finestra sia visibile
            self._ensure_visible()
            
            self.start_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_bar.setValue(100)
            self._stop_activity_animation()
        except Exception as e:
            self.log(f"Errore gestione completamento Book Mode: {e}")
    
    def on_translation_finished(self, output_path: str):
        """Callback fine traduzione"""
        try:
            self.log(f"✅ Traduzione completata! Percorso file: {output_path}")
            
            # Assicurati che la finestra sia visibile
            self._ensure_visible()
            
            self.start_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_bar.setValue(100)
            self.progress_label.setText("Completato!")
            self.progress_details.setText("")
            self.estimated_time_label.setText("")
            self._stop_activity_animation()
            
            # Converti in Path assoluto
            try:
                output_file = Path(output_path).resolve()
                self.log(f"📁 Percorso assoluto file: {output_file}")
                self.log(f"📂 Cartella: {output_file.parent}")
                self.log(f"📄 Nome file: {output_file.name}")
            except Exception as e:
                self.log(f"ERRORE conversione percorso: {e}")
                output_file = Path(output_path)
            
            # Verifica che il file esista
            if not output_file.exists():
                # Cerca il file nella cartella output
                output_dir = Path(self.output_folder_edit.text()) if self.output_folder_edit.text() else output_file.parent
                self.log(f"🔍 Ricerca file in: {output_dir}")
                
                # Lista tutti i file nella cartella
                if output_dir.exists():
                    files = list(output_dir.glob("*"))
                    self.log(f"📋 File trovati nella cartella ({len(files)}):")
                    for f in files[:10]:  # Mostra solo i primi 10
                        self.log(f"   - {f.name}")
                
                error_msg = (
                    f"⚠️ Il file tradotto non è stato trovato!\n\n"
                    f"Percorso cercato:\n{output_file}\n\n"
                    f"Cartella output:\n{output_file.parent}\n\n"
                    f"Verifica:\n"
                    f"1. Che la cartella esista: {output_file.parent.exists()}\n"
                    f"2. Che tu abbia i permessi di scrittura\n"
                    f"3. Controlla i log sopra per vedere i file nella cartella"
                )
                self.log(f"❌ ERRORE: {error_msg}")
                
                msg = QMessageBox(self)
                msg.setIcon(QMessageBox.Warning)
                msg.setWindowTitle("File non trovato")
                msg.setText(error_msg)
                msg.addButton("OK", QMessageBox.AcceptRole)
                msg.exec()
                
                # Assicurati che la finestra rimanga aperta
                self._ensure_visible()
                return
            
            # Trova file log (stesso nome del file output con _log.json)
            log_path = output_file.parent / (output_file.stem + "_log.json")
            log_info = ""
            if log_path.exists():
                log_info = f"\n\n📋 Log dettagliato: {log_path.name}"
            
            # Mostra percorso completo e nome file
            file_size = format_size(output_file.stat().st_size) if output_file.exists() else "N/A"
            message_text = f"✅ Traduzione completata con successo!\n\n"
            message_text += f"📁 Cartella:\n{output_file.parent}\n\n"
            message_text += f"📄 File:\n{output_file.name}\n\n"
            message_text += f"💾 Dimensione: {file_size}{log_info}"
            
            # Popup con risultato
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Information)
            msg.setWindowTitle("Traduzione completata")
            msg.setText(message_text)
            
            open_folder_btn = msg.addButton("📂 Apri cartella", QMessageBox.ActionRole)
            if log_path.exists():
                view_log_btn = msg.addButton("📋 Visualizza log", QMessageBox.ActionRole)
            msg.addButton("OK", QMessageBox.AcceptRole)
            
            # Assicurati che la finestra principale rimanga visibile
            self._ensure_visible()
            
            result = msg.exec()
            
            clicked_btn = msg.clickedButton()
            if clicked_btn == open_folder_btn:
                # Apri cartella
                folder = str(output_file.parent)
                self.log(f"Apertura cartella: {folder}")
                try:
                    if sys.platform == "win32":
                        os.startfile(folder)
                    elif sys.platform == "darwin":
                        os.system(f"open '{folder}'")
                    else:
                        os.system(f"xdg-open '{folder}'")
                except Exception as e:
                    self.log(f"Errore apertura cartella: {e}")
                    QMessageBox.warning(self, "Errore", f"Impossibile aprire la cartella:\n{e}\n\nPercorso: {folder}")
            elif log_path.exists() and clicked_btn == view_log_btn:
                # Apri file log
                self.log(f"Apertura log: {log_path}")
                try:
                    if sys.platform == "win32":
                        os.startfile(str(log_path))
                    elif sys.platform == "darwin":
                        os.system(f"open '{log_path}'")
                    else:
                        os.system(f"xdg-open '{log_path}'")
                except Exception as e:
                    self.log(f"Errore apertura log: {e}")
                    QMessageBox.warning(self, "Errore", f"Impossibile aprire il log:\n{e}")
            
            # Assicurati che la finestra rimanga aperta e visibile
            self._ensure_visible()
            
        except Exception as e:
            # Gestisci errori senza chiudere l'app
            import traceback
            error_details = traceback.format_exc()
            self.log(f"ERRORE durante gestione completamento:\n{error_details}")
            QMessageBox.critical(
                self, 
                "Errore", 
                f"Si è verificato un errore:\n{str(e)}\n\n"
                f"La finestra rimane aperta.\n"
                f"Controlla i log per maggiori dettagli."
            )
            # Assicurati che la finestra rimanga aperta
            self._ensure_visible()
    
    def on_translation_error(self, error_msg: str):
        """Callback errore traduzione"""
        try:
            self.start_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_label.setText("Errore")
            self.progress_details.setText("")
            self.estimated_time_label.setText("")
            self._stop_activity_animation()
            
            QMessageBox.critical(self, "Errore traduzione", f"Si è verificato un errore:\n{error_msg}\n\nLa finestra rimane aperta per permettere di riprovare.")
        except Exception as e:
            # Gestisci errori senza chiudere l'app
            self.log(f"Errore durante gestione errore: {e}")
    
    def install_and_verify_all(self):
        """Installa e verifica tutte le dipendenze con un click"""
        # Apri dialog con schema dettagliato
        dialog = DependencyDialog(self)
        dialog.exec()
    
    def setup_dependencies(self):
        """Avvia setup dipendenze esterne (Tesseract, Poppler)"""
        from .utils import get_setup_script_path
        setup_script = get_setup_script_path()
        
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Setup Dipendenze Esterne")
        msg.setText("Lo script di installazione verrà avviato in una nuova finestra.")
        msg.setInformativeText("Segui le istruzioni per completare l'installazione.\n\nDopo l'installazione, riavvia l'applicazione.")
        msg.addButton("OK", QMessageBox.AcceptRole)
        msg.exec()
        
        try:
            import subprocess
            subprocess.Popen([sys.executable, setup_script], 
                           creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0)
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore",
                f"Impossibile avviare lo script di installazione:\n{e}\n\n"
                f"Esegui manualmente: python {setup_script}"
            )
    
    def verify_configuration(self):
        """Verifica configurazione completa"""
        issues = []
        info = []
        warnings = []
        
        # Verifica provider selezionato e chiavi API
        provider = self.provider_combo.currentData() if hasattr(self, 'provider_combo') else None
        if provider:
            info.append(f"🔧 Provider selezionato: {provider.upper()}")
            
            if provider == "openai":
                ok, msg = check_openai_key()
                if ok:
                    info.append("✅ OPENAI_API_KEY configurata")
                else:
                    issues.append(f"❌ {msg}")
            elif provider == "deepseek":
                deepseek_key = self.config.get_api_key("deepseek") or os.getenv('DEEPSEEK_API_KEY')
                if deepseek_key or (hasattr(self, 'deepseek_key_edit') and self.deepseek_key_edit.text().strip()):
                    info.append("✅ DEEPSEEK_API_KEY configurata")
                else:
                    issues.append("❌ DEEPSEEK_API_KEY non trovata")
            elif provider == "gemini":
                gemini_key = self.config.get_api_key("gemini") or os.getenv('GEMINI_API_KEY')
                if gemini_key or (hasattr(self, 'gemini_key_edit') and self.gemini_key_edit.text().strip()):
                    info.append("✅ GEMINI_API_KEY configurata")
                else:
                    issues.append("❌ GEMINI_API_KEY non trovata")
        
        # Verifica dipendenze
        ok, missing = check_dependencies()
        if ok:
            info.append("✅ Dipendenze esterne installate (Tesseract, Poppler)")
        else:
            warnings.append(f"⚠️ Dipendenze mancanti: {missing}")
        
        # Verifica Playwright (opzionale per Book Mode)
        try:
            from .renderers import PlaywrightPDFRenderer
            if PlaywrightPDFRenderer.check_playwright_available():
                if PlaywrightPDFRenderer.check_chromium_installed():
                    info.append("✅ Playwright e Chromium installati (per Book Mode)")
                else:
                    warnings.append("⚠️ Playwright installato ma Chromium mancante (usa: python -m playwright install chromium)")
            else:
                warnings.append("ℹ️ Playwright non installato (opzionale per Book Mode con renderer Playwright)")
        except:
            warnings.append("ℹ️ Playwright non disponibile (opzionale)")
        
        # Verifica Pandoc (opzionale per Book Mode)
        try:
            from .pandoc_formatter import PandocFormatter
            if PandocFormatter.check_pandoc_available():
                info.append("✅ Pandoc installato (per Book Mode con renderer LaTeX)")
            else:
                warnings.append("ℹ️ Pandoc non installato (opzionale per Book Mode con renderer LaTeX)")
        except:
            warnings.append("ℹ️ Pandoc non disponibile (opzionale)")
        
        # Verifica cartella output
        output_dir = self.config.get_output_dir()
        if output_dir:
            info.append(f"📁 Cartella output: {output_dir}")
        else:
            info.append("📁 Cartella output: non impostata (verrà chiesta all'avvio)")
        
        # Verifica cartella temp
        from .utils import ensure_temp_dir
        temp_dir = ensure_temp_dir()
        info.append(f"📂 Cartella temp: {temp_dir}")
        
        # Costruisci messaggio
        message = "Verifica Configurazione\n\n"
        
        if info:
            message += "Configurazione:\n" + "\n".join(info) + "\n\n"
        
        if warnings:
            message += "Note:\n" + "\n".join(warnings) + "\n\n"
        
        if issues:
            message += "Problemi trovati:\n" + "\n".join(issues)
        else:
            message += "✅ Tutto configurato correttamente!"
        
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Verifica Configurazione")
        if issues:
            msg_box.setIcon(QMessageBox.Warning)
        elif warnings:
            msg_box.setIcon(QMessageBox.Information)
        else:
            msg_box.setIcon(QMessageBox.Information)
        msg_box.setText(message)
        msg_box.exec()
    
    def run_tests(self):
        """Esegue la suite di test"""
        import subprocess
        from pathlib import Path
        
        test_script = Path(__file__).parent.parent / "tests" / "run_tests.py"
        
        if not test_script.exists():
            QMessageBox.warning(
                self,
                "Test non trovati",
                f"File di test non trovato:\n{test_script}\n\n"
                "Assicurati che la cartella tests/ esista."
            )
            return
        
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Esegui Test")
        msg.setText("I test verranno eseguiti in una nuova finestra.")
        msg.setInformativeText("Controlla la finestra del terminale per i risultati.")
        msg.addButton("OK", QMessageBox.AcceptRole)
        msg.exec()
        
        try:
            subprocess.Popen([sys.executable, str(test_script)], 
                           creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0)
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore",
                f"Impossibile avviare i test:\n{e}\n\n"
                f"Esegui manualmente: python {test_script}"
            )
    
    def clean_temp_folder(self):
        """Pulisce la cartella temp"""
        from .utils import clean_temp_dir, ensure_temp_dir
        
        temp_dir = ensure_temp_dir()
        
        # Conta file e cartelle
        all_items = list(temp_dir.glob("*"))
        file_count = sum(1 for item in all_items if item.is_file())
        dir_count = sum(1 for item in all_items if item.is_dir())
        total_size = sum(f.stat().st_size for f in temp_dir.glob("**/*") if f.is_file())
        
        if file_count == 0 and dir_count == 0:
            QMessageBox.information(
                self,
                "Pulizia Temp",
                "La cartella temp è già vuota."
            )
            return
        
        # Formatta dimensione
        size_str = format_size(total_size) if total_size > 0 else "0 B"
        items_info = []
        if file_count > 0:
            items_info.append(f"{file_count} file")
        if dir_count > 0:
            items_info.append(f"{dir_count} cartelle")
        items_str = " e ".join(items_info)
        
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Question)
        msg.setWindowTitle("Pulisci Cartella Temp")
        msg.setText(f"Vuoi eliminare {items_str} dalla cartella temp?")
        msg.setInformativeText(f"Cartella: {temp_dir}\nDimensione totale: {size_str}")
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        
        if msg.exec() == QMessageBox.Yes:
            try:
                clean_temp_dir()
                QMessageBox.information(
                    self,
                    "Pulizia Completata",
                    f"✅ {items_str} eliminati dalla cartella temp.\nSpazio liberato: {size_str}"
                )
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Errore",
                    f"Impossibile pulire la cartella temp:\n{e}"
                )
    
    def open_logs_folder(self):
        """Apre la cartella dei log"""
        from pathlib import Path
        
        # Cerca cartella output o usa cartella corrente
        output_dir = self.config.get_output_dir()
        if not output_dir:
            output_dir = Path.cwd()
        else:
            output_dir = Path(output_dir)
        
        if not output_dir.exists():
            # Prova a creare la cartella se non esiste
            try:
                output_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                QMessageBox.warning(
                    self,
                    "Cartella non trovata",
                    f"La cartella non esiste e non può essere creata:\n{output_dir}\n\nErrore: {e}"
                )
                return
        
        # Conta file log nella cartella
        log_files = list(output_dir.glob("*.json"))
        log_count = len(log_files)
        
        try:
            if sys.platform == "win32":
                os.startfile(str(output_dir))
            elif sys.platform == "darwin":
                os.system(f"open '{output_dir}'")
            else:
                os.system(f"xdg-open '{output_dir}'")
            
            # Mostra info se ci sono log
            if log_count > 0:
                QMessageBox.information(
                    self,
                    "Cartella Aperta",
                    f"Cartella aperta con successo.\n\nTrovati {log_count} file di log JSON."
                )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Errore",
                f"Impossibile aprire la cartella:\n{e}\n\nPercorso: {output_dir}"
            )

