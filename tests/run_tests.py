"""
Script per eseguire tutti i test
"""
import unittest
import sys
from pathlib import Path

# Aggiungi il percorso root al PYTHONPATH
root_path = Path(__file__).parent.parent
sys.path.insert(0, str(root_path))

def run_tests():
    """Esegue tutti i test"""
    # Carica tutti i test
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Aggiungi test da tutti i moduli
    suite.addTests(loader.loadTestsFromName('tests.test_utils'))
    suite.addTests(loader.loadTestsFromName('tests.test_chunking'))
    suite.addTests(loader.loadTestsFromName('tests.test_state'))
    suite.addTests(loader.loadTestsFromName('tests.test_integration'))
    suite.addTests(loader.loadTestsFromName('tests.test_renderers'))
    suite.addTests(loader.loadTestsFromName('tests.test_book_pipeline'))
    suite.addTests(loader.loadTestsFromName('tests.test_configuration_combinations'))
    suite.addTests(loader.loadTestsFromName('tests.test_code_quality'))
    suite.addTests(loader.loadTestsFromName('tests.test_dialog_patterns'))
    suite.addTests(loader.loadTestsFromName('tests.test_qt_thread_safety'))
    suite.addTests(loader.loadTestsFromName('tests.test_gui_combinations'))
    suite.addTests(loader.loadTestsFromName('tests.test_qt_errors'))
    suite.addTests(loader.loadTestsFromName('tests.test_formatting_flow'))
    
    # Esegui test
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Exit code basato sui risultati
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(run_tests())

