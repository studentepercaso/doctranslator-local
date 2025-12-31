# Documentazione Tecnica DocTranslator Local

## Architettura

### Componenti Principali

1. **GUI (PySide6)**: Interfaccia utente con drag & drop, progress tracking, log in tempo reale
2. **Pipeline**: Orchestrazione del processo di traduzione standard
3. **Book Pipeline**: Pipeline per generazione documenti in formato libro
4. **Extractors**: Estrazione contenuto da PDF/DOCX/PPTX
5. **OpenAI Client**: Gestione chiamate API (OpenAI, DeepSeek, Gemini) con retry e fallback
6. **Chunking**: Divisione intelligente del testo per limiti API
7. **Rebuilders**: Ricostruzione documenti tradotti
8. **Renderers**: Generazione PDF (Playwright, LaTeX, ReportLab)
9. **Template Manager**: Gestione template CSS per Book Mode
10. **Pandoc Formatter**: Formattazione Markdown/LaTeX con Pandoc
11. **OCR**: Supporto Tesseract per PDF scansionati
12. **State Management**: Checkpoint per recovery

## Flusso di Lavoro

```
1. Caricamento File
   ↓
2. Estrazione Contenuto
   ├─ PDF: Rileva se testuale o scansionato
   ├─ DOCX: Estrae testo, tabelle, immagini
   └─ PPTX: Estrae slide, note, immagini
   ↓
3. OCR (se necessario)
   └─ Tesseract per PDF scansionati
   ↓
4. Chunking
   └─ Divide testo in chunk da 5-6k caratteri
   ↓
5. Traduzione
   ├─ Per ogni chunk: chiamata OpenAI API
   ├─ Applica contesto, script, glossario
   └─ Salva checkpoint dopo ogni chunk
   ↓
6. Gestione Immagini (opzionale)
   ├─ Mantieni originali
   ├─ Traduci con GPT-4 Vision
   └─ Rimuovi
   ↓
7. Riassemblaggio
   ├─ Ricostruisce struttura documento
   ├─ Applica traduzioni
   └─ Gestisce immagini
   ↓
8. Generazione Log
   └─ Crea file JSON con statistiche complete
```

## Book Mode Pipeline

### Flusso Book Mode

```
1. Caricamento File (PDF/DOCX)
   ↓
2. Estrazione Contenuto + Immagini
   └─ Immagini salvate in assets/ (fig_0001.png, ...)
   ↓
3. Traduzione Contenuto
   └─ Chunking + API (OpenAI/DeepSeek/Gemini)
   ↓
4. Generazione Contenuti Aggiuntivi (opzionale)
   ├─ Domande di verifica a fine capitolo
   └─ Approfondimenti e note esplicative
   ↓
5. Generazione Markdown
   ├─ Sanitizzazione testo (rimozione tuple, heading doppi)
   ├─ Normalizzazione paragrafi
   └─ Inserimento immagini nelle posizioni corrette
   ↓
6. Validazione Pre-render
   └─ Verifica che tutte le immagini referenziate esistano
   ↓
7. Generazione HTML
   ├─ Conversione Markdown → HTML (con supporto tabelle)
   ├─ Post-processing (box didattici, figure)
   └─ Inclusione CSS template
   ↓
8. Render PDF
   ├─ Playwright: page.goto(file://book.html) + wait immagini
   ├─ LaTeX: Pandoc con --resource-path per assets/
   └─ ReportLab: fallback Python puro
```

### Catena Fallback Modelli OpenAI

Il sistema usa una catena di fallback per evitare errori 404:

```
OPENAI_MODEL (env) → gpt-4o-mini → gpt-4o → gpt-4-turbo
```

Se un modello non è disponibile (404), il sistema prova automaticamente il successivo.

### Gestione Parametri API

Il sistema gestisce automaticamente la differenza tra modelli OpenAI:
- **Modelli recenti** (gpt-4o, gpt-4o-mini, o1-*, chatgpt-*): usano `max_completion_tokens`
- **Modelli precedenti**: usano `max_tokens`

### Pulizia Output AI

L'AI a volte restituisce Markdown wrappato in code blocks:
```markdown
\`\`\`markdown
# Contenuto
\`\`\`
```

Il sistema rimuove automaticamente questi wrapper in 3 punti:
1. Output `structure_text()` OpenAI
2. Output `_generate_with_gemini()`
3. Prima di salvare `book.md` e convertire in HTML

### Sanitizzazione Testo

Il sistema rimuove automaticamente:
- Tuple serializzate: `(0, 'testo')` → `testo`
- Frammenti liste: `)(1,` → eliminato
- Heading doppi: `# ## Titolo` → `## Titolo`

### Validazione Immagini

Prima del rendering PDF:
1. Verifica che `assets/` esista e contenga file
2. Parsa Markdown per trovare riferimenti immagini
3. Verifica che ogni immagine referenziata esista su filesystem
4. Se mancante → errore esplicito (non genera PDF senza immagini)

## Gestione Errori

### Retry Logic
- Max 3 tentativi per chiamata API
- Delay esponenziale tra tentativi
- Gestione rate limits OpenAI

### Checkpoint System
- Salvataggio stato dopo ogni chunk tradotto
- Recovery automatico in caso di crash
- File `job_state.json` nella cartella output

### Error Handling
- Errori transient: retry automatico
- Errori permanenti: log e fallback a testo originale
- Interruzioni utente: cleanup sicuro

## Limitazioni e Considerazioni

### PDF
- PDF scansionati richiedono OCR (Tesseract)
- Ricostruzione PDF può perdere formattazione complessa
- Best-effort per layout complessi

### DOCX
- Immagini embedded possono essere perse nella ricostruzione
- Tabelle complesse possono richiedere verifica manuale
- Formattazione avanzata può essere semplificata

### PPTX
- python-pptx ha limitazioni nella modifica immagini
- Layout complessi possono essere semplificati
- Note vengono tradotte ma posizionamento può variare

### API OpenAI
- Rate limits: gestiti con retry automatico
- Costi: GPT-4 Vision è più costoso di GPT-4o-mini
- Token limits: gestiti con chunking intelligente

## Estensibilità

### Aggiungere Nuovo Formato

1. Crea extractor in `src/extractors/`
2. Crea rebuilder in `src/rebuilders/`
3. Aggiungi supporto in `pipeline.py`
4. Aggiorna GUI con nuovo formato

### Personalizzare Traduzione

- **Contesto**: Per stile generale
- **Script personalizzato**: Per regole specifiche
- **Glossario**: Per terminologia tecnica

## Performance

### Ottimizzazioni
- Chunking intelligente con overlap minimo
- Checkpoint per evitare re-traduzione
- Thread separato per mantenere GUI reattiva
- Lazy loading per immagini grandi

### Metriche Tipiche
- Chunk da 5-6k caratteri: ~2-5 secondi per traduzione
- Immagine con GPT-4 Vision: ~10-20 secondi
- PDF scansionato (10 pagine): ~2-5 minuti con OCR

## Sicurezza

- Chiave API: mai loggata o esposta
- File temporanei: puliti automaticamente
- Log: non contengono testo sensibile completo
- Checkpoint: salvati localmente, non inviati a server

## Troubleshooting Avanzato

### Problema: Traduzione lenta
- Verifica connessione internet
- Controlla rate limits OpenAI
- Riduci dimensione chunk (modifica `chunking.py`)

### Problema: Immagini non tradotte
- Verifica che Tesseract sia installato
- Controlla che GPT-4 Vision sia disponibile
- Verifica log per errori OCR

### Problema: Formattazione persa
- Alcune formattazioni complesse possono essere perse
- Considera conversione a formato più semplice
- Verifica manualmente documenti complessi

## Sviluppo

### Setup Ambiente Sviluppo

```bash
# Clone repository
git clone <repo>

# Installa dipendenze
pip install -r requirements.txt

# Installa dipendenze sviluppo
pip install pytest pytest-cov

# Esegui test
python tests/run_tests.py
```

### Contribuire

1. Fork repository
2. Crea branch feature
3. Aggiungi test per nuove funzionalità
4. Assicurati che tutti i test passino
5. Crea pull request

## Licenza

MIT License - vedi file [LICENSE](LICENSE) per dettagli.

