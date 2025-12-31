"""
Test per gestione stato
"""
import unittest
import tempfile
import shutil
from pathlib import Path
from src.state import JobState


class TestJobState(unittest.TestCase):
    """Test per JobState"""
    
    def setUp(self):
        """Setup test con directory temporanea"""
        self.temp_dir = tempfile.mkdtemp()
        self.state = JobState(self.temp_dir)
    
    def tearDown(self):
        """Cleanup"""
        shutil.rmtree(self.temp_dir)
    
    def test_save_and_load(self):
        """Test salvataggio e caricamento stato"""
        state_data = {
            'current_step': 'test',
            'progress': 50.0
        }
        self.state.save(state_data)
        
        loaded = self.state.load()
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded['current_step'], 'test')
        self.assertEqual(loaded['progress'], 50.0)
    
    def test_save_chunk_result(self):
        """Test salvataggio risultato chunk"""
        self.state.save_chunk_result(0, "Testo tradotto")
        self.state.save_chunk_result(1, "Altro testo")
        
        chunks = self.state.get_translated_chunks()
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0], "Testo tradotto")
        self.assertEqual(chunks[1], "Altro testo")
    
    def test_update_progress(self):
        """Test aggiornamento progresso"""
        self.state.update_progress("Test step", 75.5)
        
        loaded = self.state.load()
        self.assertEqual(loaded['current_step'], "Test step")
        self.assertEqual(loaded['progress'], 75.5)
    
    def test_clear(self):
        """Test pulizia stato"""
        self.state.save({'test': 'data'})
        self.state.clear()
        
        loaded = self.state.load()
        self.assertIsNone(loaded)


if __name__ == '__main__':
    unittest.main()

