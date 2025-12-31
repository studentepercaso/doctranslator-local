"""
Entrypoint principale DocTranslator Local
"""
import sys
import traceback
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt
from src.gui import MainWindow


def exception_hook(exctype, value, tb):
    """Gestisce eccezioni non catturate per evitare chiusura inattesa"""
    error_msg = ''.join(traceback.format_exception(exctype, value, tb))
    print(f"Eccezione non gestita: {error_msg}")
    
    # Mostra messaggio all'utente senza chiudere l'app
    msg = QMessageBox()
    msg.setIcon(QMessageBox.Critical)
    msg.setWindowTitle("Errore")
    msg.setText("Si è verificato un errore imprevisto.\nL'applicazione rimane aperta.")
    msg.setDetailedText(error_msg)
    msg.exec()


def main():
    """Avvia applicazione"""
    # Imposta handler per eccezioni non gestite
    sys.excepthook = exception_hook
    
    try:
        print("Avvio applicazione...")
        app = QApplication(sys.argv)
        app.setApplicationName("DocTranslator Local")
        
        print("Creazione finestra principale...")
        window = MainWindow()
        
        # Centra la finestra sullo schermo
        screen = app.primaryScreen()
        screen_geometry = screen.geometry()
        window_geometry = window.frameGeometry()
        
        # Calcola posizione centrale
        center_point = screen_geometry.center()
        window_geometry.moveCenter(center_point)
        window.move(window_geometry.topLeft())
        
        # Mostra la finestra
        print("Mostrando finestra...")
        window.show()
        window.setWindowState(window.windowState() & ~Qt.WindowMinimized | Qt.WindowActive)
        
        # Porta in primo piano solo se necessario
        if sys.platform == "win32":
            window.raise_()
            window.activateWindow()
            window.setWindowState(Qt.WindowNoState)
            window.showNormal()
        
        print("Applicazione avviata. Finestra dovrebbe essere visibile.")
        sys.exit(app.exec())
    except Exception as e:
        print(f"[ERRORE] Errore durante l'avvio: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

