# Test Suite DocTranslator Local

## Eseguire i Test

### Tutti i test (94 test)
```bash
python -m unittest discover -s tests -v
```

### Test singoli
```bash
# Test base
python -m unittest tests.test_utils
python -m unittest tests.test_chunking
python -m unittest tests.test_state

# Test Book Mode
python -m unittest tests.test_book_pipeline
python -m unittest tests.test_book_pipeline_advanced

# Test renderer
python -m unittest tests.test_renderers

# Test qualità codice
python -m unittest tests.test_code_quality
python -m unittest tests.test_qt_thread_safety
```

### Con verbosità
```bash
python -m unittest tests.test_book_pipeline_advanced -v
```

## Struttura Test

### Test Base
- **test_utils.py**: Funzioni utility (file info, formattazione, ecc.)
- **test_chunking.py**: Divisione testo in chunk
- **test_state.py**: Gestione stato e checkpoint

### Test Book Mode
- **test_book_pipeline.py**: Test base Book Pipeline
- **test_book_pipeline_advanced.py**: Test avanzati (26 test):
  - Sanitizzazione testo (tuple, frammenti, heading doppi)
  - Normalizzazione paragrafi
  - Identificazione capitoli
  - Validazione immagini
  - Fallback modelli OpenAI
  - Conversione Markdown→HTML
  - Post-processing HTML

### Test Renderer
- **test_renderers.py**: Test renderer PDF (Playwright, LaTeX, ReportLab)

### Test Qualità Codice
- **test_code_quality.py**: Import shadowing, duplicati
- **test_qt_thread_safety.py**: Thread safety Qt
- **test_qt_errors.py**: Errori Qt runtime
- **test_dialog_patterns.py**: Pattern dialog corretti

### Test GUI
- **test_gui_combinations.py**: Combinazioni opzioni GUI
- **test_configuration_combinations.py**: Combinazioni configurazione
- **test_formatting_flow.py**: Flusso formattazione

### Test Integrazione
- **test_integration.py**: Test end-to-end (richiedono API key)

## Note

- I test di integrazione richiedono `OPENAI_API_KEY` configurata
- Alcuni test usano file temporanei che vengono puliti automaticamente
- I test non modificano file reali del progetto
- Warning su threading misto sono intenzionali per Book Mode

## Coverage

Per verificare la copertura dei test:

```bash
pip install pytest pytest-cov
pytest tests/ --cov=src --cov-report=html
```

## Esito Atteso

```
Ran 94 tests in ~36s

OK
```
