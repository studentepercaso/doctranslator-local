"""
Test per verificare che non ci siano errori Qt durante l'inizializzazione e l'uso dell'applicazione.
Questi test catturano errori come:
- QWidget::repaint: Recursive repaint detected
- QBackingStore::endPaint() called with active painter
- QObject: Cannot create children for a parent that is in a different thread
- QObject::startTimer: Timers can only be used with threads started with QThread
"""
import unittest
import sys
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

# Aggiungi il percorso root al PYTHONPATH
root_path = Path(__file__).parent.parent
sys.path.insert(0, str(root_path))


class TestQtErrors(unittest.TestCase):
    """Test per verificare assenza di errori Qt"""
    
    def setUp(self):
        """Setup test - crea QApplication se non esiste"""
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            self.app = QApplication(sys.argv)
        else:
            self.app = QApplication.instance()
    
    def test_no_qt_errors_on_init(self):
        """Test che l'inizializzazione non produca errori Qt"""
        from src.gui import MainWindow
        
        # Cattura stderr per rilevare errori Qt
        stderr_capture = io.StringIO()
        
        with redirect_stderr(stderr_capture):
            try:
                window = MainWindow()
                
                # Attendi un po' per permettere a QTimer di completare
                from PySide6.QtCore import QTimer
                import time
                
                # Processa eventi Qt per un breve periodo
                for _ in range(10):
                    self.app.processEvents()
                    time.sleep(0.01)
                
                # Verifica che non ci siano errori Qt nello stderr
                stderr_output = stderr_capture.getvalue()
                
                qt_errors = [
                    "QWidget::repaint: Recursive repaint detected",
                    "QBackingStore::endPaint()",
                    "Cannot create children for a parent that is in a different thread",
                    "Timers can only be used with threads started with QThread",
                    "QObject::startTimer",
                ]
                
                found_errors = []
                for error in qt_errors:
                    if error in stderr_output:
                        found_errors.append(error)
                
                if found_errors:
                    self.fail(
                        f"Trovati errori Qt durante l'inizializzazione:\n"
                        f"{chr(10).join(found_errors)}\n\n"
                        f"Stderr completo:\n{stderr_output}"
                    )
                
                # Verifica che la finestra sia stata creata correttamente
                self.assertIsNotNone(window)
                window.close()
                
            except Exception as e:
                self.fail(f"Errore durante inizializzazione: {e}")
    
    def test_no_qt_errors_on_provider_change(self):
        """Test che il cambio provider non produca errori Qt"""
        from src.gui import MainWindow
        
        stderr_capture = io.StringIO()
        
        with redirect_stderr(stderr_capture):
            try:
                window = MainWindow()
                
                # Cambia provider rapidamente
                providers = ["openai", "deepseek", "gemini"]
                for provider in providers:
                    provider_index = -1
                    for i in range(window.provider_combo.count()):
                        if window.provider_combo.itemData(i) == provider:
                            provider_index = i
                            break
                    if provider_index >= 0:
                        window.provider_combo.setCurrentIndex(provider_index)
                        window.provider_combo.currentIndexChanged.emit(provider_index)
                    
                    # Processa eventi
                    self.app.processEvents()
                
                stderr_output = stderr_capture.getvalue()
                
                qt_errors = [
                    "QWidget::repaint: Recursive repaint detected",
                    "QBackingStore::endPaint()",
                ]
                
                found_errors = [e for e in qt_errors if e in stderr_output]
                
                if found_errors:
                    self.fail(
                        f"Trovati errori Qt durante cambio provider:\n"
                        f"{chr(10).join(found_errors)}\n\n"
                        f"Stderr completo:\n{stderr_output}"
                    )
                
                window.close()
                
            except Exception as e:
                self.fail(f"Errore durante cambio provider: {e}")
    
    def test_no_qt_errors_on_widget_toggles(self):
        """Test che i toggle di widget non producano errori Qt"""
        from src.gui import MainWindow
        
        stderr_capture = io.StringIO()
        
        with redirect_stderr(stderr_capture):
            try:
                window = MainWindow()
                
                # Testa vari toggle
                if hasattr(window, 'book_mode_check'):
                    window.book_mode_check.setChecked(True)
                    self.app.processEvents()
                    window.book_mode_check.setChecked(False)
                    self.app.processEvents()
                
                if hasattr(window, 'script_translation_check'):
                    window.script_translation_check.setChecked(True)
                    self.app.processEvents()
                    window.script_translation_check.setChecked(False)
                    self.app.processEvents()
                
                if hasattr(window, 'context_checkbox'):
                    window.context_checkbox.setChecked(True)
                    self.app.processEvents()
                    window.context_checkbox.setChecked(False)
                    self.app.processEvents()
                
                stderr_output = stderr_capture.getvalue()
                
                qt_errors = [
                    "QWidget::repaint: Recursive repaint detected",
                    "QBackingStore::endPaint()",
                ]
                
                found_errors = [e for e in qt_errors if e in stderr_output]
                
                if found_errors:
                    self.fail(
                        f"Trovati errori Qt durante toggle widget:\n"
                        f"{chr(10).join(found_errors)}\n\n"
                        f"Stderr completo:\n{stderr_output}"
                    )
                
                window.close()
                
            except Exception as e:
                self.fail(f"Errore durante toggle widget: {e}")
    
    def test_no_thread_errors_on_book_mode_setup(self):
        """Test che la configurazione Book Mode non produca errori di thread"""
        from src.gui import MainWindow
        
        stderr_capture = io.StringIO()
        
        with redirect_stderr(stderr_capture):
            try:
                window = MainWindow()
                
                # Attiva Book Mode
                if hasattr(window, 'book_mode_check'):
                    window.book_mode_check.setChecked(True)
                    self.app.processEvents()
                
                # Cambia renderer PDF
                if hasattr(window, 'pdf_renderer_combo'):
                    for i in range(window.pdf_renderer_combo.count()):
                        window.pdf_renderer_combo.setCurrentIndex(i)
                        window.pdf_renderer_combo.currentIndexChanged.emit(i)
                        self.app.processEvents()
                
                stderr_output = stderr_capture.getvalue()
                
                thread_errors = [
                    "Cannot create children for a parent that is in a different thread",
                    "Timers can only be used with threads started with QThread",
                    "QObject::startTimer",
                ]
                
                found_errors = [e for e in thread_errors if e in stderr_output]
                
                if found_errors:
                    self.fail(
                        f"Trovati errori di thread durante setup Book Mode:\n"
                        f"{chr(10).join(found_errors)}\n\n"
                        f"Stderr completo:\n{stderr_output}"
                    )
                
                window.close()
                
            except Exception as e:
                self.fail(f"Errore durante setup Book Mode: {e}")
    
    def test_no_qt_errors_on_multiple_initializations(self):
        """Test che multiple inizializzazioni non producano errori Qt"""
        from src.gui import MainWindow
        
        stderr_capture = io.StringIO()
        
        with redirect_stderr(stderr_capture):
            try:
                # Crea e distruggi finestra multiple volte
                for i in range(3):
                    window = MainWindow()
                    self.app.processEvents()
                    
                    # Attendi che i QTimer completino
                    from PySide6.QtCore import QTimer
                    import time
                    for _ in range(10):
                        self.app.processEvents()
                        time.sleep(0.01)
                    
                    window.close()
                    self.app.processEvents()
                
                stderr_output = stderr_capture.getvalue()
                
                qt_errors = [
                    "QWidget::repaint: Recursive repaint detected",
                    "QBackingStore::endPaint()",
                    "Cannot create children for a parent that is in a different thread",
                    "Timers can only be used with threads started with QThread",
                ]
                
                found_errors = [e for e in qt_errors if e in stderr_output]
                
                if found_errors:
                    self.fail(
                        f"Trovati errori Qt durante multiple inizializzazioni:\n"
                        f"{chr(10).join(found_errors)}\n\n"
                        f"Stderr completo:\n{stderr_output}"
                    )
                
            except Exception as e:
                self.fail(f"Errore durante multiple inizializzazioni: {e}")


if __name__ == '__main__':
    unittest.main()


