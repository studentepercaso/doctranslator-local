# DocTranslator Local

> ⚠️ **Stato del Progetto**: Questo progetto è in **manutenzione passiva**. Il codice è funzionante ma presenta alcune limitazioni note. Vedi la sezione [Limitazioni](#limitazioni-e-problemi-noti) per dettagli.

App desktop per tradurre documenti (PDF, DOCX, PPTX) utilizzando OpenAI API con supporto OCR opzionale e GPT-4 Vision per traduzione immagini.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

## Caratteristiche

- **Traduzione multi-formato**: Supporta PDF, DOCX e PPTX
- **Provider multipli**: OpenAI, DeepSeek e Google Gemini
- **Catena fallback modelli**: gpt-5.2 → gpt-5.1 → gpt-5 → gpt-4o-mini (evita errori 404)
- **GPT-4 Vision**: Traduzione intelligente di testi nelle immagini
- **OCR automatico**: Rilevamento e traduzione di PDF scansionati
- **Gestione immagini flessibile**: Mantieni, traduci o rimuovi immagini
- **Book Mode**: Genera documenti in formato libro con template professionali
  - Template: Libro Semplificato, Dispensa Formativa, Manuale Tecnico
  - Renderer: Playwright (HTML/CSS), LaTeX/Pandoc, ReportLab
  - Generazione automatica domande e approfondimenti
- **Script personalizzati**: Controllo completo sullo stile di traduzione
- **Glossario terminologico**: Regole vincolanti per traduzioni specializzate
- **Checkpoint e recovery**: Riprendi traduzioni interrotte
- **Log dettagliati**: File JSON con statistiche e dettagli completi

## Requisiti di Sistema

### Windows

1. **Python 3.9+**
   ```powershell
   python --version
   ```

2. **Tesseract OCR** (per traduzione immagini)
   - Scarica da: https://github.com/UB-Mannheim/tesseract/wiki
   - Installa e aggiungi al PATH
   - Verifica: `tesseract --version`

3. **Poppler** (per PDF scansionati)
   - Scarica da: https://github.com/oschwartz10612/poppler-windows/releases
   - Estrai e aggiungi `bin` al PATH
   - Verifica: `pdftoppm -h`

4. **Variabili d'ambiente API**
   
   > ⚠️ **IMPORTANTE**: Non condividere mai le tue chiavi API! Non commitarle su GitHub!
   
   ```powershell
   # OpenAI (obbligatorio per provider OpenAI)
   $env:OPENAI_API_KEY = "sk-your-key-here"
   
   # DeepSeek (opzionale, per provider DeepSeek)
   $env:DEEPSEEK_API_KEY = "sk-your-key-here"
   
   # Google Gemini (opzionale, per provider Gemini)
   $env:GEMINI_API_KEY = "your-key-here"
   
   # Modello OpenAI personalizzato (opzionale, default: gpt-4o-mini)
   $env:OPENAI_MODEL = "gpt-4o-mini"
   
   # Modello Gemini personalizzato (opzionale, default: gemini-2.0-flash)
   $env:GEMINI_MODEL = "gemini-2.0-flash"
   
   # Per rendere permanenti (Windows):
   [System.Environment]::SetEnvironmentVariable('OPENAI_API_KEY', 'sk-...', 'User')
   ```

5. **Playwright (opzionale, per Book Mode con renderer Playwright)**
   ```powershell
   pip install playwright
   python -m playwright install chromium
   ```
   **Nota**: Se Chromium non è installato, Book Mode userà automaticamente ReportLab come fallback.

### macOS

```bash
brew install tesseract poppler
export OPENAI_API_KEY="sk-..."
```

### Linux

```bash
sudo apt-get install tesseract-ocr poppler-utils
export OPENAI_API_KEY="sk-..."
```

## Installazione

1. Clona/scarica il progetto
2. Installa dipendenze Python:
   ```bash
   pip install -r requirements.txt
   ```
3. Installa dipendenze esterne (Tesseract OCR e Poppler):
   ```bash
   python setup_dependencies.py
   ```
   Lo script proverà a installare automaticamente usando:
   - Chocolatey (se disponibile)
   - winget (se disponibile)
   - Download manuale (fallback)
   
   **Nota**: Dopo l'installazione, riavvia il terminale per caricare il PATH aggiornato.
4. Avvia l'app:
   ```bash
   python app.py
   ```
   
   Se le dipendenze non sono installate, l'app offrirà di installarle automaticamente all'avvio.

## Utilizzo

1. **Carica file**: Drag & drop o clicca "Seleziona file"
2. **Seleziona lingue**: Sorgente (Auto o specifica) e Destinazione
3. **Formato output**: DOCX, PDF o PPTX
4. **Opzioni**:
   - Traduci testi nelle immagini (OCR)
   - OCR automatico per PDF scansionati
   - Contesto di traduzione (opzionale)
   - Glossario terminologico (una regola per riga: `X = Y`)
5. **Cartella output**: Scegli dove salvare
6. **Avvia traduzione**: Clicca "Avvia"
7. **Monitora progresso**: Barra e log in tempo reale

## Test

### Test Automatici

Esegui la suite completa (94 test):

```bash
python -m unittest discover -s tests -v
```

Oppure gruppi specifici:

```bash
# Test base
python -m unittest tests.test_utils
python -m unittest tests.test_chunking
python -m unittest tests.test_state

# Test Book Mode avanzati
python -m unittest tests.test_book_pipeline_advanced

# Test renderer PDF
python -m unittest tests.test_renderers

# Test qualità codice
python -m unittest tests.test_code_quality
```

### Copertura Test

| Area | Test |
|------|------|
| Sanitizzazione testo | Tuple, frammenti, heading doppi |
| Normalizzazione paragrafi | `\n\n` letterali, preservazione heading/liste |
| Identificazione capitoli | CAPITOLO, CHAPTER, multipli |
| Validazione immagini | Esistenti, mancanti, nessuna |
| Fallback modelli | Catena, override OPENAI_MODEL |
| Conversione Markdown→HTML | Base, tabelle, immagini |
| Post-processing HTML | Box didattici, figure |
| Qualità codice | Import shadowing, thread safety |

### Test Manuale

#### Test 1: DOCX semplice
1. Crea un file `test.docx` con testo italiano
2. Carica in app
3. Sorgente: IT, Destinazione: EN
4. Output: DOCX
5. Verifica che il file tradotto contenga il testo in inglese
6. Controlla il file `test__IT-EN__YYYYMMDD_HHMM_log.json` per statistiche

#### Test 2: PPTX con immagini
1. Crea un file `test.pptx` con slide e testo
2. Carica in app
3. Seleziona "Traduci testi nelle immagini (GPT-4 Vision)"
4. Sorgente: EN, Destinazione: IT
5. Output: PPTX
6. Verifica che testo e immagini siano tradotti

#### Test 3: PDF scansionato
1. Carica un PDF scansionato (immagine)
2. Attiva "Se PDF è scansionato, esegui OCR automatico"
3. Sorgente: Auto, Destinazione: IT
4. Output: PDF
5. Verifica che il PDF contenga testo estratto e tradotto

#### Test 4: Script personalizzato
1. Carica un documento
2. In "Script/Istruzioni personalizzate" inserisci:
   ```
   Traduzione letterale: mantieni ogni parola fedelmente
   ```
3. Avvia traduzione
4. Verifica che la traduzione sia letterale

#### Test 5: Book Mode con Playwright
1. Carica un file DOCX semplice
2. Attiva "Book Mode"
3. Seleziona template (es. "Libro Semplificato")
4. Seleziona renderer "Playwright (HTML/CSS) – Moderno"
5. Avvia traduzione
6. Verifica che nella cartella output siano generati:
   - `book.md` (Markdown)
   - `book.html` (HTML)
   - `book.pdf` (PDF)
   - `book_log.json` (Log)
7. Apri `book.pdf` e verifica che non sia vuoto e abbia formattazione corretta

**Nota**: Se Playwright non è installato, il sistema userà automaticamente ReportLab come fallback.

#### Test 6: Gestione immagini
1. Carica documento con immagini
2. Prova le tre opzioni:
   - Mantieni originali
   - Traduci testi nelle immagini
   - Rimuovi immagini
3. Verifica il risultato in base all'opzione scelta

## Struttura Progetto

```
.
├── app.py                    # Entrypoint
├── requirements.txt
├── README.md
├── DOCUMENTATION.md          # Documentazione tecnica
├── setup_dependencies.py     # Installazione dipendenze
├── templates/                # Template CSS per Book Mode
│   ├── libro_semplificato/
│   ├── dispensa_formativa/
│   └── manuale_tecnico/
├── tests/                    # Test suite (94 test)
│   ├── test_book_pipeline_advanced.py  # Test funzionalità avanzate
│   ├── test_renderers.py     # Test renderer PDF
│   ├── test_code_quality.py  # Test qualità codice
│   └── ...
└── src/
    ├── gui.py               # Interfaccia grafica PySide6
    ├── pipeline.py          # Orchestrazione traduzione
    ├── book_pipeline.py     # Pipeline Book Mode
    ├── openai_client.py     # Client OpenAI/DeepSeek/Gemini
    ├── pandoc_formatter.py  # Formattazione Pandoc/LaTeX
    ├── template_manager.py  # Gestione template
    ├── chunking.py          # Gestione chunk
    ├── state.py             # Checkpoint/state management
    ├── config.py            # Configurazione persistente
    ├── utils.py             # Utility varie
    ├── extractors/          # Estrattori contenuto
    │   ├── pdf_extractor.py
    │   ├── docx_extractor.py
    │   └── pptx_extractor.py
    ├── rebuilders/          # Ricostruttori output
    │   ├── docx_rebuilder.py
    │   ├── pdf_rebuilder.py
    │   └── pptx_rebuilder.py
    ├── renderers/           # Renderer PDF per Book Mode
    │   ├── playwright_pdf.py   # Renderer Playwright (HTML → PDF)
    │   ├── latex_pdf.py        # Renderer LaTeX/Pandoc
    │   └── reportlab_pdf.py    # Renderer ReportLab (fallback)
    └── ocr/                 # OCR e overlay
        ├── tesseract_ocr.py
        └── image_overlay.py
```

## Book Mode

Book Mode genera documenti in formato libro professionale con template CSS e renderer PDF avanzati.

### Attivazione
1. Carica un file DOCX o PDF
2. Attiva "📖 Book Mode"
3. Seleziona template e renderer

### Template Disponibili
| Template | Descrizione |
|----------|-------------|
| Libro Semplificato | Formato A5, margini ampi, ideale per manuali |
| Dispensa Formativa | Formato A4, per materiale didattico |
| Manuale Tecnico | Formato A4, per documentazione tecnica |

### Renderer PDF
| Renderer | Descrizione |
|----------|-------------|
| **Playwright** | HTML/CSS → PDF, supporto immagini, moderno |
| **LaTeX/Pandoc** | Markdown → PDF, richiede Pandoc + XeLaTeX |
| **ReportLab** | Fallback Python puro, sempre disponibile |

### Opzioni Aggiuntive
- **Domande di verifica**: Genera domande a fine capitolo (scelta multipla, aperte, miste)
- **Approfondimenti**: Genera note esplicative e curiosità

### Output
Book Mode genera:
- `book.md` - Markdown formattato
- `book.html` - HTML con CSS template
- `book.pdf` - PDF finale
- `assets/` - Cartella immagini (fig_0001.png, ...)
- `book_log.json` - Log dettagliato

### Troubleshooting Book Mode

**Immagini non visibili nel PDF**
- Verifica che la cartella `assets/` contenga le immagini
- Il sistema valida le immagini prima del rendering

**Errore 404 sul modello**
- Il sistema usa fallback automatico: gpt-5.2 → gpt-5.1 → gpt-5 → gpt-4o-mini
- Imposta `OPENAI_MODEL` per forzare un modello specifico

**PDF bloccato (PermissionError)**
- Chiudi il PDF se è aperto in un altro programma
- Il sistema genera automaticamente un nome alternativo con timestamp

## Documentazione API

### Moduli Principali

#### `pipeline.TranslationPipeline`
Classe principale per orchestrazione traduzione.

**Parametri:**
- `input_file`: Percorso file da tradurre
- `source_lang`: Lingua sorgente ("Auto" o codice lingua)
- `target_lang`: Lingua destinazione
- `output_format`: Formato output ("DOCX", "PDF", "PPTX")
- `output_dir`: Cartella output
- `translate_images`: Se True, traduce immagini con GPT-4 Vision
- `remove_images`: Se True, rimuove immagini
- `auto_ocr`: Se True, OCR automatico per PDF scansionati
- `context`: Contesto opzionale
- `translation_script`: Script personalizzato per traduzione
- `glossary`: Lista regole glossario

**Metodi:**
- `run()`: Esegue la pipeline completa

#### `openai_client.OpenAITranslator`
Client per traduzione tramite OpenAI API.

**Metodi:**
- `translate()`: Traduce testo
- `translate_image()`: Traduce testo in immagine (GPT-4 Vision)
- `build_translation_prompt()`: Costruisce prompt personalizzato

#### `chunking.TextChunker`
Gestisce divisione testo in chunk.

**Metodi:**
- `chunk_text()`: Divide testo in chunk
- `reconstruct_text()`: Ricostruisce testo da chunk
- `estimate_chunks()`: Stima numero chunk necessari

### Formato Log

Il file di log JSON contiene:

```json
{
  "job_info": {
    "input_file": "path/to/input.pdf",
    "source_lang": "IT",
    "target_lang": "EN",
    "output_path": "path/to/output.docx",
    "start_time": "2024-01-01T10:00:00",
    "end_time": "2024-01-01T10:05:00",
    "duration_seconds": 300.5
  },
  "options": {
    "translate_images": false,
    "remove_images": false,
    "auto_ocr": true,
    "has_context": true,
    "has_translation_script": false,
    "glossary_rules_count": 5
  },
  "statistics": {
    "total_chunks": 10,
    "translated_chunks": 8,
    "skipped_chunks": 2,
    "errors": [],
    "images_processed": 0,
    "images_translated": 0,
    "images_removed": 0
  },
  "log_entries": [...],
  "errors": []
}
```

## Note

- I file temporanei vengono salvati in `./temp/` e puliti a fine job
- Lo stato del job viene salvato in `job_state.json` nella cartella output per permettere il ripristino
- I log non contengono testo sensibile, solo step e conteggi
- Il job gira in thread separato per mantenere la GUI reattiva

## Limitazioni e Problemi Noti

### Book Mode
- **LaTeX/XeLaTeX**: Richiede installazione manuale (MiKTeX su Windows)
- **Immagini**: L'estrazione da PDF complessi può fallire; il sistema usa PyMuPDF con fallback
- **Formattazione AI**: L'AI potrebbe restituire Markdown in code blocks; il sistema li rimuove automaticamente ma potrebbe non catturare tutti i casi
- **Domande/Approfondimenti**: La generazione dipende dalla qualità del modello AI

### Generale
- **PDF scansionati**: OCR richiede Tesseract installato e può essere lento
- **Formattazione complessa**: Tabelle, grafici e layout complessi possono essere semplificati
- **Rate limits API**: Documenti molto lunghi possono richiedere tempo per rate limits OpenAI
- **Costi API**: GPT-4 Vision e miglioramento immagini hanno costi elevati

### Provider AI
- **OpenAI**: Supporto completo per tutte le funzionalità
- **Gemini**: Supporto per traduzione, domande, approfondimenti; NO generazione immagini
- **DeepSeek**: Solo traduzione testo; NO funzionalità immagini

## Troubleshooting

**Errore: "OPENAI_API_KEY non trovata"**
- Imposta la variabile d'ambiente come descritto sopra

**Errore: "Tesseract non trovato"**
- Installa Tesseract e aggiungi al PATH

**Errore: "Poppler non trovato"**
- Installa Poppler e aggiungi al PATH

**PDF non viene tradotto**
- Se è scansionato, attiva l'opzione OCR automatico

**Errore 404 modello non trovato**
- Il sistema usa fallback automatico: gpt-4o-mini → gpt-4o → gpt-4-turbo
- Imposta `OPENAI_MODEL=gpt-4o-mini` per forzare un modello specifico

**Errore 400 max_tokens non supportato**
- Già gestito automaticamente: il sistema usa `max_completion_tokens` per modelli recenti

**Book Mode: Immagini non visibili nel PDF**
- Verifica che la cartella `assets/` esista nella directory output
- Il sistema valida le immagini prima del rendering
- Prova a usare Playwright invece di LaTeX come renderer

**Book Mode: HTML contiene `<pre><code>`**
- Indica che l'AI ha restituito Markdown in un code block
- Il sistema lo rimuove automaticamente ma potrebbe non catturare tutti i casi
- Workaround: modifica manualmente `book.md` e rigenera

