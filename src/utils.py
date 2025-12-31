"""
Utility functions per DocTranslator Local
"""
import os
import re
from pathlib import Path
from typing import Optional, Tuple
from datetime import datetime


def ensure_temp_dir() -> Path:
    """Crea la cartella temp se non esiste"""
    temp_dir = Path("./temp")
    temp_dir.mkdir(exist_ok=True)
    return temp_dir


def clean_temp_dir():
    """Pulisce la cartella temp"""
    temp_dir = ensure_temp_dir()
    for file in temp_dir.iterdir():
        try:
            if file.is_file():
                file.unlink()
        except Exception:
            pass


def get_file_info(file_path: str) -> dict:
    """Ottiene informazioni su un file"""
    path = Path(file_path)
    if not path.exists():
        return {}
    
    size = path.stat().st_size
    ext = path.suffix.lower()
    
    file_types = {
        '.pdf': 'PDF',
        '.docx': 'DOCX',
        '.pptx': 'PPTX'
    }
    
    return {
        'path': str(path.absolute()),
        'name': path.name,
        'size': size,
        'size_mb': round(size / (1024 * 1024), 2),
        'type': file_types.get(ext, 'Sconosciuto'),
        'extension': ext
    }


def is_supported_file(file_path: str) -> bool:
    """Verifica se il file è supportato"""
    ext = Path(file_path).suffix.lower()
    return ext in ['.pdf', '.docx', '.pptx']


def generate_output_filename(input_path: str, src_lang: str, dst_lang: str, output_format: str) -> str:
    """Genera nome file output: NOMEFILE__SRC-DST__YYYYMMDD_HHMM"""
    input_path_obj = Path(input_path)
    base_name = input_path_obj.stem
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    lang_pair = f"{src_lang}-{dst_lang}"
    
    ext_map = {
        'DOCX': '.docx',
        'PDF': '.pdf',
        'PPTX': '.pptx'
    }
    
    ext = ext_map.get(output_format.upper(), '.docx')
    filename = f"{base_name}__{lang_pair}__{timestamp}{ext}"
    
    # Sanitizza il nome file per rimuovere caratteri non validi
    return sanitize_filename(filename)


def format_size(size_bytes: int) -> str:
    """Formatta dimensione file in formato leggibile"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.2f} MB"


def sanitize_filename(filename: str) -> str:
    """Rimuove caratteri non validi dal nome file"""
    # Rimuovi caratteri non validi per Windows
    invalid_chars = r'[<>:"/\\|?*]'
    sanitized = re.sub(invalid_chars, '_', filename)
    return sanitized


def check_dependencies() -> Tuple[bool, Optional[str]]:
    """Verifica dipendenze esterne (Tesseract, Poppler)"""
    import shutil
    import sys
    
    # Ricarica PATH da registro Windows (solo su Windows)
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment")
            try:
                user_path, _ = winreg.QueryValueEx(key, "Path")
                # Aggiungi user PATH all'inizio del PATH corrente
                if user_path:
                    os.environ['PATH'] = user_path + os.pathsep + os.environ.get('PATH', '')
            except FileNotFoundError:
                pass
            finally:
                winreg.CloseKey(key)
        except Exception:
            pass  # Se fallisce, continua con PATH corrente
    
    missing = []
    
    # Verifica Tesseract
    if not shutil.which('tesseract'):
        missing.append('Tesseract OCR')
    
    # Verifica Poppler (pdftoppm)
    if not shutil.which('pdftoppm'):
        missing.append('Poppler (pdftoppm)')
    
    if missing:
        return False, ', '.join(missing)
    return True, None


def get_setup_script_path() -> str:
    """Restituisce il percorso dello script di setup"""
    import os
    script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(script_dir, 'setup_dependencies.py')


def check_openai_key() -> Tuple[bool, Optional[str]]:
    """Verifica presenza OPENAI_API_KEY"""
    key = os.getenv('OPENAI_API_KEY')
    if not key or not key.strip():
        return False, "OPENAI_API_KEY non trovata nelle variabili d'ambiente"
    return True, None


def check_python_packages() -> Tuple[dict, list]:
    """
    Verifica tutte le dipendenze Python da requirements.txt
    
    Returns:
        Tuple[dict, list]: (packages_installed, packages_missing)
        - packages_installed: dict con nome_package -> versione_installata
        - packages_missing: list di nomi package mancanti
    """
    import importlib.metadata
    import re
    
    # Leggi requirements.txt
    requirements_path = Path(__file__).parent.parent / "requirements.txt"
    if not requirements_path.exists():
        return {}, []
    
    packages_installed = {}
    packages_missing = []
    
    with open(requirements_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            # Salta commenti e righe vuote
            if not line or line.startswith('#'):
                continue
            
            # Estrai nome package (prima di >=, ==, <, >, etc.)
            match = re.match(r'^([a-zA-Z0-9_-]+(?:\[[^\]]+\])?)', line)
            if not match:
                continue
            
            package_name = match.group(1)
            # Rimuovi indici opzionali come [extra]
            package_name = re.sub(r'\[.*?\]', '', package_name)
            
            try:
                # Prova a importare il package
                dist = importlib.metadata.distribution(package_name)
                version = dist.version
                packages_installed[package_name] = version
            except importlib.metadata.PackageNotFoundError:
                packages_missing.append(package_name)
            except Exception:
                # Se fallisce, prova import diretto
                try:
                    __import__(package_name.replace('-', '_'))
                    packages_installed[package_name] = "installed"
                except ImportError:
                    packages_missing.append(package_name)
    
    return packages_installed, packages_missing


def install_python_packages(packages: list = None, upgrade: bool = False) -> Tuple[bool, str]:
    """
    Installa dipendenze Python mancanti
    
    Args:
        packages: Lista di package da installare (None = tutti da requirements.txt)
        upgrade: Se True, aggiorna anche i package già installati
    
    Returns:
        Tuple[bool, str]: (success, message)
    """
    import subprocess
    import sys
    
    requirements_path = Path(__file__).parent.parent / "requirements.txt"
    
    if packages is None:
        # Installa da requirements.txt
        if not requirements_path.exists():
            return False, "requirements.txt non trovato"
        
        cmd = [sys.executable, "-m", "pip", "install"]
        if upgrade:
            cmd.append("--upgrade")
        cmd.append("-r")
        cmd.append(str(requirements_path))
    else:
        # Installa package specifici
        cmd = [sys.executable, "-m", "pip", "install"]
        if upgrade:
            cmd.append("--upgrade")
        cmd.extend(packages)
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600  # 10 minuti timeout
        )
        
        if result.returncode == 0:
            return True, result.stdout
        else:
            return False, result.stderr
    except subprocess.TimeoutExpired:
        return False, "Timeout durante installazione (oltre 10 minuti)"
    except Exception as e:
        return False, str(e)


def check_all_dependencies() -> dict:
    """
    Verifica tutte le dipendenze: Python packages, esterne, opzionali
    
    Returns:
        dict con struttura:
        {
            'python_packages': {
                'installed': {...},
                'missing': [...]
            },
            'external': {
                'tesseract': bool,
                'poppler': bool,
                'pandoc': bool
            },
            'optional': {
                'playwright': bool,
                'chromium': bool
            }
        }
    """
    import shutil
    
    result = {
        'python_packages': {},
        'external': {},
        'optional': {}
    }
    
    # Verifica Python packages
    installed, missing = check_python_packages()
    result['python_packages'] = {
        'installed': installed,
        'missing': missing
    }
    
    # Verifica dipendenze esterne
    tesseract_ok = shutil.which('tesseract') is not None
    poppler_ok = shutil.which('pdftoppm') is not None
    pandoc_ok = shutil.which('pandoc') is not None
    
    result['external'] = {
        'tesseract': tesseract_ok,
        'poppler': poppler_ok,
        'pandoc': pandoc_ok
    }
    
    # Verifica opzionali
    playwright_ok = False
    chromium_ok = False
    
    try:
        import playwright
        playwright_ok = True
        # Verifica Chromium
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                browser.close()
            chromium_ok = True
        except Exception:
            pass
    except ImportError:
        pass
    
    result['optional'] = {
        'playwright': playwright_ok,
        'chromium': chromium_ok
    }
    
    return result


def install_all_dependencies(include_external: bool = False) -> Tuple[bool, str]:
    """
    Installa tutte le dipendenze Python e opzionalmente quelle esterne
    
    Args:
        include_external: Se True, tenta anche installazione dipendenze esterne
    
    Returns:
        Tuple[bool, str]: (success, message)
    """
    messages = []
    
    # 1. Installa Python packages
    success, msg = install_python_packages()
    if success:
        messages.append("✅ Dipendenze Python installate con successo")
    else:
        messages.append(f"❌ Errore installazione Python packages: {msg}")
        return False, "\n".join(messages)
    
    # 2. Installa Playwright e Chromium se mancanti
    deps = check_all_dependencies()
    if not deps['optional']['playwright']:
        import subprocess
        import sys
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "playwright"],
                capture_output=True,
                text=True,
                timeout=300
            )
            if result.returncode == 0:
                messages.append("✅ Playwright installato")
                # Prova a installare Chromium
                try:
                    result = subprocess.run(
                        [sys.executable, "-m", "playwright", "install", "chromium"],
                        capture_output=True,
                        text=True,
                        timeout=600
                    )
                    if result.returncode == 0:
                        messages.append("✅ Chromium installato")
                    else:
                        messages.append("⚠️ Chromium non installato (usa: python -m playwright install chromium)")
                except Exception as e:
                    messages.append(f"⚠️ Errore installazione Chromium: {e}")
            else:
                messages.append("⚠️ Playwright non installato (opzionale)")
        except Exception as e:
            messages.append(f"⚠️ Errore installazione Playwright: {e}")
    
    # 3. Dipendenze esterne (richiedono setup script)
    if include_external:
        deps = check_all_dependencies()
        if not deps['external']['tesseract'] or not deps['external']['poppler']:
            messages.append("⚠️ Per Tesseract e Poppler, usa 'Setup Dipendenze' nella GUI")
    
    return True, "\n".join(messages)
