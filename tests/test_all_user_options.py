"""
Test completo di tutte le opzioni selezionabili dall'utente
Verifica che ogni combinazione di opzioni non causi errori o blocchi
"""
import unittest
import tempfile
import shutil
import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Aggiungi il path del progetto
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestAllProviders(unittest.TestCase):
    """Test tutti i provider disponibili"""
    
    def test_openai_provider_initialization(self):
        """Test inizializzazione provider OpenAI"""
        from src.openai_client import OpenAITranslator
        
        # Mock API key
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test-key'}):
            translator = OpenAITranslator(provider="openai")
            self.assertEqual(translator.provider, "openai")
            self.assertIsNotNone(translator.model)
            # Verifica catena fallback
            self.assertIn(translator.model, ["gpt-5.2", "gpt-5.1", "gpt-5", "gpt-4o-mini"])
    
    def test_deepseek_provider_initialization(self):
        """Test inizializzazione provider DeepSeek"""
        from src.openai_client import OpenAITranslator
        
        with patch.dict(os.environ, {'DEEPSEEK_API_KEY': 'sk-test-key'}):
            translator = OpenAITranslator(provider="deepseek")
            self.assertEqual(translator.provider, "deepseek")
            self.assertEqual(translator.model, "deepseek-chat")
    
    def test_gemini_provider_initialization(self):
        """Test inizializzazione provider Gemini"""
        from src.openai_client import OpenAITranslator
        
        try:
            with patch.dict(os.environ, {'GEMINI_API_KEY': 'test-key'}):
                translator = OpenAITranslator(provider="gemini")
                self.assertEqual(translator.provider, "gemini")
                self.assertEqual(translator.model, "gemini-2.0-flash")
        except ImportError:
            self.skipTest("google-generativeai non installato")
    
    def test_invalid_provider_raises_error(self):
        """Test che provider invalido sollevi errore"""
        from src.openai_client import OpenAITranslator
        
        with self.assertRaises(ValueError):
            OpenAITranslator(provider="invalid_provider")


class TestAllLanguages(unittest.TestCase):
    """Test tutte le combinazioni di lingue"""
    
    LANGUAGES = [
        "IT", "EN", "FR", "DE", "ES", "PT", "RU", "ZH", "JA", "KO", "AR"
    ]
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_all_language_pairs(self):
        """Test che tutte le coppie di lingue siano valide"""
        from src.pipeline import TranslationPipeline
        
        for source in ["IT", "EN", "FR"]:
            for target in ["IT", "EN", "FR"]:
                try:
                    pipeline = TranslationPipeline(
                        input_file="test.pdf",
                        source_lang=source,
                        target_lang=target,
                        output_format="DOCX",
                        output_dir=self.temp_dir
                    )
                    self.assertEqual(pipeline.source_lang, source)
                    self.assertEqual(pipeline.target_lang, target)
                except Exception as e:
                    self.fail(f"Errore con lingue {source}->{target}: {e}")
    
    def test_auto_language_detection(self):
        """Test rilevamento automatico lingua"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="Auto",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir
        )
        self.assertEqual(pipeline.source_lang, "Auto")


class TestAllOutputFormats(unittest.TestCase):
    """Test tutti i formati di output"""
    
    OUTPUT_FORMATS = ["DOCX", "PDF", "PPTX"]
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_all_output_formats(self):
        """Test che tutti i formati di output siano supportati"""
        from src.pipeline import TranslationPipeline
        
        for fmt in self.OUTPUT_FORMATS:
            try:
                pipeline = TranslationPipeline(
                    input_file="test.pdf",
                    source_lang="IT",
                    target_lang="EN",
                    output_format=fmt,
                    output_dir=self.temp_dir
                )
                self.assertEqual(pipeline.output_format, fmt)
            except Exception as e:
                self.fail(f"Errore con formato {fmt}: {e}")


class TestAllImageOptions(unittest.TestCase):
    """Test tutte le opzioni immagini"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_keep_images(self):
        """Test opzione mantieni immagini"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            translate_images=False,
            remove_images=False
        )
        self.assertFalse(pipeline.translate_images)
        self.assertFalse(pipeline.remove_images)
    
    def test_translate_images(self):
        """Test opzione traduci immagini"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            translate_images=True,
            remove_images=False
        )
        self.assertTrue(pipeline.translate_images)
        self.assertFalse(pipeline.remove_images)
    
    def test_remove_images(self):
        """Test opzione rimuovi immagini"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            translate_images=False,
            remove_images=True
        )
        self.assertFalse(pipeline.translate_images)
        self.assertTrue(pipeline.remove_images)
    
    def test_improve_images(self):
        """Test opzione migliora immagini"""
        from src.pipeline import TranslationPipeline
        
        for level in ["light", "medium", "aggressive"]:
            pipeline = TranslationPipeline(
                input_file="test.pdf",
                source_lang="IT",
                target_lang="EN",
                output_format="DOCX",
                output_dir=self.temp_dir,
                improve_images=True,
                improve_level=level
            )
            self.assertTrue(pipeline.improve_images)
            self.assertEqual(pipeline.improve_level, level)
    
    def test_generate_images(self):
        """Test opzione genera immagini"""
        from src.pipeline import TranslationPipeline
        
        for mode in ["per_chapter", "per_section", "per_page"]:
            pipeline = TranslationPipeline(
                input_file="test.pdf",
                source_lang="IT",
                target_lang="EN",
                output_format="DOCX",
                output_dir=self.temp_dir,
                generate_images=True,
                generate_mode=mode
            )
            self.assertTrue(pipeline.generate_images)
            self.assertEqual(pipeline.generate_mode, mode)


class TestBookModeOptions(unittest.TestCase):
    """Test tutte le opzioni Book Mode"""
    
    TEMPLATES = ["libro_semplificato", "dispensa_formativa", "manuale_tecnico"]
    RENDERERS = ["playwright", "latex", "reportlab"]
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_all_templates(self):
        """Test tutti i template disponibili"""
        from src.book_pipeline import BookPipeline
        
        for template in self.TEMPLATES:
            try:
                pipeline = BookPipeline(
                    input_file="test.pdf",
                    source_lang="IT",
                    target_lang="EN",
                    output_dir=self.temp_dir,
                    template_name=template,
                    pdf_renderer="reportlab"
                )
                self.assertEqual(pipeline.template_name, template)
            except Exception as e:
                self.fail(f"Errore con template {template}: {e}")
    
    def test_all_renderers(self):
        """Test tutti i renderer disponibili"""
        from src.book_pipeline import BookPipeline
        
        for renderer in self.RENDERERS:
            try:
                pipeline = BookPipeline(
                    input_file="test.pdf",
                    source_lang="IT",
                    target_lang="EN",
                    output_dir=self.temp_dir,
                    template_name="libro_semplificato",
                    pdf_renderer=renderer
                )
                self.assertEqual(pipeline.pdf_renderer, renderer)
            except Exception as e:
                self.fail(f"Errore con renderer {renderer}: {e}")
    
    def test_renderer_availability(self):
        """Test verifica disponibilita' renderer"""
        from src.renderers import PlaywrightPDFRenderer, LaTeXPDFRenderer, ReportLabPDFRenderer
        
        # Playwright
        playwright_available = PlaywrightPDFRenderer.check_playwright_available()
        self.assertIsInstance(playwright_available, bool)
        
        # LaTeX/Pandoc
        latex_available = LaTeXPDFRenderer.check_available()
        self.assertIsInstance(latex_available, bool)
        
        # ReportLab (sempre disponibile)
        reportlab_available = ReportLabPDFRenderer.check_available()
        self.assertTrue(reportlab_available)
    
    def test_questions_options(self):
        """Test opzioni domande di verifica"""
        from src.book_pipeline import BookPipeline
        
        question_types = ["multiple_choice", "open_ended", "mixed", "comprehensive"]
        
        for q_type in question_types:
            pipeline = BookPipeline(
                input_file="test.pdf",
                source_lang="IT",
                target_lang="EN",
                output_dir=self.temp_dir,
                template_name="libro_semplificato",
                pdf_renderer="reportlab",
                add_questions=True,
                questions_type=q_type
            )
            self.assertTrue(pipeline.add_questions)
            self.assertEqual(pipeline.questions_type, q_type)
    
    def test_insights_options(self):
        """Test opzioni approfondimenti"""
        from src.book_pipeline import BookPipeline
        
        insight_types = ["brief", "detailed", "comprehensive"]
        
        for i_type in insight_types:
            pipeline = BookPipeline(
                input_file="test.pdf",
                source_lang="IT",
                target_lang="EN",
                output_dir=self.temp_dir,
                template_name="libro_semplificato",
                pdf_renderer="reportlab",
                add_insights=True,
                insights_type=i_type
            )
            self.assertTrue(pipeline.add_insights)
            self.assertEqual(pipeline.insights_type, i_type)


class TestAdvancedOptions(unittest.TestCase):
    """Test opzioni avanzate"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_auto_ocr_option(self):
        """Test opzione OCR automatico"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            auto_ocr=True
        )
        self.assertTrue(pipeline.auto_ocr)
    
    def test_context_option(self):
        """Test opzione contesto"""
        from src.pipeline import TranslationPipeline
        
        context = "Documento tecnico sul settore veterinario"
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            context=context
        )
        self.assertEqual(pipeline.context, context)
    
    def test_translation_script_option(self):
        """Test opzione script personalizzato"""
        from src.pipeline import TranslationPipeline
        
        script = "Traduci in modo formale. Mantieni termini tecnici in inglese."
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            translation_script=script
        )
        self.assertEqual(pipeline.translation_script, script)
    
    def test_glossary_option(self):
        """Test opzione glossario"""
        from src.pipeline import TranslationPipeline
        
        glossary = ["dog = cane", "cat = gatto", "veterinary = veterinario"]
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            glossary=glossary
        )
        self.assertEqual(pipeline.glossary, glossary)
    
    def test_custom_filename_option(self):
        """Test opzione nome file personalizzato"""
        from src.pipeline import TranslationPipeline
        
        custom_name = "documento_tradotto_finale"
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir,
            custom_filename=custom_name
        )
        self.assertEqual(pipeline.custom_filename, custom_name)


class TestTemplateManager(unittest.TestCase):
    """Test gestione template"""
    
    def test_all_templates_exist(self):
        """Test che tutti i template esistano"""
        from src.template_manager import TemplateManager
        
        templates = TemplateManager.get_available_templates()
        self.assertGreater(len(templates), 0)
        
        for template_name in templates:
            config = TemplateManager.get_template(template_name)
            self.assertIsNotNone(config)
            self.assertIn('name', config)
    
    def test_template_css_files_exist(self):
        """Test che i file CSS dei template esistano"""
        templates_dir = Path(__file__).parent.parent / "templates"
        
        expected_templates = ["libro_semplificato", "dispensa_formativa", "manuale_tecnico"]
        
        for template in expected_templates:
            css_path = templates_dir / template / "template.css"
            self.assertTrue(css_path.exists(), f"CSS mancante per {template}")


class TestExtractors(unittest.TestCase):
    """Test estrattori documenti"""
    
    def test_pdf_extractor_import(self):
        """Test import PDFExtractor"""
        from src.extractors import PDFExtractor
        self.assertIsNotNone(PDFExtractor)
    
    def test_docx_extractor_import(self):
        """Test import DOCXExtractor"""
        from src.extractors import DOCXExtractor
        self.assertIsNotNone(DOCXExtractor)
    
    def test_pptx_extractor_import(self):
        """Test import PPTXExtractor"""
        from src.extractors import PPTXExtractor
        self.assertIsNotNone(PPTXExtractor)


class TestRebuilders(unittest.TestCase):
    """Test ricostruttori documenti"""
    
    def test_docx_rebuilder_import(self):
        """Test import DOCXRebuilder"""
        from src.rebuilders import DOCXRebuilder
        self.assertIsNotNone(DOCXRebuilder)
    
    def test_pdf_rebuilder_import(self):
        """Test import PDFRebuilder"""
        from src.rebuilders import PDFRebuilder
        self.assertIsNotNone(PDFRebuilder)
    
    def test_pptx_rebuilder_import(self):
        """Test import PPTXRebuilder"""
        from src.rebuilders import PPTXRebuilder
        self.assertIsNotNone(PPTXRebuilder)


class TestConfigPersistence(unittest.TestCase):
    """Test persistenza configurazione"""
    
    def test_config_save_load_api_key(self):
        """Test salvataggio/caricamento API key"""
        from src.config import Config
        
        config = Config()
        
        # Test OpenAI
        config.set_api_key("test-openai-key", "openai")
        self.assertEqual(config.get_api_key("openai"), "test-openai-key")
        
        # Test DeepSeek
        config.set_api_key("test-deepseek-key", "deepseek")
        self.assertEqual(config.get_api_key("deepseek"), "test-deepseek-key")
        
        # Test Gemini
        config.set_api_key("test-gemini-key", "gemini")
        self.assertEqual(config.get_api_key("gemini"), "test-gemini-key")
    
    def test_config_save_load_pdf_renderer(self):
        """Test salvataggio/caricamento renderer PDF"""
        from src.config import Config
        
        config = Config()
        
        for renderer in ["playwright", "latex", "reportlab"]:
            config.set_pdf_renderer(renderer)
            self.assertEqual(config.get_pdf_renderer(), renderer)


class TestPromptBuilding(unittest.TestCase):
    """Test costruzione prompt"""
    
    def test_prompt_with_context(self):
        """Test prompt con contesto"""
        from src.openai_client import OpenAITranslator
        
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test'}):
            translator = OpenAITranslator(provider="openai")
            
            prompt = translator.build_translation_prompt(
                text="Testo di esempio",
                source_lang="IT",
                target_lang="EN",
                context="Documento medico"
            )
            
            self.assertIn("medico", prompt.lower())
    
    def test_prompt_with_script(self):
        """Test prompt con script personalizzato"""
        from src.openai_client import OpenAITranslator
        
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test'}):
            translator = OpenAITranslator(provider="openai")
            
            prompt = translator.build_translation_prompt(
                text="Testo di esempio",
                source_lang="IT",
                target_lang="EN",
                translation_script="Traduci in modo formale"
            )
            
            self.assertIn("formale", prompt.lower())
    
    def test_prompt_with_glossary(self):
        """Test prompt con glossario"""
        from src.openai_client import OpenAITranslator
        
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'sk-test'}):
            translator = OpenAITranslator(provider="openai")
            
            prompt = translator.build_translation_prompt(
                text="Il cane corre",
                source_lang="IT",
                target_lang="EN",
                glossary=["cane = dog"]
            )
            
            self.assertIn("cane", prompt)
            self.assertIn("dog", prompt)


class TestSanitization(unittest.TestCase):
    """Test sanitizzazione input"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        from src.book_pipeline import BookPipeline
        self.pipeline = BookPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_dir=self.temp_dir,
            template_name="libro_semplificato",
            pdf_renderer="reportlab"
        )
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_sanitize_malformed_input(self):
        """Test sanitizzazione input malformato"""
        malformed_inputs = [
            "(0, 'CAPITOLO 1')",
            ")(1, testo",
            "# ## Titolo doppio",
            "[0, 'lista']",
            "Testo normale con (parentesi) legittime"
        ]
        
        for text in malformed_inputs:
            try:
                result = self.pipeline._sanitize_text(text)
                self.assertIsInstance(result, str)
                # Non deve contenere tuple serializzate
                if "(0," in text or "[0," in text:
                    self.assertNotIn("(0,", result)
                    self.assertNotIn("[0,", result)
            except Exception as e:
                self.fail(f"Errore sanitizzazione '{text}': {e}")


class TestCombinedOptions(unittest.TestCase):
    """Test combinazioni complesse di opzioni"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_full_options_pipeline(self):
        """Test pipeline con tutte le opzioni attive"""
        from src.pipeline import TranslationPipeline
        
        try:
            pipeline = TranslationPipeline(
                input_file="test.docx",
                source_lang="IT",
                target_lang="EN",
                output_format="DOCX",
                output_dir=self.temp_dir,
                custom_filename="test_output",
                translate_images=True,
                remove_images=False,
                improve_images=False,
                auto_ocr=True,
                context="Documento didattico",
                translation_script="Traduci in modo chiaro e semplice",
                glossary=["termine1 = term1", "termine2 = term2"],
                add_questions=True,
                questions_type="comprehensive",
                add_insights=True,
                insights_type="detailed"
            )
            
            # Verifica tutte le opzioni
            self.assertEqual(pipeline.source_lang, "IT")
            self.assertEqual(pipeline.target_lang, "EN")
            self.assertEqual(pipeline.output_format, "DOCX")
            self.assertEqual(pipeline.custom_filename, "test_output")
            self.assertTrue(pipeline.translate_images)
            self.assertTrue(pipeline.auto_ocr)
            self.assertIsNotNone(pipeline.context)
            self.assertIsNotNone(pipeline.translation_script)
            self.assertEqual(len(pipeline.glossary), 2)
            
        except Exception as e:
            self.fail(f"Errore con opzioni complete: {e}")
    
    def test_full_options_book_pipeline(self):
        """Test Book Pipeline con tutte le opzioni attive"""
        from src.book_pipeline import BookPipeline
        
        try:
            pipeline = BookPipeline(
                input_file="test.docx",
                source_lang="IT",
                target_lang="EN",
                output_dir=self.temp_dir,
                template_name="dispensa_formativa",
                pdf_renderer="reportlab",
                translate_images=True,
                remove_images=False,
                auto_ocr=True,
                context="Materiale didattico veterinario",
                translation_script="Semplifica il linguaggio",
                add_questions=True,
                questions_type="mixed",
                add_insights=True,
                insights_type="comprehensive"
            )
            
            # Verifica tutte le opzioni
            self.assertEqual(pipeline.template_name, "dispensa_formativa")
            self.assertEqual(pipeline.pdf_renderer, "reportlab")
            self.assertTrue(pipeline.translate_images)
            self.assertTrue(pipeline.auto_ocr)
            self.assertTrue(pipeline.add_questions)
            self.assertTrue(pipeline.add_insights)
            
        except Exception as e:
            self.fail(f"Errore Book Pipeline con opzioni complete: {e}")


class TestErrorHandling(unittest.TestCase):
    """Test gestione errori"""
    
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        shutil.rmtree(self.temp_dir)
    
    def test_missing_input_file(self):
        """Test file input mancante"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="file_che_non_esiste.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir
        )
        
        # La pipeline dovrebbe essere creata, l'errore arriva al run()
        self.assertEqual(pipeline.input_file, "file_che_non_esiste.pdf")
    
    def test_invalid_output_dir(self):
        """Test directory output invalida"""
        from src.pipeline import TranslationPipeline
        
        # Directory che non esiste ma verra' creata
        non_existent_dir = os.path.join(self.temp_dir, "nuova_cartella")
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=non_existent_dir
        )
        
        self.assertEqual(str(pipeline.output_dir), non_existent_dir)


if __name__ == '__main__':
    unittest.main(verbosity=2)

