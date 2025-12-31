"""
Renderer PDF usando Playwright (HTML/CSS → PDF)
"""
import subprocess
import sys
from pathlib import Path
from typing import Optional, Dict
import tempfile
import os


class PlaywrightPDFRenderer:
    """Genera PDF da HTML usando Playwright Chromium headless"""
    
    @staticmethod
    def check_playwright_available() -> bool:
        """Verifica se Playwright è installato e disponibile"""
        try:
            import playwright
            return True
        except ImportError:
            return False
    
    @staticmethod
    def check_chromium_installed() -> bool:
        """Verifica se Chromium è installato per Playwright"""
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                try:
                    browser = p.chromium.launch(headless=True)
                    browser.close()
                    return True
                except Exception:
                    return False
        except Exception:
            return False
    
    @staticmethod
    def render(
        html_path: str,
        css_path: Optional[str] = None,
        output_path: str = "output.pdf",
        page_size: str = "A4",
        margins: Optional[Dict[str, float]] = None,
        timeout: int = 30000
    ) -> bool:
        """
        Genera PDF da HTML usando Playwright
        
        Args:
            html_path: Percorso file HTML
            css_path: Percorso file CSS (opzionale, può essere inline in HTML)
            output_path: Percorso file PDF output
            page_size: Dimensione pagina (A4, Letter, etc.)
            margins: Dict con margini in cm {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5}
            timeout: Timeout in millisecondi
        
        Returns:
            True se successo, False altrimenti
        
        Raises:
            RuntimeError: Se Playwright o Chromium non sono disponibili
        """
        if not PlaywrightPDFRenderer.check_playwright_available():
            raise RuntimeError(
                "Playwright non è installato. Installa con: pip install playwright && python -m playwright install chromium"
            )
        
        if not PlaywrightPDFRenderer.check_chromium_installed():
            raise RuntimeError(
                "Chromium non è installato per Playwright. Installa con: python -m playwright install chromium"
            )
        
        try:
            from playwright.sync_api import sync_playwright
            
            # Leggi HTML
            html_file = Path(html_path)
            if not html_file.exists():
                raise FileNotFoundError(f"File HTML non trovato: {html_path}")
            
            # Usa il file HTML reale con path assoluto (NON temporaneo)
            # Questo permette ai path relativi (assets/, images/) di funzionare correttamente
            html_file_absolute = html_file.resolve()
            html_file_uri = html_file_absolute.as_uri()  # Converte in file:///path/assoluto
            
            # Log per debug
            print(f"[Playwright] Caricamento HTML da: {html_file_uri}")
            print(f"[Playwright] Directory HTML: {html_file_absolute.parent}")
            
            # Verifica che il CSS sia incluso nell'HTML (dovrebbe essere già inline)
            html_content = html_file.read_text(encoding='utf-8')
            if css_path and Path(css_path).exists():
                css_content = Path(css_path).read_text(encoding='utf-8')
                # Se CSS non è già inline, aggiungilo
                if css_path and '</head>' in html_content and css_content not in html_content:
                    if '<style>' in html_content:
                        html_content = html_content.replace('</style>', f'</style>\n    <style>\n{css_content}\n    </style>', 1)
                    else:
                        html_content = html_content.replace('</head>', f'    <style>\n{css_content}\n    </style>\n</head>')
                    # Salva HTML aggiornato
                    html_file.write_text(html_content, encoding='utf-8')
            
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                
                page.set_viewport_size({"width": 1200, "height": 1600})
                
                # Carica HTML usando file:// con path assoluto (NON set_content)
                # Questo permette ai path relativi di essere risolti correttamente
                page.goto(html_file_uri, wait_until="networkidle", timeout=timeout)
                
                # Attendi che tutte le immagini siano caricate
                page.wait_for_load_state("networkidle")
                
                # Verifica e attendi caricamento immagini
                try:
                    # Conta immagini nella pagina
                    img_count = page.evaluate("() => document.images.length")
                    print(f"[Playwright] Immagini trovate nella pagina: {img_count}")
                    
                    if img_count > 0:
                        # Attendi che tutte le immagini siano caricate
                        page.evaluate("""
                            () => Promise.all(
                                Array.from(document.images).map((img, idx) => {
                                    if (img.complete && img.naturalHeight !== 0) {
                                        return Promise.resolve();
                                    }
                                    return new Promise((resolve, reject) => {
                                        img.onload = () => {
                                            console.log(`Immagine ${idx} caricata:`, img.src.substring(0, 50));
                                            resolve();
                                        };
                                        img.onerror = (e) => {
                                            console.error(`Errore caricamento immagine ${idx}:`, img.src.substring(0, 50));
                                            reject(new Error(`Immagine ${idx} non caricata: ${img.src}`));
                                        };
                                        // Timeout aumentato a 10 secondi
                                        setTimeout(() => reject(new Error(`Timeout caricamento immagine ${idx}`)), 10000);
                                    });
                                })
                            )
                        """)
                        
                        # Verifica che le immagini siano effettivamente caricate
                        loaded_images = page.evaluate("""
                            () => Array.from(document.images).map(img => ({
                                src: img.src.substring(0, 80),
                                complete: img.complete,
                                naturalWidth: img.naturalWidth,
                                naturalHeight: img.naturalHeight
                            }))
                        """)
                        print(f"[Playwright] Stato immagini: {loaded_images[:3]}...")  # Mostra prime 3
                except Exception as e:
                    print(f"[Playwright] Warning durante caricamento immagini: {e}")
                    # Continua comunque
                
                # Attesa aggiuntiva per assicurarsi che tutto sia renderizzato
                page.wait_for_timeout(1000)
                pdf_options = {
                    "path": output_path,
                    "print_background": True,
                    "prefer_css_page_size": True,  # Rispetta @page { size: ... } dal CSS
                }
                
                # Verifica se @page è presente nell'HTML
                has_css_page_rule = '@page' in html_content
                
                if has_css_page_rule:
                    # Il CSS definisce @page, rispettalo completamente
                    # NON passare format né margin - Playwright userà @page dal CSS
                    # prefer_css_page_size=True è già impostato
                    pass
                else:
                    # CSS non ha @page o non è presente, usa parametri espliciti
                    pdf_options["format"] = page_size
                    if margins:
                        # Converti margini da cm a punti (1 cm = 28.35 punti)
                        margin_top = margins.get("top", 2.5) * 28.35
                        margin_right = margins.get("right", 2.5) * 28.35
                        margin_bottom = margins.get("bottom", 2.5) * 28.35
                        margin_left = margins.get("left", 2.5) * 28.35
                        pdf_options["margin"] = {
                            "top": f"{margin_top}px",
                            "right": f"{margin_right}px",
                            "bottom": f"{margin_bottom}px",
                            "left": f"{margin_left}px",
                        }
                
                page.pdf(**pdf_options)
                
                browser.close()
            
            return True
                    
        except Exception as e:
            raise RuntimeError(f"Errore generazione PDF con Playwright: {e}")


