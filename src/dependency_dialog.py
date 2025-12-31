"""
Finestra di dialogo per installazione e verifica dipendenze
Mostra schema dettagliato in tempo reale
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextBrowser, QProgressBar
)
from PySide6.QtCore import Qt, QThread, Signal
from typing import Dict, List
import subprocess
import sys
from pathlib import Path


class InstallThread(QThread):
    """Thread per installazione dipendenze"""
    status_updated = Signal(str)  # Messaggio di stato
    progress_updated = Signal(int)  # Percentuale
    finished = Signal(bool, str)  # success, message
    
    def __init__(self):
        super().__init__()
        self.packages_to_install = []
        self.install_playwright = False
        self.install_chromium = False
    
    def set_tasks(self, packages: List[str], playwright: bool, chromium: bool):
        self.packages_to_install = packages
        self.install_playwright = playwright
        self.install_chromium = chromium
    
    def run(self):
        messages = []
        try:
            # 1. Installa package Python
            # Se ci sono package mancanti, installa tutto da requirements.txt
            if self.packages_to_install:
                self.status_updated.emit("📦 Installazione package Python...")
                self.progress_updated.emit(10)
                
                requirements_path = Path(__file__).parent.parent / "requirements.txt"
                if requirements_path.exists():
                    result = subprocess.run(
                        [sys.executable, "-m", "pip", "install", "-r", str(requirements_path)],
                        capture_output=True,
                        text=True,
                        timeout=600
                    )
                    if result.returncode == 0:
                        messages.append("✅ Package Python installati")
                        self.status_updated.emit("✅ Package Python installati")
                    else:
                        error_msg = result.stderr[:200] if result.stderr else result.stdout[:200]
                        messages.append(f"⚠️ Errore: {error_msg}")
                        self.status_updated.emit(f"⚠️ Errore installazione: {error_msg}")
                else:
                    messages.append("❌ requirements.txt non trovato")
                    self.status_updated.emit("❌ requirements.txt non trovato")
            
            self.progress_updated.emit(50)
            
            # 2. Installa Playwright
            if self.install_playwright:
                self.status_updated.emit("🎭 Installazione Playwright...")
                self.progress_updated.emit(60)
                
                result = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "playwright"],
                    capture_output=True,
                    text=True,
                    timeout=300
                )
                if result.returncode == 0:
                    messages.append("✅ Playwright installato")
                    self.status_updated.emit("✅ Playwright installato")
                else:
                    messages.append("⚠️ Errore installazione Playwright")
                    self.status_updated.emit("⚠️ Errore installazione Playwright")
            
            self.progress_updated.emit(80)
            
            # 3. Installa Chromium
            if self.install_chromium:
                self.status_updated.emit("🌐 Installazione Chromium (può richiedere alcuni minuti)...")
                self.progress_updated.emit(85)
                
                result = subprocess.run(
                    [sys.executable, "-m", "playwright", "install", "chromium"],
                    capture_output=True,
                    text=True,
                    timeout=600
                )
                if result.returncode == 0:
                    messages.append("✅ Chromium installato")
                    self.status_updated.emit("✅ Chromium installato")
                else:
                    messages.append("⚠️ Errore installazione Chromium")
                    self.status_updated.emit("⚠️ Errore installazione Chromium")
            
            self.progress_updated.emit(100)
            self.status_updated.emit("✅ Installazione completata!")
            
            self.finished.emit(True, "\n".join(messages))
            
        except subprocess.TimeoutExpired:
            self.finished.emit(False, "Timeout durante installazione")
        except Exception as e:
            self.finished.emit(False, f"Errore: {e}")


class DependencyDialog(QDialog):
    """Dialog per installazione e verifica dipendenze"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("✨ Installa e Verifica Tutto")
        self.setMinimumWidth(700)
        self.setMinimumHeight(600)
        self.install_thread = None
        
        self.init_ui()
        # Posticipa check_dependencies usando showEvent invece di chiamarlo direttamente
        # Questo evita problemi durante l'inizializzazione
        self._deps_loaded = False
    
    def showEvent(self, event):
        """Chiamato quando la finestra viene mostrata"""
        super().showEvent(event)
        # Carica dipendenze solo quando la finestra è visibile
        if not self._deps_loaded:
            self.check_dependencies()
            self._deps_loaded = True
    
    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Titolo
        title = QLabel("📋 Schema Dipendenze")
        title.setStyleSheet("font-size: 16pt; font-weight: bold; color: #2c3e50;")
        layout.addWidget(title)
        
        # Area testo per schema
        self.schema_text = QTextBrowser()
        self.schema_text.setStyleSheet("""
            QTextBrowser {
                background-color: #f8f9fa;
                border: 2px solid #dee2e6;
                border-radius: 8px;
                padding: 15px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 10pt;
            }
        """)
        layout.addWidget(self.schema_text)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Status label
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #3498db; font-weight: bold; padding: 5px;")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        
        # Pulsanti
        buttons_layout = QHBoxLayout()
        
        self.install_btn = QPushButton("🚀 Installa Dipendenze Mancanti")
        self.install_btn.setStyleSheet("""
            QPushButton {
                background-color: #27ae60;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
            QPushButton:disabled {
                background-color: #95a5a6;
            }
        """)
        self.install_btn.clicked.connect(self.start_installation)
        buttons_layout.addWidget(self.install_btn)
        
        self.refresh_btn = QPushButton("🔄 Aggiorna Schema")
        self.refresh_btn.clicked.connect(self.check_dependencies)
        buttons_layout.addWidget(self.refresh_btn)
        
        close_btn = QPushButton("Chiudi")
        close_btn.clicked.connect(self.accept)
        buttons_layout.addWidget(close_btn)
        
        layout.addLayout(buttons_layout)
        
        self.setLayout(layout)
    
    def check_dependencies(self):
        """Verifica e mostra schema dipendenze"""
        from .utils import check_all_dependencies
        
        deps = check_all_dependencies()
        
        # Costruisci schema HTML
        schema = []
        schema.append("<div style='font-family: monospace;'>")
        schema.append("<h2 style='color: #2c3e50; margin-top: 0;'>📦 DIPENDENZE PYTHON</h2>")
        
        installed = deps['python_packages']['installed']
        missing = deps['python_packages']['missing']
        
        if installed:
            schema.append(f"<p><strong style='color: #27ae60;'>✅ Installati ({len(installed)}):</strong></p>")
            schema.append("<ul style='margin: 5px 0;'>")
            for pkg, ver in list(installed.items())[:15]:
                schema.append(f"<li style='color: #27ae60;'>{pkg} <span style='color: #7f8c8d;'>({ver})</span></li>")
            if len(installed) > 15:
                schema.append(f"<li style='color: #7f8c8d;'>... e altri {len(installed) - 15} package</li>")
            schema.append("</ul>")
        
        if missing:
            schema.append(f"<p><strong style='color: #e74c3c;'>❌ Mancanti ({len(missing)}):</strong></p>")
            schema.append("<ul style='margin: 5px 0;'>")
            for pkg in missing:
                schema.append(f"<li style='color: #e74c3c;'>{pkg}</li>")
            schema.append("</ul>")
            self.install_btn.setEnabled(True)
        else:
            schema.append("<p><strong style='color: #27ae60;'>✅ Tutti i package Python installati</strong></p>")
            if not deps['optional']['playwright'] or not deps['optional']['chromium']:
                self.install_btn.setEnabled(True)
            else:
                self.install_btn.setEnabled(False)
        
        schema.append("<hr style='margin: 15px 0; border: 1px solid #dee2e6;'>")
        schema.append("<h2 style='color: #2c3e50;'>🔧 DIPENDENZE ESTERNE</h2>")
        
        ext = deps['external']
        tesseract_status = '<span style="color: #27ae60;">Installato</span>' if ext['tesseract'] else '<span style="color: #e74c3c;">Mancante</span>'
        poppler_status = '<span style="color: #27ae60;">Installato</span>' if ext['poppler'] else '<span style="color: #e74c3c;">Mancante</span>'
        pandoc_status = '<span style="color: #27ae60;">Installato</span>' if ext['pandoc'] else '<span style="color: #f39c12;">Opzionale (per LaTeX)</span>'
        
        tesseract_icon = '✅' if ext['tesseract'] else '❌'
        poppler_icon = '✅' if ext['poppler'] else '❌'
        pandoc_icon = '✅' if ext['pandoc'] else '⚠️'
        
        schema.append(f"<p>{tesseract_icon} <strong>Tesseract OCR:</strong> {tesseract_status}</p>")
        schema.append(f"<p>{poppler_icon} <strong>Poppler:</strong> {poppler_status}</p>")
        schema.append(f"<p>{pandoc_icon} <strong>Pandoc:</strong> {pandoc_status}</p>")
        
        schema.append("<hr style='margin: 15px 0; border: 1px solid #dee2e6;'>")
        schema.append("<h2 style='color: #2c3e50;'>🎨 DIPENDENZE OPZIONALI</h2>")
        
        opt = deps['optional']
        playwright_status = '<span style="color: #27ae60;">Installato</span>' if opt['playwright'] else '<span style="color: #e74c3c;">Mancante</span>'
        chromium_status = '<span style="color: #27ae60;">Installato</span>' if opt['chromium'] else '<span style="color: #e74c3c;">Mancante</span>'
        
        playwright_icon = '✅' if opt['playwright'] else '❌'
        chromium_icon = '✅' if opt['chromium'] else '❌'
        
        schema.append(f"<p>{playwright_icon} <strong>Playwright:</strong> {playwright_status}</p>")
        schema.append(f"<p>{chromium_icon} <strong>Chromium:</strong> {chromium_status}</p>")
        
        schema.append("</div>")
        
        self.schema_text.setHtml("".join(schema))
        self.deps = deps
    
    def start_installation(self):
        """Avvia installazione dipendenze mancanti"""
        from .utils import check_all_dependencies
        
        deps = check_all_dependencies()
        missing = deps['python_packages']['missing']
        needs_playwright = not deps['optional']['playwright']
        needs_chromium = not deps['optional']['chromium']
        
        if not missing and not needs_playwright and not needs_chromium:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self, "Nessuna installazione necessaria", "Tutte le dipendenze sono già installate!")
            return
        
        # Conferma installazione
        from PySide6.QtWidgets import QMessageBox
        install_items = []
        if missing:
            install_items.append(f"{len(missing)} package Python")
        if needs_playwright:
            install_items.append("Playwright")
        if needs_chromium:
            install_items.append("Chromium")
        
        items_text = '\n• '.join(install_items)
        message_text = f"Vuoi installare:\n\n• {items_text}\n\nRichiede connessione internet. Continuare?"
        
        reply = QMessageBox.question(
            self,
            "Conferma installazione",
            message_text,
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.No:
            return
        
        # Disabilita pulsante
        self.install_btn.setEnabled(False)
        self.refresh_btn.setEnabled(False)
        
        # Mostra progress bar
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Crea thread installazione
        if self.install_thread and self.install_thread.isRunning():
            # Se c'è già un thread in esecuzione, non crearne un altro
            return
        
        self.install_thread = InstallThread()
        self.install_thread.set_tasks(missing, needs_playwright, needs_chromium)
        # I signal sono già thread-safe di default in PySide6
        self.install_thread.status_updated.connect(self.update_status)
        self.install_thread.progress_updated.connect(self.progress_bar.setValue)
        self.install_thread.finished.connect(self.installation_finished)
        self.install_thread.start()
    
    def update_status(self, message: str):
        """Aggiorna messaggio di stato (chiamato dal thread principale tramite signal)"""
        # Aggiorna label (thread-safe, i signal sono già nel thread principale)
        self.status_label.setText(message)
        
        # Aggiorna schema text (semplificato, senza lambda)
        try:
            current_html = self.schema_text.toHtml()
            if "🔄 <strong>Stato:</strong>" not in current_html:
                status_html = f"<hr><p style='color: #3498db;'>🔄 <strong>Stato:</strong> {message}</p>"
                self.schema_text.setHtml(current_html + status_html)
            else:
                # Sostituisci stato esistente
                import re
                new_html = re.sub(
                    r"<p style='color: #3498db;'>🔄 <strong>Stato:</strong>.*?</p>",
                    f"<p style='color: #3498db;'>🔄 <strong>Stato:</strong> {message}</p>",
                    current_html
                )
                self.schema_text.setHtml(new_html)
        except Exception:
            # Ignora errori di aggiornamento UI
            pass
    
    def installation_finished(self, success: bool, message: str):
        """Callback fine installazione (chiamato dal thread principale tramite signal)"""
        # I signal con Qt.QueuedConnection sono già nel thread principale, quindi possiamo aggiornare direttamente
        self.progress_bar.setValue(100)
        self.install_btn.setEnabled(True)
        self.refresh_btn.setEnabled(True)
        
        if success:
            self.status_label.setText("✅ Installazione completata!")
            self.status_label.setStyleSheet("color: #27ae60; font-weight: bold; padding: 5px;")
        else:
            self.status_label.setText(f"⚠️ {message}")
            self.status_label.setStyleSheet("color: #e74c3c; font-weight: bold; padding: 5px;")
        
        # Aggiorna schema direttamente (i signal sono già nel thread principale)
        self.check_dependencies()

