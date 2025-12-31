# Changelog

Tutte le modifiche significative a questo progetto sono documentate in questo file.

Il formato è basato su [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
e questo progetto aderisce a [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.5.0] - 2024-12-31

### Aggiunto
- **Book Mode**: Generazione documenti in formato libro professionale
  - Template: Libro Semplificato, Dispensa Formativa, Manuale Tecnico
  - Renderer: Playwright (HTML/CSS), LaTeX/Pandoc, ReportLab
  - Generazione automatica domande di verifica e approfondimenti
- **Supporto Gemini**: Google Gemini come provider alternativo
- **Supporto DeepSeek**: DeepSeek come provider alternativo
- **Miglioramento immagini AI**: Livelli light, medium, full
- **Generazione immagini AI**: Creazione automatica immagini per contenuto
- **Traduzione immagini AI**: Traduzione testo nelle immagini
- **Fallback intelligente modelli**: Catena automatica di fallback OpenAI
- **Fallback intelligente renderer**: Playwright → ReportLab se LaTeX non disponibile
- **Validazione immagini pre-render**: Verifica esistenza prima di generare PDF
- **Sanitizzazione testo**: Rimozione automatica tuple, frammenti, heading doppi
- **Pulizia code blocks AI**: Rimozione wrapper ```markdown``` dall'output AI
- **Test suite completa**: 94+ test automatici

### Modificato
- Estrazione immagini PDF migliorata con PyMuPDF
- Conversione automatica formati immagine problematici (WebP, BMP, TIFF) in PNG
- Directory immagini standardizzata: `assets/` invece di `images/`
- Naming immagini deterministico: `fig_0001.png`, `fig_0002.png`, ...
- Parametro API dinamico: `max_tokens` vs `max_completion_tokens` per modelli OpenAI

### Corretto
- Immagini mancanti in PDF Book Mode (tutti i renderer)
- Markdown dentro `<pre><code>` invece di HTML convertito
- Errori 404 per modelli OpenAI non esistenti
- Errori 400 per parametro `max_tokens` non supportato
- Unicode emoji in log che causavano errori su Windows

### Problemi Noti
- Book Mode con LaTeX richiede installazione manuale di XeLaTeX
- Formattazione complessa può essere semplificata durante conversione
- OCR per PDF scansionati può essere lento su documenti lunghi
- Alcune immagini potrebbero non essere estratte correttamente da PDF complessi

## [0.4.0] - 2024-12-15

### Aggiunto
- Script di traduzione personalizzati
- Glossario terminologico con regole vincolanti
- Checkpoint e recovery per traduzioni interrotte
- Log JSON dettagliati con statistiche

### Modificato
- Migliorata gestione chunk con overlap intelligente
- Ottimizzata estrazione immagini da DOCX

## [0.3.0] - 2024-12-01

### Aggiunto
- Supporto GPT-4 Vision per traduzione immagini
- OCR automatico per PDF scansionati
- Supporto PPTX

### Modificato
- Interfaccia GUI rinnovata con PySide6
- Migliorata gestione errori API

## [0.2.0] - 2024-11-15

### Aggiunto
- Supporto PDF
- Supporto DOCX
- Interfaccia grafica base

## [0.1.0] - 2024-11-01

### Aggiunto
- Versione iniziale
- Traduzione testo base con OpenAI API

