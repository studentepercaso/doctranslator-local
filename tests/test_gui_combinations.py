"""
Test per verificare tutte le possibili combinazioni di scelte utente nella GUI
e assicurarsi che non ci siano errori durante l'inizializzazione o l'uso.
"""
import unittest
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Aggiungi il percorso root al PYTHONPATH
root_path = Path(__file__).parent.parent
sys.path.insert(0, str(root_path))


class TestGUICombinations(unittest.TestCase):
    """Test tutte le combinazioni di scelte utente nella GUI"""
    
    def setUp(self):
        """Setup test - crea QApplication se non esiste"""
        from PySide6.QtWidgets import QApplication
        if not QApplication.instance():
            self.app = QApplication(sys.argv)
        else:
            self.app = QApplication.instance()
    
    def test_provider_combinations(self):
        """Test tutte le combinazioni di provider"""
        from src.gui import MainWindow
        
        providers = ["openai", "deepseek", "gemini"]
        
        for provider in providers:
            with self.subTest(provider=provider):
                try:
                    window = MainWindow()
                    
                    # Trova il combo provider e imposta il valore
                    provider_index = -1
                    for i in range(window.provider_combo.count()):
                        if window.provider_combo.itemData(i) == provider:
                            provider_index = i
                            break
                    
                    if provider_index >= 0:
                        window.provider_combo.setCurrentIndex(provider_index)
                        # Simula cambio provider
                        window.provider_combo.currentIndexChanged.emit(provider_index)
                    
                    # Verifica che non ci siano errori
                    self.assertIsNotNone(window)
                    window.close()
                except Exception as e:
                    self.fail(f"Errore con provider {provider}: {e}")
    
    def test_image_options_combinations(self):
        """Test tutte le combinazioni di opzioni immagini"""
        from src.gui import MainWindow
        
        image_options = [
            {"keep": True, "translate": False, "improve": False, "remove": False, "generate": False},
            {"keep": False, "translate": True, "improve": False, "remove": False, "generate": False},
            {"keep": False, "translate": False, "improve": True, "remove": False, "generate": False},
            {"keep": False, "translate": False, "improve": False, "remove": True, "generate": False},
            {"keep": True, "translate": False, "improve": False, "remove": False, "generate": True},
            {"keep": False, "translate": True, "improve": True, "remove": False, "generate": False},
        ]
        
        for i, options in enumerate(image_options):
            with self.subTest(combination=i, options=options):
                try:
                    window = MainWindow()
                    
                    # Imposta opzioni immagini
                    if hasattr(window, 'keep_images_check'):
                        window.keep_images_check.setChecked(options["keep"])
                    if hasattr(window, 'translate_images_check'):
                        window.translate_images_check.setChecked(options["translate"])
                    if hasattr(window, 'improve_images_check'):
                        window.improve_images_check.setChecked(options["improve"])
                    if hasattr(window, 'remove_images_check'):
                        window.remove_images_check.setChecked(options["remove"])
                    if hasattr(window, 'generate_images_check'):
                        window.generate_images_check.setChecked(options["generate"])
                    
                    # Verifica che non ci siano errori
                    self.assertIsNotNone(window)
                    window.close()
                except Exception as e:
                    self.fail(f"Errore con combinazione immagini {i}: {e}")
    
    def test_output_format_combinations(self):
        """Test tutte le combinazioni di formato output"""
        from src.gui import MainWindow
        
        formats = ["PDF", "DOCX", "PPTX"]
        
        for output_format in formats:
            with self.subTest(format=output_format):
                try:
                    window = MainWindow()
                    
                    # Trova il combo formato output e imposta il valore
                    format_index = -1
                    for i in range(window.output_format_combo.count()):
                        if window.output_format_combo.itemText(i).upper() == output_format.upper():
                            format_index = i
                            break
                    
                    if format_index >= 0:
                        window.output_format_combo.setCurrentIndex(format_index)
                        # Simula cambio formato
                        window.output_format_combo.currentIndexChanged.emit(format_index)
                    
                    # Verifica che non ci siano errori
                    self.assertIsNotNone(window)
                    window.close()
                except Exception as e:
                    self.fail(f"Errore con formato {output_format}: {e}")
    
    def test_book_mode_combinations(self):
        """Test Book Mode con tutti i template"""
        from src.gui import MainWindow
        
        templates = ["libro_semplificato", "dispensa_formativa", "manuale_tecnico"]
        renderers = ["playwright", "latex", "reportlab"]
        
        for template in templates:
            for renderer in renderers:
                with self.subTest(template=template, renderer=renderer):
                    try:
                        window = MainWindow()
                        
                        # Attiva Book Mode
                        if hasattr(window, 'book_mode_check'):
                            window.book_mode_check.setChecked(True)
                        
                        # Imposta template se disponibile
                        if hasattr(window, 'template_combo'):
                            template_index = -1
                            for i in range(window.template_combo.count()):
                                if window.template_combo.itemData(i) == template:
                                    template_index = i
                                    break
                            if template_index >= 0:
                                window.template_combo.setCurrentIndex(template_index)
                        
                        # Imposta renderer se disponibile
                        if hasattr(window, 'pdf_renderer_combo'):
                            renderer_index = -1
                            for i in range(window.pdf_renderer_combo.count()):
                                if window.pdf_renderer_combo.itemData(i) == renderer:
                                    renderer_index = i
                                    break
                            if renderer_index >= 0:
                                window.pdf_renderer_combo.setCurrentIndex(renderer_index)
                        
                        # Verifica che non ci siano errori
                        self.assertIsNotNone(window)
                        window.close()
                    except Exception as e:
                        self.fail(f"Errore con Book Mode template={template} renderer={renderer}: {e}")
    
    def test_advanced_options_combinations(self):
        """Test tutte le combinazioni di opzioni avanzate"""
        from src.gui import MainWindow
        
        advanced_options = [
            {"auto_ocr": True, "script": False, "context": False, "questions": False, "insights": False},
            {"auto_ocr": False, "script": True, "context": False, "questions": False, "insights": False},
            {"auto_ocr": False, "script": False, "context": True, "questions": False, "insights": False},
            {"auto_ocr": False, "script": False, "context": False, "questions": True, "insights": False},
            {"auto_ocr": False, "script": False, "context": False, "questions": False, "insights": True},
            {"auto_ocr": True, "script": True, "context": True, "questions": True, "insights": True},
        ]
        
        for i, options in enumerate(advanced_options):
            with self.subTest(combination=i, options=options):
                try:
                    window = MainWindow()
                    
                    # Imposta opzioni avanzate
                    if hasattr(window, 'auto_ocr_check'):
                        window.auto_ocr_check.setChecked(options["auto_ocr"])
                    if hasattr(window, 'script_translation_check'):
                        window.script_translation_check.setChecked(options["script"])
                    if hasattr(window, 'context_checkbox'):
                        window.context_checkbox.setChecked(options["context"])
                    if hasattr(window, 'questions_check'):
                        window.questions_check.setChecked(options["questions"])
                    if hasattr(window, 'insights_check'):
                        window.insights_check.setChecked(options["insights"])
                    
                    # Verifica che non ci siano errori
                    self.assertIsNotNone(window)
                    window.close()
                except Exception as e:
                    self.fail(f"Errore con combinazione opzioni avanzate {i}: {e}")
    
    def test_provider_image_combinations(self):
        """Test combinazioni provider con opzioni immagini"""
        from src.gui import MainWindow
        
        providers = ["openai", "deepseek", "gemini"]
        image_options = [
            {"translate": True, "improve": False, "generate": False},
            {"translate": False, "improve": True, "generate": False},
            {"translate": False, "improve": False, "generate": True},
        ]
        
        for provider in providers:
            for img_opts in image_options:
                with self.subTest(provider=provider, image_options=img_opts):
                    try:
                        window = MainWindow()
                        
                        # Imposta provider
                        provider_index = -1
                        for i in range(window.provider_combo.count()):
                            if window.provider_combo.itemData(i) == provider:
                                provider_index = i
                                break
                        if provider_index >= 0:
                            window.provider_combo.setCurrentIndex(provider_index)
                            window.provider_combo.currentIndexChanged.emit(provider_index)
                        
                        # Imposta opzioni immagini
                        if hasattr(window, 'translate_images_check'):
                            window.translate_images_check.setChecked(img_opts["translate"])
                        if hasattr(window, 'improve_images_check'):
                            window.improve_images_check.setChecked(img_opts["improve"])
                        if hasattr(window, 'generate_images_check'):
                            window.generate_images_check.setChecked(img_opts["generate"])
                        
                        # Verifica che non ci siano errori
                        self.assertIsNotNone(window)
                        window.close()
                    except Exception as e:
                        self.fail(f"Errore con provider={provider} image_options={img_opts}: {e}")
    
    def test_language_combinations(self):
        """Test combinazioni di lingue comuni"""
        from src.gui import MainWindow
        
        languages = ["Italiano", "Inglese", "Francese", "Spagnolo", "Tedesco"]
        
        for source_lang in languages:
            for target_lang in languages:
                with self.subTest(source=source_lang, target=target_lang):
                    try:
                        window = MainWindow()
                        
                        # Imposta lingue se i combo esistono
                        if hasattr(window, 'source_lang_combo'):
                            source_index = -1
                            for i in range(window.source_lang_combo.count()):
                                if source_lang.lower() in window.source_lang_combo.itemText(i).lower():
                                    source_index = i
                                    break
                            if source_index >= 0:
                                window.source_lang_combo.setCurrentIndex(source_index)
                        
                        if hasattr(window, 'target_lang_combo'):
                            target_index = -1
                            for i in range(window.target_lang_combo.count()):
                                if target_lang.lower() in window.target_lang_combo.itemText(i).lower():
                                    target_index = i
                                    break
                            if target_index >= 0:
                                window.target_lang_combo.setCurrentIndex(target_index)
                        
                        # Verifica che non ci siano errori
                        self.assertIsNotNone(window)
                        window.close()
                    except Exception as e:
                        self.fail(f"Errore con lingue source={source_lang} target={target_lang}: {e}")
    
    def test_complete_workflow_simulation(self):
        """Test simulazione workflow completo con diverse combinazioni"""
        from src.gui import MainWindow
        
        test_scenarios = [
            {
                "name": "OpenAI PDF con traduzione immagini",
                "provider": "openai",
                "format": "PDF",
                "translate_images": True,
                "book_mode": False
            },
            {
                "name": "Gemini DOCX Book Mode",
                "provider": "gemini",
                "format": "DOCX",
                "translate_images": False,
                "book_mode": True,
                "template": "libro_semplificato"
            },
            {
                "name": "DeepSeek PPTX semplice",
                "provider": "deepseek",
                "format": "PPTX",
                "translate_images": False,
                "book_mode": False
            },
        ]
        
        for scenario in test_scenarios:
            with self.subTest(scenario=scenario["name"]):
                try:
                    window = MainWindow()
                    
                    # Imposta provider
                    if "provider" in scenario:
                        provider_index = -1
                        for i in range(window.provider_combo.count()):
                            if window.provider_combo.itemData(i) == scenario["provider"]:
                                provider_index = i
                                break
                        if provider_index >= 0:
                            window.provider_combo.setCurrentIndex(provider_index)
                            window.provider_combo.currentIndexChanged.emit(provider_index)
                    
                    # Imposta formato
                    if "format" in scenario:
                        format_index = -1
                        for i in range(window.output_format_combo.count()):
                            if scenario["format"].upper() in window.output_format_combo.itemText(i).upper():
                                format_index = i
                                break
                        if format_index >= 0:
                            window.output_format_combo.setCurrentIndex(format_index)
                            window.output_format_combo.currentIndexChanged.emit(format_index)
                    
                    # Imposta opzioni immagini
                    if "translate_images" in scenario and hasattr(window, 'translate_images_check'):
                        window.translate_images_check.setChecked(scenario["translate_images"])
                    
                    # Imposta Book Mode
                    if "book_mode" in scenario and hasattr(window, 'book_mode_check'):
                        window.book_mode_check.setChecked(scenario["book_mode"])
                        if scenario["book_mode"] and "template" in scenario:
                            template_index = -1
                            if hasattr(window, 'template_combo'):
                                for i in range(window.template_combo.count()):
                                    if window.template_combo.itemData(i) == scenario["template"]:
                                        template_index = i
                                        break
                                if template_index >= 0:
                                    window.template_combo.setCurrentIndex(template_index)
                    
                    # Verifica che non ci siano errori
                    self.assertIsNotNone(window)
                    window.close()
                except Exception as e:
                    self.fail(f"Errore nello scenario {scenario['name']}: {e}")
    
    def test_widget_visibility_toggles(self):
        """Test che tutti i toggle di visibilità widget funzionino correttamente"""
        from src.gui import MainWindow
        
        try:
            window = MainWindow()
            
            # Test toggle Book Mode
            if hasattr(window, 'book_mode_check'):
                window.book_mode_check.setChecked(True)
                window.book_mode_check.setChecked(False)
            
            # Test toggle opzioni avanzate
            if hasattr(window, 'script_translation_check'):
                window.script_translation_check.setChecked(True)
                window.script_translation_check.setChecked(False)
            
            if hasattr(window, 'context_checkbox'):
                window.context_checkbox.setChecked(True)
                window.context_checkbox.setChecked(False)
            
            if hasattr(window, 'questions_check'):
                window.questions_check.setChecked(True)
                window.questions_check.setChecked(False)
            
            if hasattr(window, 'insights_check'):
                window.insights_check.setChecked(True)
                window.insights_check.setChecked(False)
            
            # Verifica che non ci siano errori
            self.assertIsNotNone(window)
            window.close()
        except Exception as e:
            self.fail(f"Errore nei toggle di visibilità: {e}")
    
    def test_provider_switching(self):
        """Test cambio provider rapido (simula utente che cambia idea)"""
        from src.gui import MainWindow
        
        try:
            window = MainWindow()
            
            providers = ["openai", "deepseek", "gemini", "openai"]
            
            for provider in providers:
                provider_index = -1
                for i in range(window.provider_combo.count()):
                    if window.provider_combo.itemData(i) == provider:
                        provider_index = i
                        break
                if provider_index >= 0:
                    window.provider_combo.setCurrentIndex(provider_index)
                    window.provider_combo.currentIndexChanged.emit(provider_index)
            
            # Verifica che non ci siano errori
            self.assertIsNotNone(window)
            window.close()
        except Exception as e:
            self.fail(f"Errore nel cambio provider rapido: {e}")


if __name__ == '__main__':
    unittest.main()


