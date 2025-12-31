"""
Test per Book Pipeline
"""
import unittest
import tempfile
import shutil
from pathlib import Path
import os


class TestBookPipeline(unittest.TestCase):
    """Test per Book Pipeline"""
    
    def setUp(self):
        """Setup test"""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Cleanup"""
        shutil.rmtree(self.temp_dir)
    
    def test_book_pipeline_import(self):
        """Test import Book Pipeline"""
        from src.book_pipeline import BookPipeline
        self.assertIsNotNone(BookPipeline)
    
    def test_book_pipeline_initialization(self):
        """Test inizializzazione Book Pipeline"""
        from src.book_pipeline import BookPipeline
        
        pipeline = BookPipeline(
            input_file="test.pdf",
            source_lang="IT",
            target_lang="EN",
            output_dir=self.temp_dir,
            template_name="libro_semplificato",
            pdf_renderer="reportlab"
        )
        
        self.assertEqual(pipeline.source_lang, "IT")
        self.assertEqual(pipeline.target_lang, "EN")
        self.assertEqual(pipeline.template_name, "libro_semplificato")
        self.assertEqual(pipeline.pdf_renderer, "reportlab")
    
    def test_config_pdf_renderer(self):
        """Test configurazione renderer PDF"""
        from src.config import Config
        
        config = Config()
        
        # Test set/get
        config.set_pdf_renderer("playwright")
        self.assertEqual(config.get_pdf_renderer(), "playwright")
        
        config.set_pdf_renderer("latex")
        self.assertEqual(config.get_pdf_renderer(), "latex")
        
        config.set_pdf_renderer("reportlab")
        self.assertEqual(config.get_pdf_renderer(), "reportlab")
        
        # Test default
        config.set_pdf_renderer("playwright")
        self.assertEqual(config.get_pdf_renderer(), "playwright")


if __name__ == '__main__':
    unittest.main()


