"""
Test per renderer PDF
"""
import unittest
import tempfile
import shutil
from pathlib import Path


class TestRenderers(unittest.TestCase):
    """Test per renderer PDF"""
    
    def setUp(self):
        """Setup test"""
        self.temp_dir = tempfile.mkdtemp()
    
    def tearDown(self):
        """Cleanup"""
        shutil.rmtree(self.temp_dir)
    
    def test_playwright_renderer_import(self):
        """Test import Playwright renderer"""
        from src.renderers import PlaywrightPDFRenderer
        self.assertIsNotNone(PlaywrightPDFRenderer)
    
    def test_playwright_check_available(self):
        """Test verifica disponibilità Playwright"""
        from src.renderers import PlaywrightPDFRenderer
        # Non fallisce anche se non installato
        result = PlaywrightPDFRenderer.check_playwright_available()
        self.assertIsInstance(result, bool)
    
    def test_latex_renderer_import(self):
        """Test import LaTeX renderer"""
        from src.renderers import LaTeXPDFRenderer
        self.assertIsNotNone(LaTeXPDFRenderer)
    
    def test_latex_check_available(self):
        """Test verifica disponibilità Pandoc"""
        from src.renderers import LaTeXPDFRenderer
        # Non fallisce anche se non installato
        result = LaTeXPDFRenderer.check_available()
        self.assertIsInstance(result, bool)
    
    def test_reportlab_renderer_import(self):
        """Test import ReportLab renderer"""
        from src.renderers import ReportLabPDFRenderer
        self.assertIsNotNone(ReportLabPDFRenderer)
    
    def test_reportlab_check_available(self):
        """Test verifica disponibilità ReportLab"""
        from src.renderers import ReportLabPDFRenderer
        # ReportLab dovrebbe essere sempre disponibile
        result = ReportLabPDFRenderer.check_available()
        self.assertTrue(result)
    
    def test_renderers_all_import(self):
        """Test import di tutti i renderer"""
        from src.renderers import (
            PlaywrightPDFRenderer,
            LaTeXPDFRenderer,
            ReportLabPDFRenderer
        )
        self.assertIsNotNone(PlaywrightPDFRenderer)
        self.assertIsNotNone(LaTeXPDFRenderer)
        self.assertIsNotNone(ReportLabPDFRenderer)


if __name__ == '__main__':
    unittest.main()


