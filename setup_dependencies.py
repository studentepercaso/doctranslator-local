"""
Script per installazione automatica dipendenze esterne (Tesseract OCR e Poppler)
"""
import os
import sys
import subprocess
import shutil
import urllib.request
import zipfile
import tempfile
from pathlib import Path


def check_command(cmd):
    """Verifica se un comando è disponibile"""
    return shutil.which(cmd) is not None


def install_with_chocolatey():
    """Prova a installare con Chocolatey"""
    if not check_command('choco'):
        return False
    
    print("Trovato Chocolatey, installazione automatica...")
    try:
        # Installa Tesseract
        print("Installazione Tesseract OCR...")
        subprocess.run(['choco', 'install', 'tesseract', '-y'], check=True)
        
        # Installa Poppler
        print("Installazione Poppler...")
        subprocess.run(['choco', 'install', 'poppler', '-y'], check=True)
        
        print("✓ Installazione completata con Chocolatey")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Errore installazione Chocolatey: {e}")
        return False


def install_with_winget():
    """Prova a installare con winget (Windows Package Manager)"""
    if not check_command('winget'):
        return False
    
    print("Trovato winget, installazione automatica...")
    success = True
    
    # Installa Tesseract
    if not check_command('tesseract'):
        try:
            print("Installazione Tesseract OCR...")
            result = subprocess.run(
                ['winget', 'install', '--id', 'UB-Mannheim.TesseractOCR', 
                 '--accept-package-agreements', '--accept-source-agreements'],
                capture_output=True,
                text=True
            )
            # Verifica se installato o già presente
            if result.returncode == 0 or "già installato" in result.stdout or "already installed" in result.stdout.lower():
                print("✓ Tesseract installato o già presente")
                # Potrebbe non essere nel PATH, verifica dopo
            else:
                print(f"⚠ Tesseract: {result.stderr}")
                success = False
        except Exception as e:
            print(f"⚠ Errore installazione Tesseract: {e}")
            success = False
    else:
        print("✓ Tesseract già disponibile")
    
    # Installa Poppler
    if not check_command('pdftoppm'):
        try:
            print("Installazione Poppler...")
            result = subprocess.run(
                ['winget', 'install', '--id', 'poppler.poppler', 
                 '--accept-package-agreements', '--accept-source-agreements'],
                capture_output=True,
                text=True
            )
            if result.returncode == 0 or "già installato" in result.stdout or "already installed" in result.stdout.lower():
                print("✓ Poppler installato o già presente")
            else:
                print(f"⚠ Poppler: {result.stderr}")
                success = False
        except Exception as e:
            print(f"⚠ Errore installazione Poppler: {e}")
            success = False
    else:
        print("✓ Poppler già disponibile")
    
    if success:
        print("\n⚠ Riavvia il terminale per caricare il PATH aggiornato")
        print("   Poi verifica con: tesseract --version e pdftoppm -h")
    
    return success


def download_and_extract_poppler():
    """Scarica e estrae Poppler manualmente"""
    print("\n=== Installazione manuale Poppler ===")
    # SICUREZZA: URL hardcoded da repository GitHub ufficiale - verificare periodicamente per aggiornamenti
    poppler_url = "https://github.com/oschwartz10612/poppler-windows/releases/download/v23.08.0-0/Release-23.08.0-0.zip"
    
    # Cartella di destinazione
    install_dir = Path.home() / "AppData" / "Local" / "poppler"
    install_dir.mkdir(parents=True, exist_ok=True)
    
    bin_dir = install_dir / "Library" / "bin"
    
    if bin_dir.exists() and (bin_dir / "pdftoppm.exe").exists():
        print(f"✓ Poppler già presente in {bin_dir}")
        add_to_path(str(bin_dir))
        return True
    
    print(f"Download Poppler in {install_dir}...")
    # Usa un nome file temporaneo univoco
    temp_file_path = os.path.join(tempfile.gettempdir(), f"poppler_setup_{os.getpid()}.zip")
    
    try:
        print("Scaricamento...")
        urllib.request.urlretrieve(poppler_url, temp_file_path)
        
        print("Estrazione...")
        with zipfile.ZipFile(temp_file_path, 'r') as zip_ref:
            zip_ref.extractall(install_dir)
        
        # Cerca cartella bin dopo estrazione (potrebbe essere in diverse posizioni)
        bin_dir = None
        possible_paths = [
            install_dir / "Library" / "bin",
            install_dir / "bin",
            install_dir / "poppler" / "Library" / "bin",
            install_dir / "poppler" / "bin"
        ]
        
        for path in possible_paths:
            if path.exists() and (path / "pdftoppm.exe").exists():
                bin_dir = path
                break
        
        # Se non trovato, cerca ricorsivamente
        if not bin_dir:
            for root, dirs, files in os.walk(install_dir):
                if "pdftoppm.exe" in files:
                    bin_dir = Path(root)
                    break
        
        if bin_dir:
            add_to_path(str(bin_dir))
            print(f"✓ Poppler installato in {bin_dir}")
            print("⚠ Riavvia il terminale per applicare le modifiche al PATH")
            return True
        else:
            print("✗ Errore: cartella bin non trovata dopo estrazione")
            print(f"   Contenuto estratto in: {install_dir}")
            print("   Cerca manualmente pdftoppm.exe e aggiungi la cartella al PATH")
            return False
    except Exception as e:
        print(f"✗ Errore download Poppler: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Elimina file temporaneo con retry
        if os.path.exists(temp_file_path):
            try:
                import time
                time.sleep(0.5)  # Attendi che il file venga rilasciato
                os.unlink(temp_file_path)
            except PermissionError:
                # Se non riesce, lascia il file (verrà pulito dal sistema)
                print(f"⚠ Impossibile eliminare file temporaneo: {temp_file_path}")
                print("   Verrà eliminato automaticamente dal sistema")
            except Exception:
                pass


def add_to_path(path_to_add):
    """Aggiunge percorso al PATH utente"""
    try:
        current_path = os.environ.get('PATH', '')
        user_path = os.environ.get('Path', '')
        
        # Verifica se già presente
        if path_to_add in current_path or path_to_add in user_path:
            print(f"✓ {path_to_add} già nel PATH")
            return
        
        # Aggiungi al PATH utente
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Environment",
            0,
            winreg.KEY_ALL_ACCESS
        )
        
        try:
            current_value, _ = winreg.QueryValueEx(key, "Path")
            if path_to_add not in current_value:
                new_value = current_value + os.pathsep + path_to_add
                winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, new_value)
                print(f"✓ Aggiunto {path_to_add} al PATH utente")
        except FileNotFoundError:
            winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, path_to_add)
            print(f"✓ Creato PATH utente con {path_to_add}")
        finally:
            winreg.CloseKey(key)
            
    except Exception as e:
        print(f"⚠ Impossibile aggiungere al PATH automaticamente: {e}")
        print(f"   Aggiungi manualmente al PATH: {path_to_add}")


def find_tesseract_in_common_locations():
    """Cerca Tesseract in posizioni comuni su Windows"""
    common_paths = [
        Path("C:/Program Files/Tesseract-OCR/tesseract.exe"),
        Path("C:/Program Files (x86)/Tesseract-OCR/tesseract.exe"),
        Path.home() / "AppData/Local/Programs/Tesseract-OCR/tesseract.exe",
    ]
    for path in common_paths:
        if path.exists():
            return str(path.parent)
    return None


def check_tesseract():
    """Verifica Tesseract"""
    if check_command('tesseract'):
        print("✓ Tesseract OCR trovato nel PATH")
        try:
            result = subprocess.run(['tesseract', '--version'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                version_line = result.stdout.split('\n')[0] if result.stdout else "versione sconosciuta"
                print(f"  {version_line}")
        except:
            pass
        return True
    
    # Prova a trovarlo in posizioni comuni
    tesseract_dir = find_tesseract_in_common_locations()
    if tesseract_dir:
        # Verifica se l'eseguibile esiste
        tesseract_exe = Path(tesseract_dir) / "tesseract.exe"
        if tesseract_exe.exists():
            print(f"✓ Tesseract trovato in {tesseract_dir}")
            add_to_path(tesseract_dir)
            print("  ✓ Aggiunto al PATH utente")
            print("  ⚠ Riavvia il terminale per applicare le modifiche")
            return True
    
    return False


def check_poppler():
    """Verifica Poppler"""
    if check_command('pdftoppm'):
        print("✓ Poppler trovato nel PATH")
        return True
    
    # Verifica se è stato installato manualmente
    poppler_install_dir = Path.home() / "AppData" / "Local" / "poppler"
    if poppler_install_dir.exists():
        # Cerca pdftoppm.exe ricorsivamente
        for root, dirs, files in os.walk(poppler_install_dir):
            if "pdftoppm.exe" in files:
                bin_dir = Path(root)
                print(f"✓ Poppler trovato in {bin_dir}")
                add_to_path(str(bin_dir))
                print("  ✓ Aggiunto al PATH utente")
                print("  ⚠ Riavvia il terminale per applicare le modifiche")
                return True
    
    return False


def main():
    """Funzione principale"""
    print("=" * 60)
    print("Setup Dipendenze DocTranslator Local")
    print("=" * 60)
    print()
    
    # Verifica stato attuale
    tesseract_ok = check_tesseract()
    poppler_ok = check_poppler()
    
    if tesseract_ok and poppler_ok:
        print("\n✓ Tutte le dipendenze sono già installate!")
        return 0
    
    print("\nDipendenze mancanti:")
    if not tesseract_ok:
        print("  - Tesseract OCR")
    if not poppler_ok:
        print("  - Poppler")
    
    print("\nTentativo installazione automatica...\n")
    
    # Prova Chocolatey
    if not tesseract_ok or not poppler_ok:
        if install_with_chocolatey():
            # Verifica dopo installazione
            tesseract_ok = check_tesseract()
            poppler_ok = check_poppler()
            if tesseract_ok and poppler_ok:
                print("\n✓ Tutte le dipendenze installate!")
                return 0
            else:
                print("\n⚠ Riavvia il terminale e verifica con:")
                print("   tesseract --version")
                print("   pdftoppm -h")
    
    # Prova winget
    if not tesseract_ok or not poppler_ok:
        if install_with_winget():
            # Verifica dopo installazione
            tesseract_ok = check_tesseract()
            poppler_ok = check_poppler()
            if tesseract_ok and poppler_ok:
                print("\n✓ Tutte le dipendenze installate!")
                return 0
    
    # Installazione manuale Poppler
    if not poppler_ok:
        if download_and_extract_poppler():
            poppler_ok = True
    
    # Tesseract - fornisci istruzioni
    if not tesseract_ok:
        print("\n" + "=" * 60)
        print("INSTALLAZIONE MANUALE TESSERACT OCR")
        print("=" * 60)
        print("\n1. Scarica Tesseract da:")
        print("   https://github.com/UB-Mannheim/tesseract/wiki")
        print("\n2. Esegui l'installer")
        print("3. Durante l'installazione, seleziona 'Add to PATH'")
        print("4. Installa anche le lingue necessarie (italiano, inglese)")
        print("\nDopo l'installazione, riavvia il terminale.")
    
    print("\n" + "=" * 60)
    print("Verifica finale...")
    print("=" * 60)
    
    tesseract_ok = check_tesseract()
    poppler_ok = check_poppler()
    
    # Verifica se sono disponibili nel PATH corrente
    tesseract_in_path = check_command('tesseract')
    poppler_in_path = check_command('pdftoppm')
    
    if tesseract_ok and poppler_ok:
        if tesseract_in_path and poppler_in_path:
            print("\n" + "=" * 60)
            print("✓ SUCCESSO: Tutte le dipendenze installate e disponibili!")
            print("=" * 60)
            return 0
        else:
            print("\n" + "=" * 60)
            print("✓ SUCCESSO: Dipendenze installate e aggiunte al PATH!")
            print("=" * 60)
            print("\n⚠ IMPORTANTE: RIAVVIA IL TERMINALE per applicare le modifiche al PATH")
            print("\nDopo il riavvio, verifica con:")
            print("   tesseract --version")
            print("   pdftoppm -h")
            print("\nPoi riavvia l'app DocTranslator Local.")
            return 0
    else:
        print("\n" + "=" * 60)
        print("⚠ Alcune dipendenze potrebbero non essere disponibili.")
        print("=" * 60)
        print("\nRiavvia il terminale e riprova lo script.")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nInstallazione annullata.")
        sys.exit(1)

