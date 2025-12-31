"""
Script per eseguire i test di combinazioni di configurazione
"""
import sys
import unittest
from pathlib import Path

# Aggiungi il percorso root al PYTHONPATH
root_path = Path(__file__).parent.parent
sys.path.insert(0, str(root_path))

# Importa il modulo di test
from tests.test_configuration_combinations import TestConfigurationCombinations

if __name__ == '__main__':
    # Crea suite di test
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromTestCase(TestConfigurationCombinations)
    
    # Esegui test
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Exit code
    sys.exit(0 if result.wasSuccessful() else 1)


