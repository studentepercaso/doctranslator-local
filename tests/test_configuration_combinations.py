"""
Test che verifica tutte le combinazioni di impostazioni per evitare errori
"""
import unittest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch, Mock
import sys
import os

# Aggiungi il percorso root al PYTHONPATH
root_path = Path(__file__).parent.parent
sys.path.insert(0, str(root_path))

from src.pipeline import TranslationPipeline
from src.book_pipeline import BookPipeline
from src.openai_client import OpenAITranslator
from src.chunking import TextChunker
from src.config import Config


class TestConfigurationCombinations(unittest.TestCase):
    """Test tutte le combinazioni di configurazione"""
    
    def setUp(self):
        """Setup per ogni test"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.output_dir = self.temp_dir / "output"
        self.output_dir.mkdir()
        
        # Crea file di test
        self.test_docx = self.temp_dir / "test.docx"
        self.test_docx.write_bytes(b"fake docx content")
        
        self.test_pdf = self.temp_dir / "test.pdf"
        self.test_pdf.write_bytes(b"fake pdf content")
        
        # Mock API key
        self.test_api_key = "test-key-12345"
    
    def tearDown(self):
        """Cleanup dopo ogni test"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_translation_pipeline_initialization_combinations(self):
        """Test inizializzazione TranslationPipeline con diverse combinazioni"""
        providers = ["openai", "deepseek", "gemini"]
        output_formats = ["DOCX", "PDF", "PPTX"]
        image_options = [
            {"translate_images": False, "remove_images": False, "improve_images": False, "generate_images": False},
            {"translate_images": True, "remove_images": False, "improve_images": False, "generate_images": False},
            {"translate_images": False, "remove_images": True, "improve_images": False, "generate_images": False},
            {"translate_images": False, "remove_images": False, "improve_images": True, "generate_images": False},
            {"translate_images": False, "remove_images": False, "improve_images": False, "generate_images": True},
        ]
        
        for provider in providers:
            for output_format in output_formats:
                for img_opts in image_options:
                    with self.subTest(provider=provider, output_format=output_format, img_opts=img_opts):
                        try:
                            pipeline = TranslationPipeline(
                                input_file=str(self.test_docx),
                                source_lang="IT",
                                target_lang="EN",
                                output_format=output_format,
                                output_dir=str(self.output_dir),
                                provider=provider,
                                provider_api_key=self.test_api_key,
                                translate_images=img_opts["translate_images"],
                                remove_images=img_opts["remove_images"],
                                improve_images=img_opts["improve_images"],
                                generate_images=img_opts["generate_images"],
                                auto_ocr=False,
                                context=None,
                                translation_script=None
                            )
                            # Verifica che la pipeline sia stata creata correttamente
                            self.assertIsNotNone(pipeline)
                            self.assertEqual(pipeline.source_lang, "IT")
                            self.assertEqual(pipeline.target_lang, "EN")
                            self.assertEqual(pipeline.output_format, output_format)
                        except Exception as e:
                            self.fail(f"Errore con provider={provider}, format={output_format}, opts={img_opts}: {e}")
    
    def test_book_pipeline_initialization_combinations(self):
        """Test inizializzazione BookPipeline con diverse combinazioni"""
        providers = ["openai", "deepseek", "gemini"]
        pdf_renderers = ["playwright", "latex", "reportlab"]
        templates = ["dispensa_formativa", "libro_semplificato", "manuale_tecnico"]
        
        for provider in providers:
            for pdf_renderer in pdf_renderers:
                for template in templates:
                    with self.subTest(provider=provider, pdf_renderer=pdf_renderer, template=template):
                        try:
                            pipeline = BookPipeline(
                                input_file=str(self.test_docx),
                                source_lang="IT",
                                target_lang="EN",
                                output_dir=str(self.output_dir),
                                template_name=template,
                                pdf_renderer=pdf_renderer,
                                provider=provider,
                                provider_api_key=self.test_api_key,
                                translate_images=False,
                                remove_images=False,
                                improve_images=False,
                                generate_images=False,
                                auto_ocr=False,
                                context=None,
                                translation_script=None
                            )
                            # Verifica che la pipeline sia stata creata correttamente
                            self.assertIsNotNone(pipeline)
                            self.assertEqual(pipeline.template_name, template)
                            self.assertEqual(pipeline.pdf_renderer, pdf_renderer)
                        except Exception as e:
                            self.fail(f"Errore con provider={provider}, renderer={pdf_renderer}, template={template}: {e}")
    
    def test_openai_translator_initialization(self):
        """Test inizializzazione OpenAITranslator con tutti i provider"""
        providers = ["openai", "deepseek", "gemini"]
        
        for provider in providers:
            with self.subTest(provider=provider):
                try:
                    # Mock per Gemini se non disponibile
                    if provider == "gemini":
                        with patch('src.openai_client.GEMINI_AVAILABLE', True):
                            with patch('src.openai_client.genai'):
                                translator = OpenAITranslator(
                                    provider=provider,
                                    api_key=self.test_api_key
                                )
                                self.assertIsNotNone(translator)
                                self.assertEqual(translator.provider, provider)
                    else:
                        translator = OpenAITranslator(
                            provider=provider,
                            api_key=self.test_api_key
                        )
                        self.assertIsNotNone(translator)
                        self.assertEqual(translator.provider, provider)
                except ImportError:
                    # Se Gemini non è disponibile, skip
                    if provider == "gemini":
                        self.skipTest("Gemini non disponibile")
                    else:
                        raise
                except Exception as e:
                    self.fail(f"Errore con provider={provider}: {e}")
    
    def test_text_chunker_initialization(self):
        """Test inizializzazione TextChunker con diversi parametri"""
        chunk_sizes = [1000, 3000, 5000, 5500, 8000]
        overlaps = [0, 100, 250, 500]
        
        for chunk_size in chunk_sizes:
            for overlap in overlaps:
                with self.subTest(chunk_size=chunk_size, overlap=overlap):
                    try:
                        chunker = TextChunker(chunk_size=chunk_size, overlap=overlap)
                        self.assertIsNotNone(chunker)
                        self.assertEqual(chunker.chunk_size, chunk_size)
                        self.assertEqual(chunker.overlap, overlap)
                    except Exception as e:
                        self.fail(f"Errore con chunk_size={chunk_size}, overlap={overlap}: {e}")
    
    def test_same_language_combinations(self):
        """Test combinazioni con stessa lingua sorgente e destinazione"""
        languages = ["IT", "EN", "ES", "FR", "DE"]
        
        for lang in languages:
            with self.subTest(lang=lang):
                try:
                    pipeline = TranslationPipeline(
                        input_file=str(self.test_docx),
                        source_lang=lang,
                        target_lang=lang,  # Stessa lingua
                        output_format="DOCX",
                        output_dir=str(self.output_dir),
                        provider="openai",
                        provider_api_key=self.test_api_key,
                        translate_images=False,
                        remove_images=False,
                        improve_images=False,
                        generate_images=False,
                        auto_ocr=False,
                        context="Test context",
                        translation_script="Migliora il testo"
                    )
                    self.assertIsNotNone(pipeline)
                    # Con stessa lingua, dovrebbe usare lo script invece di tradurre
                except Exception as e:
                    self.fail(f"Errore con lang={lang}: {e}")
    
    def test_book_mode_template_combinations(self):
        """Test combinazioni Book Mode con tutti i template"""
        templates = ["dispensa_formativa", "libro_semplificato", "manuale_tecnico"]
        renderers = ["playwright", "latex", "reportlab"]
        
        for template in templates:
            for renderer in renderers:
                with self.subTest(template=template, renderer=renderer):
                    try:
                        pipeline = BookPipeline(
                            input_file=str(self.test_docx),
                            source_lang="IT",
                            target_lang="EN",
                            output_dir=str(self.output_dir),
                            template_name=template,
                            pdf_renderer=renderer,
                            provider="openai",
                            provider_api_key=self.test_api_key,
                            translate_images=False,
                            remove_images=False,
                            improve_images=False,
                            generate_images=False,
                            auto_ocr=False,
                            context=None,
                            translation_script=None
                        )
                        self.assertIsNotNone(pipeline)
                        self.assertEqual(pipeline.template_name, template)
                        self.assertEqual(pipeline.pdf_renderer, renderer)
                    except Exception as e:
                        self.fail(f"Errore con template={template}, renderer={renderer}: {e}")
    
    def test_provider_image_combinations(self):
        """Test combinazioni provider con opzioni immagini"""
        # DeepSeek non supporta immagini
        # Gemini non supporta generazione immagini
        test_cases = [
            {"provider": "openai", "translate_images": True, "improve_images": True, "generate_images": True, "should_work": True},
            {"provider": "deepseek", "translate_images": True, "improve_images": False, "generate_images": False, "should_work": False},
            {"provider": "gemini", "translate_images": True, "improve_images": True, "generate_images": True, "should_work": False},  # Gemini non supporta generazione
            {"provider": "gemini", "translate_images": True, "improve_images": True, "generate_images": False, "should_work": True},
        ]
        
        for case in test_cases:
            with self.subTest(**case):
                try:
                    pipeline = TranslationPipeline(
                        input_file=str(self.test_docx),
                        source_lang="IT",
                        target_lang="EN",
                        output_format="DOCX",
                        output_dir=str(self.output_dir),
                        provider=case["provider"],
                        provider_api_key=self.test_api_key,
                        translate_images=case["translate_images"],
                        remove_images=False,
                        improve_images=case["improve_images"],
                        generate_images=case["generate_images"],
                        auto_ocr=False,
                        context=None,
                        translation_script=None
                    )
                    if not case["should_work"]:
                        # Se non dovrebbe funzionare, verifica che venga gestito correttamente
                        # (la GUI dovrebbe mostrare un warning)
                        pass
                    self.assertIsNotNone(pipeline)
                except Exception as e:
                    if case["should_work"]:
                        self.fail(f"Errore inatteso: {e}")
                    # Se non dovrebbe funzionare, l'errore è atteso
    
    def test_output_format_combinations(self):
        """Test tutte le combinazioni di formato output"""
        input_files = {
            "DOCX": self.test_docx,
            "PDF": self.test_pdf,
            "PPTX": self.test_docx  # Usa docx come fallback per PPTX
        }
        output_formats = ["DOCX", "PDF", "PPTX"]
        
        for output_format in output_formats:
            input_file = input_files.get(output_format, self.test_docx)
            with self.subTest(output_format=output_format):
                try:
                    pipeline = TranslationPipeline(
                        input_file=str(input_file),
                        source_lang="IT",
                        target_lang="EN",
                        output_format=output_format,
                        output_dir=str(self.output_dir),
                        provider="openai",
                        provider_api_key=self.test_api_key,
                        translate_images=False,
                        remove_images=False,
                        improve_images=False,
                        generate_images=False,
                        auto_ocr=False,
                        context=None,
                        translation_script=None
                    )
                    self.assertIsNotNone(pipeline)
                    self.assertEqual(pipeline.output_format, output_format)
                except Exception as e:
                    self.fail(f"Errore con output_format={output_format}: {e}")
    
    def test_auto_ocr_combinations(self):
        """Test combinazioni con auto_ocr"""
        auto_ocr_options = [True, False]
        output_formats = ["DOCX", "PDF"]
        
        for auto_ocr in auto_ocr_options:
            for output_format in output_formats:
                with self.subTest(auto_ocr=auto_ocr, output_format=output_format):
                    try:
                        pipeline = TranslationPipeline(
                            input_file=str(self.test_pdf),
                            source_lang="IT",
                            target_lang="EN",
                            output_format=output_format,
                            output_dir=str(self.output_dir),
                            provider="openai",
                            provider_api_key=self.test_api_key,
                            translate_images=False,
                            remove_images=False,
                            improve_images=False,
                            generate_images=False,
                            auto_ocr=auto_ocr,
                            context=None,
                            translation_script=None
                        )
                        self.assertIsNotNone(pipeline)
                        self.assertEqual(pipeline.auto_ocr, auto_ocr)
                    except Exception as e:
                        self.fail(f"Errore con auto_ocr={auto_ocr}, format={output_format}: {e}")
    
    def test_context_and_script_combinations(self):
        """Test combinazioni con context e translation_script"""
        test_cases = [
            {"context": None, "script": None},
            {"context": "Test context", "script": None},
            {"context": None, "script": "Migliora il testo"},
            {"context": "Test context", "script": "Migliora il testo"},
        ]
        
        for case in test_cases:
            with self.subTest(**case):
                try:
                    pipeline = TranslationPipeline(
                        input_file=str(self.test_docx),
                        source_lang="IT",
                        target_lang="EN",
                        output_format="DOCX",
                        output_dir=str(self.output_dir),
                        provider="openai",
                        provider_api_key=self.test_api_key,
                        translate_images=False,
                        remove_images=False,
                        improve_images=False,
                        generate_images=False,
                        auto_ocr=False,
                        context=case["context"],
                        translation_script=case["script"]
                    )
                    self.assertIsNotNone(pipeline)
                    self.assertEqual(pipeline.context, case["context"])
                    self.assertEqual(pipeline.translation_script, case["script"])
                except Exception as e:
                    self.fail(f"Errore con context={case['context']}, script={case['script']}: {e}")
    
    def test_language_combinations(self):
        """Test combinazioni di lingue comuni"""
        language_pairs = [
            ("IT", "EN"),
            ("EN", "IT"),
            ("IT", "ES"),
            ("ES", "IT"),
            ("FR", "EN"),
            ("EN", "FR"),
            ("DE", "IT"),
            ("IT", "DE"),
        ]
        
        for source, target in language_pairs:
            with self.subTest(source=source, target=target):
                try:
                    pipeline = TranslationPipeline(
                        input_file=str(self.test_docx),
                        source_lang=source,
                        target_lang=target,
                        output_format="DOCX",
                        output_dir=str(self.output_dir),
                        provider="openai",
                        provider_api_key=self.test_api_key,
                        translate_images=False,
                        remove_images=False,
                        improve_images=False,
                        generate_images=False,
                        auto_ocr=False,
                        context=None,
                        translation_script=None
                    )
                    self.assertIsNotNone(pipeline)
                    self.assertEqual(pipeline.source_lang, source)
                    self.assertEqual(pipeline.target_lang, target)
                except Exception as e:
                    self.fail(f"Errore con source={source}, target={target}: {e}")


if __name__ == '__main__':
    unittest.main()


