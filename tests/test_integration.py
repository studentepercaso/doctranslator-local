"""
Test di integrazione per pipeline completa
"""
import unittest
import tempfile
import shutil
from pathlib import Path
import os


class TestIntegration(unittest.TestCase):
    """Test di integrazione"""
    
    def setUp(self):
        """Setup test"""
        self.temp_dir = tempfile.mkdtemp()
        # Nota: questi test richiedono file reali e API key
        # Possono essere eseguiti solo in ambiente configurato
    
    def tearDown(self):
        """Cleanup"""
        shutil.rmtree(self.temp_dir)
    
    @unittest.skipUnless(
        os.getenv('OPENAI_API_KEY'),
        "Richiede OPENAI_API_KEY"
    )
    def test_pipeline_initialization(self):
        """Test inizializzazione pipeline"""
        from src.pipeline import TranslationPipeline
        
        pipeline = TranslationPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_format="DOCX",
            output_dir=self.temp_dir
        )
        
        self.assertEqual(pipeline.source_lang, "IT")
        self.assertEqual(pipeline.target_lang, "EN")
        self.assertEqual(pipeline.output_format, "DOCX")
    
    def test_extractors_import(self):
        """Test import extractors"""
        from src.extractors import PDFExtractor, DOCXExtractor, PPTXExtractor
        self.assertIsNotNone(PDFExtractor)
        self.assertIsNotNone(DOCXExtractor)
        self.assertIsNotNone(PPTXExtractor)
    
    def test_rebuilders_import(self):
        """Test import rebuilders"""
        from src.rebuilders import DOCXRebuilder, PDFRebuilder, PPTXRebuilder
        self.assertIsNotNone(DOCXRebuilder)
        self.assertIsNotNone(PDFRebuilder)
        self.assertIsNotNone(PPTXRebuilder)


if __name__ == '__main__':
    unittest.main()

