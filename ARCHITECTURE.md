# Architettura DocTranslator Local

## Panoramica

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                    GUI                                       │
│                              (src/gui.py)                                    │
│                           PySide6 / Qt Widgets                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                              PIPELINE LAYER                                  │
├─────────────────────────────────┬───────────────────────────────────────────┤
│       TranslationPipeline       │              BookPipeline                  │
│        (src/pipeline.py)        │         (src/book_pipeline.py)             │
│                                 │                                            │
│  • Traduzione standard          │  • Generazione documenti libro             │
│  • Gestione chunk               │  • Template CSS                            │
│  • Checkpoint/recovery          │  • Domande e approfondimenti               │
└─────────────────────────────────┴───────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
┌───────────────────────┐ ┌───────────────────┐ ┌───────────────────────────┐
│      EXTRACTORS       │ │    AI CLIENT      │ │        REBUILDERS         │
│   (src/extractors/)   │ │(src/openai_client)│ │    (src/rebuilders/)      │
├───────────────────────┤ ├───────────────────┤ ├───────────────────────────┤
│ • pdf_extractor.py    │ │ • OpenAI          │ │ • docx_rebuilder.py       │
│ • docx_extractor.py   │ │ • DeepSeek        │ │ • pdf_rebuilder.py        │
│ • pptx_extractor.py   │ │ • Gemini          │ │ • pptx_rebuilder.py       │
│                       │ │                   │ │                           │
│ Estrae: testo,        │ │ • translate()     │ │ Ricostruisce documenti    │
│ immagini, struttura   │ │ • translate_image │ │ con testo tradotto        │
└───────────────────────┘ │ • improve_image   │ └───────────────────────────┘
                          │ • generate_image  │
                          │ • structure_text  │
                          │ • generate_*      │
                          └───────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
┌───────────────────────┐ ┌───────────────────┐ ┌───────────────────────────┐
│      RENDERERS        │ │       OCR         │ │      UTILITIES            │
│   (src/renderers/)    │ │    (src/ocr/)     │ │                           │
├───────────────────────┤ ├───────────────────┤ ├───────────────────────────┤
│ • playwright_pdf.py   │ │ • tesseract_ocr   │ │ • chunking.py             │
│ • latex_pdf.py        │ │ • image_overlay   │ │ • state.py                │
│ • reportlab_pdf.py    │ │                   │ │ • config.py               │
│                       │ │ OCR per PDF       │ │ • utils.py                │
│ Genera PDF da:        │ │ scansionati       │ │ • template_manager.py     │
│ • HTML/CSS            │ │                   │ │ • pandoc_formatter.py     │
│ • Markdown/LaTeX      │ │                   │ │                           │
└───────────────────────┘ └───────────────────┘ └───────────────────────────┘
```

## Flusso Dati - Traduzione Standard

```
┌──────────┐     ┌───────────┐     ┌──────────┐     ┌───────────┐     ┌──────────┐
│  INPUT   │ ──▶ │ EXTRACTOR │ ──▶ │ CHUNKER  │ ──▶ │ TRANSLATOR│ ──▶ │REBUILDER │
│PDF/DOCX/ │     │           │     │          │     │           │     │          │
│  PPTX    │     │Estrae     │     │Divide in │     │Traduce    │     │Ricostr.  │
│          │     │contenuto  │     │chunk     │     │ogni chunk │     │documento │
└──────────┘     └───────────┘     └──────────┘     └───────────┘     └──────────┘
                                                           │
                                                           ▼
                                                    ┌───────────┐
                                                    │CHECKPOINT │
                                                    │           │
                                                    │Salva      │
                                                    │progresso  │
                                                    └───────────┘
```

## Flusso Dati - Book Mode

```
┌──────────┐     ┌───────────┐     ┌───────────┐     ┌───────────┐
│  INPUT   │ ──▶ │ EXTRACTOR │ ──▶ │TRANSLATOR │ ──▶ │ STRUCTURE │
│PDF/DOCX  │     │+ IMAGES   │     │           │     │   TEXT    │
└──────────┘     └───────────┘     └───────────┘     └───────────┘
                       │                                   │
                       ▼                                   ▼
                ┌───────────┐                       ┌───────────┐
                │  assets/  │                       │ SANITIZE  │
                │fig_0001   │                       │& NORMALIZE│
                │fig_0002   │                       └───────────┘
                │   ...     │                              │
                └───────────┘                              ▼
                       │                            ┌───────────┐
                       │                            │ GENERATE  │
                       │                            │Q&A/INSIGHT│
                       │                            └───────────┘
                       │                                   │
                       │                                   ▼
                       │                            ┌───────────┐
                       └──────────────────────────▶ │ MARKDOWN  │
                                                    │ book.md   │
                                                    └───────────┘
                                                           │
                                                           ▼
                                                    ┌───────────┐
                                                    │   HTML    │
                                                    │ book.html │
                                                    │ + CSS     │
                                                    └───────────┘
                                                           │
                                                           ▼
                                                    ┌───────────┐
                                                    │  RENDER   │
                                                    │ book.pdf  │
                                                    └───────────┘
```

## Componenti Chiave

### OpenAI Client (`src/openai_client.py`)

Gestisce tutte le chiamate AI con:
- **Retry logic**: 3 tentativi con delay esponenziale
- **Fallback modelli**: gpt-4o-mini → gpt-4o → gpt-4-turbo
- **Multi-provider**: OpenAI, DeepSeek, Gemini
- **Gestione parametri**: max_tokens vs max_completion_tokens

```python
class OpenAITranslator:
    def translate(text, source_lang, target_lang, ...)
    def translate_image(image, source_lang, target_lang, ...)
    def improve_image(image, improve_level, ...)
    def generate_image(prompt, ...)
    def structure_text(text, target_lang, ...)
    def generate_questions(text, chapter, ...)
    def generate_insights(text, chapter, ...)
```

### Book Pipeline (`src/book_pipeline.py`)

Gestisce la generazione documenti libro:

```python
class BookPipeline:
    def run() → Dict[str, str]  # {markdown, html, pdf}
    
    # Estrazione
    def _extract_content()
    def _extract_images()
    
    # Traduzione
    def _translate_content()
    def _structure_text_with_ai()
    
    # Contenuti aggiuntivi
    def _generate_questions()
    def _generate_insights()
    
    # Generazione output
    def _generate_markdown()
    def _generate_html()
    def _render_pdf()
    
    # Utilities
    def _sanitize_text()
    def _normalize_paragraphs()
    def _clean_markdown_code_blocks()
    def _validate_images_before_render()
```

### Renderers (`src/renderers/`)

Tre opzioni per generare PDF:

| Renderer | Tecnologia | Qualità | Requisiti |
|----------|------------|---------|-----------|
| Playwright | Chromium headless | ⭐⭐⭐ | pip install playwright |
| LaTeX | Pandoc + XeLaTeX | ⭐⭐⭐⭐ | Pandoc + MiKTeX |
| ReportLab | Python puro | ⭐⭐ | Nessuno (sempre disponibile) |

## File di Configurazione

| File | Descrizione |
|------|-------------|
| `requirements.txt` | Dipendenze Python |
| `templates/*/template.css` | Template CSS per Book Mode |
| `job_state.json` | Checkpoint per recovery |
| `*_log.json` | Log dettagliato esecuzione |

## Variabili d'Ambiente

| Variabile | Descrizione | Default |
|-----------|-------------|---------|
| `OPENAI_API_KEY` | Chiave API OpenAI | (obbligatoria) |
| `OPENAI_MODEL` | Modello OpenAI | gpt-4o-mini |
| `DEEPSEEK_API_KEY` | Chiave API DeepSeek | (opzionale) |
| `GEMINI_API_KEY` | Chiave API Gemini | (opzionale) |
| `GEMINI_MODEL` | Modello Gemini | gemini-2.0-flash |

## Test

```
tests/
├── test_book_pipeline_advanced.py  # Test funzionalità Book Mode
├── test_all_user_options.py        # Test combinazioni GUI
├── test_renderers.py               # Test renderer PDF
├── test_code_quality.py            # Test qualità codice
├── test_chunking.py                # Test divisione testo
├── test_state.py                   # Test checkpoint
└── ...
```

Esecuzione:
```bash
python -m unittest discover -s tests -v
```

