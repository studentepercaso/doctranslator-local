"""
Test per moduli utility
"""
import unittest
from pathlib import Path
import os
from src.utils import (
    get_file_info, is_supported_file, generate_output_filename,
    format_size, sanitize_filename, check_openai_key, check_dependencies
)


class TestUtils(unittest.TestCase):
    """Test per funzioni utility"""
    
    def test_is_supported_file(self):
        """Test verifica file supportati"""
        self.assertTrue(is_supported_file("test.pdf"))
        self.assertTrue(is_supported_file("test.docx"))
        self.assertTrue(is_supported_file("test.pptx"))
        self.assertFalse(is_supported_file("test.txt"))
        self.assertFalse(is_supported_file("test.doc"))
    
    def test_generate_output_filename(self):
        """Test generazione nome file output"""
        filename = generate_output_filename(
            "documento.pdf",
            "IT",
            "EN",
            "DOCX"
        )
        self.assertIn("documento", filename)
        self.assertIn("IT-EN", filename)
        self.assertTrue(filename.endswith(".docx"))
    
    def test_format_size(self):
        """Test formattazione dimensione file"""
        self.assertEqual(format_size(1024), "1.00 KB")
        self.assertEqual(format_size(1024 * 1024), "1.00 MB")
        self.assertEqual(format_size(500), "500 B")
    
    def test_sanitize_filename(self):
        """Test sanitizzazione nome file"""
        self.assertEqual(sanitize_filename("test<>file.pdf"), "test__file.pdf")
        self.assertEqual(sanitize_filename("normal_file.pdf"), "normal_file.pdf")
    
    def test_check_openai_key(self):
        """Test verifica chiave OpenAI"""
        # Test con chiave presente
        if os.getenv('OPENAI_API_KEY'):
            ok, msg = check_openai_key()
            self.assertTrue(ok)
        else:
            ok, msg = check_openai_key()
            self.assertFalse(ok)


if __name__ == '__main__':
    unittest.main()

