"""
Test per modulo chunking
"""
import unittest
from src.chunking import TextChunker


class TestChunking(unittest.TestCase):
    """Test per chunking del testo"""
    
    def setUp(self):
        """Setup test"""
        self.chunker = TextChunker(chunk_size=100, overlap=20)
    
    def test_chunk_small_text(self):
        """Test chunking testo piccolo"""
        text = "Questo è un testo breve."
        chunks = self.chunker.chunk_text(text)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0][1], text)
    
    def test_chunk_large_text(self):
        """Test chunking testo grande"""
        text = "A" * 500  # 500 caratteri
        chunks = self.chunker.chunk_text(text)
        self.assertGreater(len(chunks), 1)
    
    def test_reconstruct_text(self):
        """Test ricostruzione testo"""
        text = "Primo paragrafo.\n\nSecondo paragrafo.\n\nTerzo paragrafo."
        chunks = self.chunker.chunk_text(text)
        chunk_texts = [chunk[1] for chunk in chunks]
        reconstructed = self.chunker.reconstruct_text(chunk_texts)
        # Il testo ricostruito dovrebbe contenere tutto il contenuto originale
        self.assertIn("Primo", reconstructed)
        self.assertIn("Secondo", reconstructed)
        self.assertIn("Terzo", reconstructed)
    
    def test_estimate_chunks(self):
        """Test stima numero chunk"""
        text = "A" * 1000
        estimate = self.chunker.estimate_chunks(text)
        self.assertGreater(estimate, 0)


if __name__ == '__main__':
    unittest.main()

