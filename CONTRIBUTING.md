# Contributing to DocTranslator Local

Grazie per l'interesse nel contribuire a DocTranslator Local! Questo documento fornisce linee guida per contribuire al progetto.

## Stato del Progetto

⚠️ **Nota**: Questo progetto è attualmente in stato di **manutenzione passiva**. Le pull request saranno revisionate ma potrebbe passare del tempo prima di una risposta.

## Come Contribuire

### Segnalare Bug

1. Verifica che il bug non sia già stato segnalato nelle [Issues](../../issues)
2. Crea una nuova issue con:
   - Descrizione chiara del problema
   - Passi per riprodurlo
   - Comportamento atteso vs comportamento reale
   - Log dell'errore (se disponibile)
   - Versione Python e sistema operativo

### Proporre Funzionalità

1. Apri una issue di tipo "Feature Request"
2. Descrivi la funzionalità e il caso d'uso
3. Spiega perché sarebbe utile

### Pull Request

1. Fork del repository
2. Crea un branch per la tua modifica:
   ```bash
   git checkout -b feature/nome-feature
   ```
3. Implementa le modifiche seguendo le convenzioni del progetto
4. Aggiungi test per le nuove funzionalità
5. Verifica che tutti i test passino:
   ```bash
   python -m unittest discover -s tests -v
   ```
6. Commit con messaggio descrittivo:
   ```bash
   git commit -m "feat: descrizione della feature"
   ```
7. Push e crea Pull Request

## Convenzioni Codice

### Python
- Segui PEP 8
- Usa type hints dove possibile
- Documenta funzioni con docstring
- Nomi variabili/funzioni in inglese

### Commit Messages
Segui [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` nuova funzionalità
- `fix:` correzione bug
- `docs:` documentazione
- `refactor:` refactoring senza cambi funzionali
- `test:` aggiunta/modifica test
- `chore:` manutenzione

### Struttura File

```
src/
├── extractors/     # Estrazione contenuto da documenti
├── rebuilders/     # Ricostruzione documenti
├── renderers/      # Generazione PDF
├── ocr/            # OCR e gestione immagini
└── *.py            # Moduli principali

tests/              # Test automatici
templates/          # Template CSS per Book Mode
```

## Setup Ambiente Sviluppo

```bash
# Clone
git clone <repo>
cd doctranslator-local

# Virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
venv\Scripts\activate     # Windows

# Dipendenze
pip install -r requirements.txt
pip install pytest pytest-cov

# Dipendenze esterne
python setup_dependencies.py

# Variabili ambiente
export OPENAI_API_KEY="sk-..."
```

## Test

### Eseguire Test

```bash
# Tutti i test
python -m unittest discover -s tests -v

# Test specifici
python -m unittest tests.test_book_pipeline_advanced

# Con coverage
pytest tests/ --cov=src --cov-report=html
```

### Scrivere Test

- Aggiungi test in `tests/`
- Usa `unittest` o `pytest`
- Mocka le chiamate API esterne
- Testa sia casi positivi che negativi

## Licenza

Contribuendo a questo progetto, accetti che i tuoi contributi siano licenziati sotto la stessa licenza del progetto (MIT).

