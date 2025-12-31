"""
Client OpenAI con retry e gestione errori
"""
import os
import time
import base64
from typing import Optional, Dict, List
from PIL import Image
import io
import requests
from openai import OpenAI
from openai import RateLimitError, APIError

# Import condizionale per Gemini
import warnings
GEMINI_AVAILABLE = False
try:
    # Sopprimi FutureWarning per google.generativeai deprecato
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning)
        import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False


class OpenAITranslator:
    """Client per traduzione tramite OpenAI API o DeepSeek API"""
    
    def __init__(self, provider: str = "openai", api_key: Optional[str] = None):
        """
        Inizializza il client per il provider specificato
        
        Args:
            provider: "openai", "deepseek" o "gemini"
            api_key: Chiave API (opzionale, altrimenti usa variabile d'ambiente)
        """
        self.provider = provider.lower()
        
        # Determina chiave API
        if api_key:
            self.api_key = api_key
        elif self.provider == "openai":
            self.api_key = os.getenv('OPENAI_API_KEY')
            if not self.api_key:
                raise ValueError("OPENAI_API_KEY non trovata nelle variabili d'ambiente")
        elif self.provider == "deepseek":
            self.api_key = os.getenv('DEEPSEEK_API_KEY')
            if not self.api_key:
                raise ValueError("DEEPSEEK_API_KEY non trovata nelle variabili d'ambiente")
        elif self.provider == "gemini":
            self.api_key = os.getenv('GEMINI_API_KEY')
            if not self.api_key:
                raise ValueError("GEMINI_API_KEY non trovata nelle variabili d'ambiente")
        else:
            raise ValueError(f"Provider non supportato: {provider}")
        
        # Configura client in base al provider
        if self.provider == "openai":
            self.client = OpenAI(api_key=self.api_key)
            # Modello configurabile via variabile d'ambiente
            # Default: gpt-4o-mini (veloce, economico, supporta visione)
            env_model = os.getenv("OPENAI_MODEL")
            if env_model:
                self.model = env_model
            else:
                # Usa gpt-4o-mini come default sicuro
                self.model = "gpt-4o-mini"
            # Vision: usa lo stesso modello
            self.vision_model = self.model
            self.base_url = None  # Usa default OpenAI
        elif self.provider == "deepseek":
            self.client = OpenAI(
                api_key=self.api_key,
                base_url="https://api.deepseek.com"
            )
            # Usa DeepSeek 3.2 (ultimo modello disponibile)
            self.model = "deepseek-chat"  # Modello standard DeepSeek (versione 3.2)
            self.vision_model = "deepseek-chat"  # DeepSeek non ha modello vision separato
            self.base_url = "https://api.deepseek.com"
        elif self.provider == "gemini":
            if not GEMINI_AVAILABLE:
                raise ImportError("google-generativeai non installato. Installa con: pip install google-generativeai")
            genai.configure(api_key=self.api_key)
            # Modello Gemini configurabile via variabile d'ambiente
            # Default: gemini-2.0-flash (veloce e moderno)
            self.model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            self.vision_model = os.getenv("GEMINI_VISION_MODEL", self.model)
            self.client = None  # Gemini usa genai direttamente
            self.base_url = None
        
        self.max_retries = 3
        self.retry_delay = 2
    
    def _get_max_tokens_param(self, max_tokens: int) -> dict:
        """
        Restituisce il parametro corretto per max tokens in base al modello.
        Alcuni modelli (o1, o3) richiedono 'max_completion_tokens' invece di 'max_tokens'.
        """
        # Modelli che richiedono max_completion_tokens
        new_param_models = ['o1', 'o1-mini', 'o1-preview', 'o3', 'o3-mini']
        
        if self.provider == "openai" and any(m in self.model.lower() for m in new_param_models):
            return {"max_completion_tokens": max_tokens}
        else:
            return {"max_tokens": max_tokens}
    
    def build_translation_prompt(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: Optional[str] = None,
        translation_script: Optional[str] = None,
        glossary: Optional[List[str]] = None,
        log_callback: Optional[callable] = None
    ) -> str:
        """Costruisce il prompt per la traduzione o rielaborazione"""
        
        # Se le lingue sono uguali, non tradurre ma applicare solo lo script
        if source_lang == target_lang:
            prompt = """Sei un esperto nella rielaborazione e miglioramento di testi. 
Il testo fornito è già nella lingua corretta, quindi NON devi tradurlo.
Applica le istruzioni personalizzate fornite per rielaborare, migliorare o modificare il testo secondo le specifiche richieste.

REGOLE STRETTE:
- NON tradurre il testo (è già nella lingua corretta)
- Applica le istruzioni personalizzate fornite
- Mantieni numerazione, elenchi puntati, unità di misura
- Mantieni nomi propri, marchi, codici invariati (a meno che le istruzioni non dicano diversamente)
- Mantieni la struttura e formattazione del testo
- Migliora, rielabora o modifica secondo le istruzioni

IMPORTANTE - PRESERVAZIONE FORMATTAZIONE:
Il documento originale può contenere formattazione (grassetto, corsivo, sottolineato, titoli, liste, ecc.).
Quando rielabori, DEVI preservare questa formattazione usando marcatori Markdown standard:

1. **Grassetto (Bold)**: Usa **testo** per parti in grassetto
2. *Corsivo (Italic)**: Usa *testo* per parti in corsivo
3. __Sottolineato (Underline)__: Usa __testo__ per parti sottolineate
4. `Codice/Monospazio`: Usa `testo` per codice, comandi, nomi file
5. # Titoli: Usa # per titoli principali, ## per sottotitoli, ### per sottosottotitoli
6. Liste: Mantieni elenchi puntati (-) e numerati (1.)
7. Paragrafi: Mantieni righe vuote tra paragrafi

La tua rielaborazione DEVE preservare la formattazione originale usando questi marcatori Markdown.

"""
            
            # Aggiungi contesto se presente
            if context and context.strip():
                prompt += f"CONTESTO/STILE: {context.strip()}\n\n"
            
            # Aggiungi script/istruzioni personalizzate (obbligatorio quando le lingue sono uguali)
            if translation_script and translation_script.strip():
                prompt += "ISTRUZIONI PERSONALIZZATE (seguile rigorosamente):\n"
                prompt += f"{translation_script.strip()}\n\n"
            else:
                # Se non c'è script, applica miglioramenti generici
                prompt += "ISTRUZIONI: Migliora la chiarezza, la leggibilità e la struttura del testo mantenendo il significato originale.\n\n"
            
            # Aggiungi glossario se presente
            if glossary and len(glossary) > 0:
                prompt += "GLOSSARIO VINCOLANTE (applica queste regole):\n"
                for rule in glossary:
                    if rule.strip():
                        prompt += f"- {rule.strip()}\n"
                prompt += "\n"
            
            prompt += f"TESTO DA RIELABORARE:\n{text}\n\n"
            prompt += f"TESTO RIELABORATO:"
            
            # Log per verifica flusso
            if log_callback:
                log_callback(f"[VERIFICA FLUSSO] Prompt rielaborazione costruito: {len(prompt)} caratteri, include istruzioni formattazione: {'PRESERVAZIONE FORMATTAZIONE' in prompt}")
            
            return prompt
        
        # Rilevamento automatico lingua se Auto
        lang_instruction = ""
        if source_lang.upper() == "AUTO":
            lang_instruction = "Rileva automaticamente la lingua sorgente del testo."
        else:
            lang_instruction = f"La lingua sorgente è: {source_lang}"
        
        # Base prompt per traduzione
        prompt = f"""Sei un traduttore professionale. {lang_instruction}
Traduci il seguente testo in {target_lang}.

REGOLE STRETTE:
- Traduci FEDELMENTE, NON riassumere
- Mantieni numerazione, elenchi puntati, unità di misura
- Mantieni nomi propri, marchi, codici invariati
- Mantieni la struttura e formattazione del testo
- Se il testo è già nella lingua target, restituiscilo invariato

IMPORTANTE - PRESERVAZIONE FORMATTAZIONE:
Il documento originale può contenere formattazione (grassetto, corsivo, sottolineato, titoli, liste, ecc.).
Quando traduci, DEVI preservare questa formattazione usando marcatori Markdown standard:

1. **Grassetto (Bold)**: Usa **testo** per parti che dovrebbero essere in grassetto
   - Titoli importanti, termini chiave, enfasi forte
   - Esempio: "Questo è importante" → "**Questo è importante**"

2. *Corsivo (Italic)**: Usa *testo* per parti che dovrebbero essere in corsivo
   - Enfasi leggera, termini tecnici, citazioni
   - Esempio: "termine tecnico" → "*termine tecnico*"

3. __Sottolineato (Underline)__: Usa __testo__ per parti sottolineate
   - Link, riferimenti, termini da evidenziare
   - Esempio: "riferimento importante" → "__riferimento importante__"

4. `Codice/Monospazio`: Usa `testo` per codice, comandi, nomi file
   - Codice, comandi, nomi file, variabili
   - Esempio: "file.txt" → "`file.txt`"

5. # Titoli: Usa # per titoli principali, ## per sottotitoli, ### per sottosottotitoli
   - Mantieni la gerarchia dei titoli originale
   - Esempio: "Titolo Principale" → "# Titolo Principale"

6. Liste: Mantieni elenchi puntati (-) e numerati (1.)
   - Preserva la struttura delle liste
   - Mantieni indentazione e annidamento

7. Paragrafi: Mantieni righe vuote tra paragrafi
   - Preserva la struttura paragrafica originale

REGOLE PER RICONOSCERE LA FORMATTAZIONE:
- Se una parola o frase è scritta in MAIUSCOLO, potrebbe essere un titolo o enfasi → usa **grassetto**
- Se una parola è tra virgolette o parentesi, potrebbe essere un termine tecnico → usa *corsivo*
- Se ci sono numeri o simboli all'inizio di righe, sono liste → mantieni la struttura
- Se ci sono righe vuote, sono separatori di paragrafo → mantienile
- Se una parola è ripetuta o enfatizzata, probabilmente è in grassetto → usa **grassetto**

La tua traduzione DEVE preservare la formattazione originale usando questi marcatori Markdown.
Se non sei sicuro della formattazione, mantieni comunque la struttura e usa grassetto per enfasi.

"""
        
        # Aggiungi contesto se presente
        if context and context.strip():
            prompt += f"CONTESTO/STILE: {context.strip()}\n\n"
        
        # Aggiungi script/istruzioni personalizzate se presente (ha priorità sulle regole base)
        if translation_script and translation_script.strip():
            prompt += "ISTRUZIONI PERSONALIZZATE PER LA TRADUZIONE (seguile rigorosamente):\n"
            prompt += f"{translation_script.strip()}\n\n"
            prompt += "Queste istruzioni hanno PRIORITÀ sulle regole standard sopra.\n\n"
        
        # Aggiungi glossario se presente
        if glossary and len(glossary) > 0:
            prompt += "GLOSSARIO VINCOLANTE (applica queste regole):\n"
            for rule in glossary:
                if rule.strip():
                    prompt += f"- {rule.strip()}\n"
            prompt += "\n"
        
        prompt += f"TESTO DA TRADURRE:\n{text}\n\n"
        prompt += f"TRADUZIONE IN {target_lang}:"
        
        # Log per verifica flusso
        if log_callback:
            log_callback(f"[VERIFICA FLUSSO] Prompt costruito: {len(prompt)} caratteri, include istruzioni formattazione: {'PRESERVAZIONE FORMATTAZIONE' in prompt}")
        
        return prompt
    
    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: Optional[str] = None,
        translation_script: Optional[str] = None,
        glossary: Optional[List[str]] = None,
        retry_callback: Optional[callable] = None
    ) -> str:
        """
        Traduce un chunk di testo
        
        Args:
            text: Testo da tradurre
            source_lang: Lingua sorgente (o "AUTO")
            target_lang: Lingua destinazione
            context: Contesto opzionale
            translation_script: Script/istruzioni personalizzate per la traduzione
            glossary: Lista di regole glossario
            retry_callback: Callback chiamato ad ogni retry
        
        Returns:
            Testo tradotto
        """
        # Log verifica flusso: costruzione prompt
        if retry_callback:
            retry_callback(f"[VERIFICA FLUSSO] Costruzione prompt traduzione (lunghezza testo: {len(text)} caratteri)")
        
        prompt = self.build_translation_prompt(text, source_lang, target_lang, context, translation_script, glossary, log_callback=retry_callback)
        
        # Log verifica flusso: prompt costruito
        if retry_callback:
            retry_callback(f"[VERIFICA FLUSSO] Prompt costruito, invio richiesta API a {self.provider}...")
        
        # Gestione Gemini
        if self.provider == "gemini":
            if retry_callback:
                retry_callback(f"[VERIFICA FLUSSO] Invio richiesta a Gemini API...")
            result = self._translate_with_gemini(prompt, retry_callback)
            if retry_callback:
                has_markdown = any(marker in result for marker in ['**', '*', '__', '`'])
                retry_callback(f"[VERIFICA FLUSSO] Risposta ricevuta da Gemini: {len(result)} caratteri, contiene Markdown: {has_markdown}")
            return result
        
        for attempt in range(self.max_retries):
            try:
                # Log verifica flusso: tentativo richiesta
                if retry_callback and attempt == 0:
                    retry_callback(f"[VERIFICA FLUSSO] Tentativo {attempt + 1}/{self.max_retries}: invio richiesta a {self.provider} (modello: {self.model})...")
                
                # Prova prima con il modello specificato, fallback se non disponibile
                model_to_use = self.model
                try:
                    response = self.client.chat.completions.create(
                        model=model_to_use,
                        messages=[
                            {"role": "system", "content": "Sei un traduttore professionale preciso e fedele."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.3,  # Bassa temperatura per traduzioni fedeli
                        **self._get_max_tokens_param(4000)
                    )
                    
                    translated_text = response.choices[0].message.content.strip()
                    
                    # Log verifica flusso: risposta ricevuta
                    if retry_callback:
                        has_markdown = any(marker in translated_text for marker in ['**', '*', '__', '`'])
                        retry_callback(f"[VERIFICA FLUSSO] Risposta ricevuta da {model_to_use}: {len(translated_text)} caratteri, contiene Markdown: {has_markdown}")
                    
                    return translated_text
                except Exception as model_error:
                    # Se il modello non è disponibile, prova fallback con catena di modelli
                    if self.provider == "openai":
                        fallback_models = ["gpt-5.1", "gpt-5", "gpt-4o-mini", "gpt-4o"]
                        # Rimuovi il modello corrente dalla lista di fallback
                        fallback_models = [m for m in fallback_models if m != model_to_use]
                        
                        for fallback_model in fallback_models:
                            try:
                                if retry_callback:
                                    retry_callback(f"Modello {model_to_use} non disponibile, provo {fallback_model}...")
                                model_to_use = fallback_model
                                response = self.client.chat.completions.create(
                                    model=model_to_use,
                                    messages=[
                                        {"role": "system", "content": "Sei un traduttore professionale preciso e fedele."},
                                        {"role": "user", "content": prompt}
                                    ],
                                    temperature=0.3,
                                    **self._get_max_tokens_param(4000)
                                )
                                translated_text = response.choices[0].message.content.strip()
                                if retry_callback:
                                    has_markdown = any(marker in translated_text for marker in ['**', '*', '__', '`'])
                                    retry_callback(f"[VERIFICA FLUSSO] Risposta ricevuta da {fallback_model}: {len(translated_text)} caratteri, contiene Markdown: {has_markdown}")
                                return translated_text
                            except Exception:
                                continue
                        
                        # Se tutti i fallback falliscono, rilancia l'errore originale
                        raise model_error
                    else:
                        raise model_error
                
            except RateLimitError as e:
                if retry_callback:
                    retry_callback(f"[VERIFICA FLUSSO] Rate limit raggiunto (tentativo {attempt + 1}/{self.max_retries})")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Rate limit, attesa {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    if retry_callback:
                        retry_callback(f"[VERIFICA FLUSSO] Tutti i tentativi falliti per rate limit")
                    raise Exception(f"Rate limit raggiunto dopo {self.max_retries} tentativi: {e}")
            
            except APIError as e:
                if retry_callback:
                    retry_callback(f"[VERIFICA FLUSSO] Errore API (tentativo {attempt + 1}/{self.max_retries}): {str(e)[:100]}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore API, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    if retry_callback:
                        retry_callback(f"[VERIFICA FLUSSO] Tutti i tentativi falliti per errore API")
                    raise Exception(f"Errore API dopo {self.max_retries} tentativi: {e}")
            
            except Exception as e:
                if retry_callback:
                    retry_callback(f"[VERIFICA FLUSSO] Errore generico (tentativo {attempt + 1}/{self.max_retries}): {str(e)[:100]}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore traduzione: {e}")
        
        raise Exception("Traduzione fallita dopo tutti i tentativi")
    
    def _translate_with_gemini(self, prompt: str, retry_callback: Optional[callable] = None) -> str:
        """
        Traduce testo usando Gemini API
        
        Args:
            prompt: Prompt di traduzione completo
            retry_callback: Callback per log
            
        Returns:
            Testo tradotto
        """
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai non installato. Installa con: pip install google-generativeai")
        
        for attempt in range(self.max_retries):
            try:
                if retry_callback:
                    retry_callback(f"[VERIFICA FLUSSO] Tentativo {attempt + 1}/{self.max_retries} con Gemini (modello: {self.model})...")
                
                model = genai.GenerativeModel(self.model)
                response = model.generate_content(
                    prompt,
                    generation_config={
                        "temperature": 0.3,
                        "max_output_tokens": 4000,
                    }
                )
                
                # Estrai testo dalla risposta
                if hasattr(response, 'text'):
                    return response.text.strip()
                elif hasattr(response, 'parts') and response.parts:
                    return response.parts[0].text.strip()
                else:
                    # Fallback: prova a estrarre da candidates
                    if response.candidates and response.candidates[0].content.parts:
                        return response.candidates[0].content.parts[0].text.strip()
                    raise Exception("Risposta Gemini vuota o formato non riconosciuto")
                    
            except Exception as e:
                error_msg = str(e).lower()
                
                # Gestisci errori specifici di Gemini
                if "quota" in error_msg or "rate" in error_msg:
                    if retry_callback:
                        retry_callback(f"Rate limit Gemini, attendo {self.retry_delay * (attempt + 1)}s...")
                    time.sleep(self.retry_delay * (attempt + 1))
                elif "model" in error_msg and "not found" in error_msg:
                    # Prova con modello di fallback
                    fallback_models = ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"]
                    fallback_models = [m for m in fallback_models if m != self.model]
                    
                    for fallback in fallback_models:
                        try:
                            if retry_callback:
                                retry_callback(f"Modello {self.model} non disponibile, provo {fallback}...")
                            model = genai.GenerativeModel(fallback)
                            response = model.generate_content(
                                prompt,
                                generation_config={"temperature": 0.3, "max_output_tokens": 4000}
                            )
                            if hasattr(response, 'text'):
                                return response.text.strip()
                            elif hasattr(response, 'parts') and response.parts:
                                return response.parts[0].text.strip()
                        except Exception:
                            continue
                    
                    raise Exception(f"Nessun modello Gemini disponibile. Errore originale: {e}")
                else:
                    if retry_callback:
                        retry_callback(f"Errore Gemini (tentativo {attempt + 1}/{self.max_retries}): {str(e)[:100]}")
                    if attempt < self.max_retries - 1:
                        time.sleep(self.retry_delay * (attempt + 1))
                    else:
                        raise Exception(f"Errore traduzione Gemini: {e}")
        
        raise Exception("Traduzione Gemini fallita dopo tutti i tentativi")
    
    def _generate_with_gemini(self, prompt: str, retry_callback: Optional[callable] = None, task_name: str = "contenuto") -> str:
        """
        Metodo generico per generare contenuto con Gemini
        
        Args:
            prompt: Prompt completo
            retry_callback: Callback per log
            task_name: Nome del task per i messaggi di errore
            
        Returns:
            Contenuto generato
        """
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai non installato")
        
        for attempt in range(self.max_retries):
            try:
                if retry_callback:
                    retry_callback(f"Generazione {task_name} con Gemini (tentativo {attempt + 1}/{self.max_retries})...")
                
                model = genai.GenerativeModel(self.model)
                response = model.generate_content(
                    prompt,
                    generation_config={
                        "temperature": 0.7,
                        "max_output_tokens": 2000,
                    }
                )
                
                # Estrai testo dalla risposta
                if hasattr(response, 'text'):
                    result = response.text.strip()
                elif hasattr(response, 'parts') and response.parts:
                    result = response.parts[0].text.strip()
                elif response.candidates and response.candidates[0].content.parts:
                    result = response.candidates[0].content.parts[0].text.strip()
                else:
                    raise Exception("Risposta Gemini vuota")
                
                # PULIZIA CRITICA: rimuovi wrapper code block se l'AI li ha aggiunti
                result = self._clean_markdown_code_blocks(result)
                return result
                    
            except Exception as e:
                if retry_callback:
                    retry_callback(f"Errore generazione {task_name}, retry {attempt + 1}/{self.max_retries}...")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay * (attempt + 1))
                else:
                    raise Exception(f"Errore generazione {task_name}: {e}")
        
        raise Exception(f"Generazione {task_name} fallita dopo tutti i tentativi")
    
    def structure_text(
        self,
        text: str,
        target_lang: str = "italiano",
        context: Optional[str] = None,
        retry_callback: Optional[callable] = None
    ) -> str:
        """
        Usa AI per strutturare e formattare il testo in modo intelligente.
        Trova paragrafi, titoli, capitoli, liste e li formatta in Markdown.
        
        Args:
            text: Testo grezzo da strutturare
            target_lang: Lingua del testo
            context: Contesto aggiuntivo (es. tipo di documento)
            retry_callback: Callback per log
        
        Returns:
            Testo strutturato in formato Markdown
        """
        prompt = f"""Sei un esperto nella strutturazione e formattazione di documenti.

Analizza il seguente testo e riformattalo in Markdown ben strutturato:

TESTO DA STRUTTURARE:
{text[:8000]}

ISTRUZIONI:
1. Identifica titoli principali (usa # per H1, ## per H2, ### per H3)
2. Identifica e separa i paragrafi in modo logico
3. Converti elenchi in liste Markdown (- o 1. 2. 3.)
4. Mantieni il testo originale fedele, migliora solo la struttura
5. Se trovi definizioni o concetti chiave, evidenziali in **grassetto**
6. Se trovi note o avvertenze, formattale come citazioni > 
7. Assicurati che ogni sezione sia ben separata
8. Non aggiungere contenuto nuovo, solo struttura

{"CONTESTO: " + context[:300] if context else ""}

Restituisci SOLO il testo ristrutturato in Markdown, senza spiegazioni."""
        
        if retry_callback:
            retry_callback("Strutturazione testo con AI...")
        
        # Usa Gemini o OpenAI
        if self.provider == "gemini":
            return self._generate_with_gemini(prompt, retry_callback, "strutturazione")
        
        for attempt in range(self.max_retries):
            try:
                max_tokens_param = self._get_max_tokens_param(4000)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "Sei un esperto nella strutturazione e formattazione di documenti."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    **max_tokens_param
                )
                result = response.choices[0].message.content.strip()
                # PULIZIA CRITICA: rimuovi wrapper code block se l'AI li ha aggiunti
                result = self._clean_markdown_code_blocks(result)
                return result
            except Exception as e:
                if attempt < self.max_retries - 1:
                    if retry_callback:
                        retry_callback(f"Errore strutturazione, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(self.retry_delay * (attempt + 1))
                else:
                    raise Exception(f"Errore strutturazione testo: {e}")
        
        raise Exception("Strutturazione testo fallita dopo tutti i tentativi")
    
    def _clean_markdown_code_blocks(self, text: str) -> str:
        """
        Rimuove wrapper code blocks (```markdown ... ```) che l'AI potrebbe aggiungere.
        Questo evita che il Markdown venga renderizzato come <pre><code>.
        """
        import re
        
        # Pattern per rimuovere ```markdown ... ``` o ``` ... ```
        # Il testo potrebbe essere wrappato in un solo grande blocco di codice
        patterns = [
            r'^```(?:markdown|md)?\s*\n?(.*?)\n?```\s*$',  # Blocco singolo che wrappa tutto
            r'^```(?:markdown|md)?\s*\n',  # Solo apertura all'inizio
            r'\n?```\s*$',  # Solo chiusura alla fine
        ]
        
        result = text
        
        # Prima prova a rimuovere un blocco che wrappa tutto il contenuto
        match = re.match(patterns[0], result, re.DOTALL)
        if match:
            result = match.group(1).strip()
        else:
            # Rimuovi solo apertura/chiusura se presenti
            result = re.sub(r'^```(?:markdown|md)?\s*\n?', '', result)
            result = re.sub(r'\n?```\s*$', '', result)
        
        return result.strip()
    
    def detect_language(self, text: str) -> str:
        """Rileva la lingua del testo (semplificato, usa prompt)"""
        # Per semplicità, usiamo un prompt di rilevamento
        # In produzione si potrebbe usare una libreria dedicata
        prompt = f"""Identifica la lingua del seguente testo. Rispondi SOLO con il codice lingua (IT, EN, FR, ES, DE, PT, NL, PL, RO, TR, AR).

Testo: {text[:500]}

Lingua:"""
        
        try:
            if self.provider == "gemini":
                if not GEMINI_AVAILABLE:
                    return "AUTO"
                model = genai.GenerativeModel(self.model)
                response = model.generate_content(
                    prompt,
                    generation_config={"temperature": 0.1, "max_output_tokens": 10}
                )
                lang = response.text.strip().upper()
                return lang
            else:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,
                    **self._get_max_tokens_param(10)
                )
                lang = response.choices[0].message.content.strip().upper()
                return lang
        except Exception:
            return "AUTO"  # Fallback
    
    def translate_image(
        self,
        image: Image.Image,
        source_lang: str,
        target_lang: str,
        context: Optional[str] = None,
        translation_script: Optional[str] = None,
        glossary: Optional[List[str]] = None,
        retry_callback: Optional[callable] = None
    ) -> Dict:
        """
        Traduce testo in un'immagine usando GPT-4 Vision (OpenAI) o DeepSeek
        
        Args:
            image: Immagine PIL
            source_lang: Lingua sorgente (o "AUTO")
            target_lang: Lingua destinazione
            context: Contesto opzionale
            translation_script: Script/istruzioni personalizzate per la traduzione
            glossary: Lista di regole glossario
            retry_callback: Callback chiamato ad ogni retry
        
        Returns:
            Dict con 'translated_text' e 'text_boxes' (se disponibili)
        """
        # Converti immagine in base64
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        # Costruisci prompt
        lang_instruction = ""
        if source_lang.upper() == "AUTO":
            lang_instruction = "Rileva automaticamente la lingua sorgente del testo nell'immagine."
        else:
            lang_instruction = f"La lingua sorgente è: {source_lang}"
        
        prompt = f"""Sei un traduttore professionale. {lang_instruction}
Traduci TUTTO il testo visibile in questa immagine in {target_lang}.

REGOLE STRETTE:
- Traduci FEDELMENTE ogni parola e frase visibile
- Mantieni numerazione, elenchi, unità di misura
- Mantieni nomi propri, marchi, codici invariati
- Mantieni la struttura e layout visivo
- Identifica tutte le aree di testo e traduci ciascuna

"""
        
        if context and context.strip():
            prompt += f"CONTESTO/STILE: {context.strip()}\n\n"
        
        # Aggiungi script/istruzioni personalizzate se presente
        if translation_script and translation_script.strip():
            prompt += "ISTRUZIONI PERSONALIZZATE PER LA TRADUZIONE (seguile rigorosamente):\n"
            prompt += f"{translation_script.strip()}\n\n"
            prompt += "Queste istruzioni hanno PRIORITÀ sulle regole standard sopra.\n\n"
        
        if glossary and len(glossary) > 0:
            prompt += "GLOSSARIO VINCOLANTE:\n"
            for rule in glossary:
                if rule.strip():
                    prompt += f"- {rule.strip()}\n"
            prompt += "\n"
        
        prompt += f"Restituisci SOLO il testo tradotto in {target_lang}, mantenendo la struttura originale."
        
        # DeepSeek non supporta input immagini
        if self.provider == "deepseek":
            raise ValueError("DeepSeek non supporta la traduzione di immagini. Usa OpenAI o Gemini per questa funzionalità.")
        
        # Gestione Gemini per immagini
        if self.provider == "gemini":
            return self._translate_image_with_gemini(image, prompt, retry_callback)
        
        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.vision_model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": prompt
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/png;base64,{img_base64}"
                                    }
                                }
                            ]
                        }
                    ],
                    temperature=0.3,
                    **self._get_max_tokens_param(4000)
                )
                
                translated_text = response.choices[0].message.content.strip()
                
                return {
                    'translated_text': translated_text,
                    'text_boxes': None  # GPT-4 Vision non restituisce bounding boxes
                }
                
            except RateLimitError as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Rate limit Vision, attesa {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Rate limit Vision raggiunto: {e}")
            
            except APIError as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore Vision API, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore Vision API: {e}")
            
            except Exception as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore Vision, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore traduzione immagine: {e}")
        
        raise Exception("Traduzione immagine fallita dopo tutti i tentativi")
    
    def _translate_image_with_gemini(self, image: Image.Image, prompt: str, retry_callback: Optional[callable] = None) -> Dict:
        """Traduce immagine usando Gemini Vision"""
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai non installato. Installa con: pip install google-generativeai")
        
        model = genai.GenerativeModel(self.vision_model)
        
        for attempt in range(self.max_retries):
            try:
                response = model.generate_content(
                    [prompt, image],
                    generation_config={
                        "temperature": 0.3,
                        "max_output_tokens": 4000,
                    }
                )
                
                translated_text = response.text.strip()
                
                return {
                    'translated_text': translated_text,
                    'text_boxes': None
                }
                
            except Exception as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore Gemini Vision, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore traduzione immagine Gemini: {e}")
        
        raise Exception("Traduzione immagine Gemini fallita dopo tutti i tentativi")
    
    def improve_image(
        self,
        image: Image.Image,
        improve_level: str = "light",
        context: Optional[str] = None,
        retry_callback: Optional[callable] = None
    ) -> Image.Image:
        """
        Migliora un'immagine usando tecniche di enhancement + AI editing mirato
        (solo OpenAI supporta questa funzionalità)
        
        Args:
            image: Immagine PIL da migliorare
            improve_level: Livello miglioramento ("light", "medium", "full")
            context: Contesto opzionale per il miglioramento
            retry_callback: Callback chiamato ad ogni retry
        
        Returns:
            Immagine migliorata come PIL Image
        """
        if self.provider == "deepseek":
            raise ValueError("DeepSeek non supporta il miglioramento di immagini. Usa OpenAI o Gemini per questa funzionalità.")
        
        if self.provider == "gemini":
            # Gemini può migliorare immagini usando il modello vision
            return self._improve_image_with_gemini(image, improve_level, context, retry_callback)
        from PIL import ImageEnhance, ImageFilter
        
        # Prima applica miglioramenti base con PIL (preserva l'originale)
        enhanced = image.copy()
        
        if improve_level == "light":
            # Miglioramenti leggeri: nitidezza, contrasto, colori
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.2)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.1)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.05)
            
        elif improve_level == "medium":
            # Miglioramenti medi: più aggressivi ma mantiene originalità
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.3)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.2)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.1)
            enhancer = ImageEnhance.Brightness(enhanced)
            enhanced = enhancer.enhance(1.05)
            # Applica filtro di nitidezza leggero
            enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=1, percent=150, threshold=3))
            
        else:  # full
            # Miglioramenti completi
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.5)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.3)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.15)
            enhancer = ImageEnhance.Brightness(enhanced)
            enhanced = enhancer.enhance(1.1)
            # Filtro nitidezza più aggressivo
            enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=2, percent=200, threshold=3))
        
        # Se l'immagine è piccola, prova a fare upscaling intelligente
        if enhanced.width < 1024 or enhanced.height < 1024:
            # Usa LANCZOS per upscaling di qualità
            scale_factor = max(1024 / enhanced.width, 1024 / enhanced.height)
            if scale_factor > 1.0 and scale_factor < 3.0:  # Solo se non troppo grande
                new_size = (int(enhanced.width * scale_factor), int(enhanced.height * scale_factor))
                enhanced = enhanced.resize(new_size, Image.Resampling.LANCZOS)
        
        # Se il livello è "full", usa anche AI per editing mirato (opzionale)
        if improve_level == "full":
            try:
                # Converti in base64 per analisi AI
                buffered = io.BytesIO()
                enhanced.save(buffered, format="PNG")
                img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
                
                # Analizza con GPT-4 Vision per suggerimenti di miglioramento
                vision_prompt = """Analizza questa immagine e suggerisci miglioramenti specifici da applicare mantenendo il contenuto identico.
                
Suggerisci solo miglioramenti tecnici (colori, contrasto, nitidezza, bilanciamento) senza cambiare il contenuto.
Rispondi in formato: "contrast: +5%, brightness: +3%, saturation: +2%" o "no changes needed"."""
                
                vision_response = self.client.chat.completions.create(
                    model=self.vision_model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": vision_prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                                }
                            ]
                        }
                    ],
                    temperature=0.3,
                    **self._get_max_tokens_param(200)
                )
                
                suggestions = vision_response.choices[0].message.content.strip()
                
                # Applica suggerimenti se presenti (parsing semplificato)
                if "contrast" in suggestions.lower() and "+" in suggestions:
                    try:
                        # Estrai valore percentuale approssimativo
                        if "contrast" in suggestions.lower():
                            enhancer = ImageEnhance.Contrast(enhanced)
                            enhanced = enhancer.enhance(1.1)
                    except:
                        pass
                
            except Exception as e:
                # Se AI fallisce, usa solo enhancement base
                if retry_callback:
                    retry_callback(f"Note: AI enhancement opzionale non disponibile, usando miglioramenti base")
        
        return enhanced
    
    def _improve_image_with_gemini(self, image: Image.Image, improve_level: str, context: Optional[str], retry_callback: Optional[callable] = None) -> Image.Image:
        """Migliora immagine usando Gemini Vision"""
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai non installato. Installa con: pip install google-generativeai")
        
        from PIL import ImageEnhance, ImageFilter
        
        # Prima applica miglioramenti base con PIL
        enhanced = image.copy()
        
        if improve_level == "light":
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.2)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.1)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.05)
        elif improve_level == "medium":
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.3)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.2)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.1)
            enhancer = ImageEnhance.Brightness(enhanced)
            enhanced = enhancer.enhance(1.05)
            enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=1, percent=150, threshold=3))
        else:  # full
            enhancer = ImageEnhance.Sharpness(enhanced)
            enhanced = enhancer.enhance(1.5)
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(1.3)
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(1.15)
            enhancer = ImageEnhance.Brightness(enhanced)
            enhanced = enhancer.enhance(1.1)
            enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=2, percent=200, threshold=3))
        
        # Usa Gemini Vision per suggerimenti aggiuntivi se full
        if improve_level == "full":
            try:
                model = genai.GenerativeModel(self.vision_model)
                vision_prompt = """Analizza questa immagine e suggerisci miglioramenti specifici da applicare mantenendo il contenuto identico.
                
Suggerisci solo miglioramenti tecnici (colori, contrasto, nitidezza, bilanciamento) senza cambiare il contenuto.
Rispondi in formato: "contrast: +5%, brightness: +3%, saturation: +2%" o "no changes needed"."""
                
                response = model.generate_content(
                    [vision_prompt, enhanced],
                    generation_config={"temperature": 0.3, "max_output_tokens": 200}
                )
                
                suggestions = response.text.strip()
                
                # Applica suggerimenti se presenti
                if "contrast" in suggestions.lower() and "+" in suggestions:
                    enhancer = ImageEnhance.Contrast(enhanced)
                    enhanced = enhancer.enhance(1.1)
            except Exception as e:
                if retry_callback:
                    retry_callback(f"Note: AI enhancement Gemini opzionale non disponibile: {e}")
        
        return enhanced
    
    def generate_image_from_text(
        self,
        text: str,
        context: Optional[str] = None,
        style: str = "professional",
        retry_callback: Optional[callable] = None,
        reference_images: Optional[List[Image.Image]] = None
    ) -> Image.Image:
        """
        Genera un'immagine AI basata su testo usando algoritmo avanzato GPT-4 Vision multi-step
        
        Algoritmo ottimizzato:
        1. Analisi contestuale avanzata con GPT-4 Vision (se immagini di riferimento disponibili)
        2. Generazione prompt multi-step con raffinamento iterativo
        3. Ottimizzazione finale con validazione qualità
        
        Args:
            text: Testo da cui generare l'immagine
            context: Contesto aggiuntivo
            style: Stile dell'immagine ("professional", "illustration", "diagram", "photo")
            retry_callback: Callback chiamato ad ogni retry
            reference_images: Immagini di riferimento per analizzare stile e composizione
        
        Returns:
            Immagine generata come PIL Image
        """
        # Step 1: Analisi stile e contesto (se immagini di riferimento disponibili)
        style_analysis = ""
        if reference_images and len(reference_images) > 0:
            try:
                style_analysis = self._analyze_reference_style(reference_images, retry_callback)
            except Exception as e:
                if retry_callback:
                    retry_callback(f"Note: analisi stile riferimento non disponibile: {e}")
        
        # Step 2: Generazione prompt base con GPT-4 Vision (algoritmo avanzato)
        base_prompt = self._generate_base_prompt_advanced(text, context, style, style_analysis)
        
        # Step 3: Raffinamento prompt con validazione
        optimized_prompt = self._refine_prompt_with_validation(base_prompt, text, style, retry_callback)
        
        # Step 4: Generazione immagine con prompt ottimizzato
        # Nota: Solo OpenAI e Gemini supportano generazione immagini
        if self.provider == "deepseek":
            raise ValueError("DeepSeek non supporta la generazione di immagini. Usa OpenAI o Gemini per questa funzionalità.")
        
        if self.provider == "gemini":
            # Gemini non ha un modello di generazione immagini diretto come DALL-E
            # Usa Imagen 3 tramite Vertex AI o fallback a OpenAI
            raise ValueError("Gemini non supporta direttamente la generazione di immagini. Usa OpenAI per questa funzionalità.")
        
        for attempt in range(self.max_retries):
            try:
                # Usa il miglior modello disponibile (DALL-E 3 è l'unico disponibile via API OpenAI)
                # Nota: OpenAI API supporta solo DALL-E 2 e DALL-E 3 per generazione immagini
                image_response = self.client.images.generate(
                    model="dall-e-3",  # Modello più avanzato disponibile
                    prompt=optimized_prompt,
                    size="1024x1024",
                    quality="hd",  # Massima qualità
                    n=1
                )
                
                # Scarica l'immagine generata
                image_url = image_response.data[0].url
                img_response = requests.get(image_url, timeout=30)
                generated_image = Image.open(io.BytesIO(img_response.content))
                
                return generated_image
                
            except Exception as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore generazione immagine, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore generazione immagine: {e}")
        
        raise Exception("Generazione immagine fallita dopo tutti i tentativi")
    
    def generate_questions(
        self,
        text: str,
        questions_type: str = "comprehensive",
        target_lang: str = "italiano",
        context: Optional[str] = None,
        retry_callback: Optional[callable] = None
    ) -> str:
        """
        Genera domande di verifica basate sul contenuto
        
        Args:
            text: Testo del capitolo/sezione
            questions_type: Tipo di domande ("comprehensive", "quiz", "reflection")
            target_lang: Lingua target per le domande
            context: Contesto aggiuntivo
            retry_callback: Callback chiamato ad ogni retry
        
        Returns:
            Testo con domande generate
        """
        type_instructions = {
            "comprehensive": "Crea un mix di domande: alcune a scelta multipla (con 4 opzioni) e alcune domande aperte per verificare la comprensione completa.",
            "quiz": "Crea solo domande a scelta multipla con 4 opzioni ciascuna, più una domanda finale aperta per riflessione.",
            "reflection": "Crea solo domande aperte che stimolino il pensiero critico e l'approfondimento, senza domande a scelta multipla."
        }
        
        instruction = type_instructions.get(questions_type, type_instructions["comprehensive"])
        
        prompt = f"""Sei un esperto nella creazione di domande didattiche. Genera domande di verifica per testare la comprensione del seguente contenuto.

CONTENUTO:
{text[:2000]}

TIPO DI DOMANDE RICHIESTE:
{instruction}

REQUISITI:
- Le domande devono essere in {target_lang}
- Devono testare la comprensione dei concetti chiave
- Devono essere chiare e ben formulate
- Per domande a scelta multipla: 4 opzioni, una corretta
- Per domande aperte: devono stimolare riflessione
- Genera 5-8 domande totali
- Formatta le domande in modo chiaro e leggibile

{"CONTESTO: " + context[:200] if context else ""}

Restituisci SOLO le domande formattate, senza spiegazioni aggiuntive."""
        
        # Supporto Gemini
        if self.provider == "gemini":
            return self._generate_with_gemini(prompt, retry_callback, "domande")
        
        for attempt in range(self.max_retries):
            try:
                # Usa parametro max_tokens corretto in base al modello
                max_tokens_param = self._get_max_tokens_param(1000)
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "Sei un esperto nella creazione di domande didattiche e di verifica."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    **max_tokens_param
                )
                
                return response.choices[0].message.content.strip()
                
            except Exception as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore generazione domande, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore generazione domande: {e}")
        
        raise Exception("Generazione domande fallita dopo tutti i tentativi")
    
    def generate_insights(
        self,
        text: str,
        insights_type: str = "comprehensive",
        target_lang: str = "italiano",
        context: Optional[str] = None,
        retry_callback: Optional[callable] = None
    ) -> str:
        """
        Genera approfondimenti e note esplicative
        
        Args:
            text: Testo del capitolo/sezione
            insights_type: Tipo di approfondimenti ("explanatory", "connections", "comprehensive")
            target_lang: Lingua target per gli approfondimenti
            context: Contesto aggiuntivo
            retry_callback: Callback chiamato ad ogni retry
        
        Returns:
            Testo con approfondimenti generati
        """
        type_instructions = {
            "explanatory": "Aggiungi note esplicative per i concetti chiave: definizioni, spiegazioni aggiuntive, chiarimenti.",
            "connections": "Aggiungi collegamenti e riferimenti a concetti correlati, approfondimenti tematici, riferimenti incrociati.",
            "comprehensive": "Aggiungi sia note esplicative che collegamenti, più esempi pratici e approfondimenti completi."
        }
        
        instruction = type_instructions.get(insights_type, type_instructions["comprehensive"])
        
        prompt = f"""Sei un esperto nella creazione di contenuti didattici. Genera approfondimenti e note esplicative per arricchire il seguente contenuto.

CONTENUTO:
{text[:2000]}

TIPO DI APPROFONDIMENTI RICHIESTI:
{instruction}

REQUISITI:
- Gli approfondimenti devono essere in {target_lang}
- Devono essere chiari e ben strutturati
- Devono arricchire il contenuto senza ripeterlo
- Formatta in modo chiaro con titoli e sezioni
- Includi esempi pratici se appropriato
- Massimo 500-800 parole

{"CONTESTO: " + context[:200] if context else ""}

Restituisci SOLO gli approfondimenti formattati, senza spiegazioni aggiuntive."""
        
        # Supporto Gemini
        if self.provider == "gemini":
            return self._generate_with_gemini(prompt, retry_callback, "approfondimenti")
        
        for attempt in range(self.max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "Sei un esperto nella creazione di contenuti didattici e approfondimenti."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    **self._get_max_tokens_param(1500)
                )
                
                return response.choices[0].message.content.strip()
                
            except Exception as e:
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    if retry_callback:
                        retry_callback(f"Errore generazione approfondimenti, retry {attempt + 1}/{self.max_retries}...")
                    time.sleep(wait_time)
                else:
                    raise Exception(f"Errore generazione approfondimenti: {e}")
        
        raise Exception("Generazione approfondimenti fallita dopo tutti i tentativi")
    
    def _analyze_reference_style(
        self,
        reference_images: List[Image.Image],
        retry_callback: Optional[callable] = None
    ) -> str:
        """Analizza stile e composizione da immagini di riferimento usando GPT-4 Vision"""
        if not reference_images:
            return ""
        
        # Prendi la prima immagine come riferimento principale
        ref_img = reference_images[0]
        buffered = io.BytesIO()
        ref_img.save(buffered, format="PNG")
        img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
        
        analysis_prompt = """Analizza questa immagine e identifica:
1. Stile visivo (fotografico, illustrativo, diagrammatico, artistico)
2. Palette colori dominante
3. Composizione e layout
4. Qualità e risoluzione
5. Atmosfera e mood

Restituisci una descrizione concisa dello stile che può essere usata per generare immagini simili."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": analysis_prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{img_base64}"}
                            }
                        ]
                    }
                ],
                temperature=0.3,
                **self._get_max_tokens_param(300)
            )
            
            return response.choices[0].message.content.strip()
        except Exception as e:
            if retry_callback:
                retry_callback(f"Errore analisi stile riferimento: {e}")
            return ""
    
    def _generate_base_prompt_advanced(
        self,
        text: str,
        context: Optional[str],
        style: str,
        style_analysis: str
    ) -> str:
        """Genera prompt base usando algoritmo avanzato multi-step"""
        
        # Definizioni stile dettagliate
        style_specs = {
            "professional": {
                "composition": "balanced, rule of thirds, professional framing",
                "lighting": "soft, natural, well-lit, no harsh shadows",
                "colors": "vibrant but natural, professional color grading",
                "quality": "ultra high resolution, 8K quality, sharp focus, professional photography",
                "mood": "professional, clean, modern, trustworthy"
            },
            "illustration": {
                "composition": "creative, engaging, visually appealing layout",
                "lighting": "artistic, dynamic, enhances mood",
                "colors": "vibrant, harmonious palette, artistic color choices",
                "quality": "high detail illustration, polished artwork, professional digital art",
                "mood": "creative, engaging, artistic, expressive"
            },
            "diagram": {
                "composition": "clear structure, organized layout, easy to read",
                "lighting": "even, clear, no shadows on text",
                "colors": "high contrast, professional, clear distinction between elements",
                "quality": "crisp lines, sharp text, professional diagram design",
                "mood": "informative, clear, professional, technical"
            },
            "photo": {
                "composition": "professional photography composition, balanced",
                "lighting": "natural lighting, professional photography lighting",
                "colors": "realistic, natural color reproduction",
                "quality": "photorealistic, high resolution, sharp details, professional photography",
                "mood": "realistic, natural, authentic"
            }
        }
        
        style_config = style_specs.get(style, style_specs["professional"])
        
        # Costruisci prompt base con algoritmo avanzato
        system_prompt = """Sei un esperto nella creazione di prompt per generazione immagini AI di qualità professionale.
Il tuo compito è creare prompt estremamente dettagliati e ottimizzati che producano immagini di qualità commerciale."""
        
        # Prepara parti opzionali del prompt
        style_analysis_part = ""
        if style_analysis:
            style_analysis_part = f"ANALISI STILE DA IMMAGINI DI RIFERIMENTO:\n{style_analysis}\n\n"
        
        context_part = ""
        if context:
            context_part = f"CONTESTO AGGIUNTIVO:\n{context[:300]}\n\n"
        
        user_prompt = f"""Crea un prompt dettagliatissimo e professionale per generare un'immagine che rappresenti accuratamente:

CONTENUTO PRINCIPALE:
{text[:600]}

STILE RICHIESTI:
- Composizione: {style_config['composition']}
- Illuminazione: {style_config['lighting']}
- Colori: {style_config['colors']}
- Qualità: {style_config['quality']}
- Atmosfera: {style_config['mood']}

{style_analysis_part}{context_part}

REQUISITI TECNICI DEL PROMPT:
1. Deve essere in inglese, professionale e chiaro
2. Deve essere estremamente dettagliato (minimo 100 parole)
3. Deve specificare: soggetto principale, azione, ambiente, prospettiva, composizione
4. Deve includere: colori specifici, illuminazione dettagliata, stile artistico
5. Deve specificare: qualità tecnica (risoluzione, nitidezza, dettagli)
6. Deve essere ottimizzato per produrre immagini di qualità commerciale/professionale
7. NON deve includere testo nell'immagine a meno che non sia esplicitamente richiesto

FORMATO OUTPUT:
Restituisci SOLO il prompt ottimizzato, senza spiegazioni, senza prefissi, direttamente utilizzabile."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.vision_model,  # Usa GPT-4o per migliore qualità
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.8,  # Creatività controllata
                **self._get_max_tokens_param(500)
            )
            
            return response.choices[0].message.content.strip()
        except Exception as e:
            # Fallback a prompt base se errore
            return self._create_fallback_prompt(text, context, style, style_config)
    
    def _refine_prompt_with_validation(
        self,
        base_prompt: str,
        original_text: str,
        style: str,
        retry_callback: Optional[callable] = None
    ) -> str:
        """Raffina e valida il prompt per massimizzare qualità"""
        
        validation_prompt = f"""Valida e migliora questo prompt per generazione immagini AI:

PROMPT ATTUALE:
{base_prompt}

TESTO ORIGINALE DA RAPPRESENTARE:
{original_text[:400]}

STILE RICHIESTO: {style}

VALUTA:
1. Il prompt è abbastanza dettagliato? (minimo 100 parole)
2. Specifica chiaramente composizione, colori, illuminazione?
3. Include requisiti di qualità tecnica?
4. È ottimizzato per qualità professionale/commerciale?

Se il prompt è già ottimo, restituiscilo invariato.
Se può essere migliorato, restituisci una versione migliorata e più dettagliata.

Restituisci SOLO il prompt finale ottimizzato, senza spiegazioni."""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,  # Usa modello veloce per validazione
                messages=[
                    {"role": "system", "content": "Sei un esperto nella validazione e ottimizzazione di prompt per generazione immagini AI."},
                    {"role": "user", "content": validation_prompt}
                ],
                temperature=0.5,  # Meno creatività per validazione
                **self._get_max_tokens_param(600)
            )
            
            refined = response.choices[0].message.content.strip()
            
            # Rimuovi eventuali prefissi o spiegazioni
            if "PROMPT" in refined.upper() and ":" in refined:
                refined = refined.split(":", 1)[-1].strip()
            
            return refined if len(refined) > 50 else base_prompt  # Usa base se raffinato troppo corto
        except Exception as e:
            if retry_callback:
                retry_callback(f"Note: raffinamento prompt non disponibile, uso prompt base")
            return base_prompt
    
    def _create_fallback_prompt(
        self,
        text: str,
        context: Optional[str],
        style: str,
        style_config: Dict
    ) -> str:
        """Crea prompt fallback se generazione avanzata fallisce"""
        prompt_parts = [
            f"A professional {style} image representing: {text[:300]}",
            f"Composition: {style_config['composition']}",
            f"Lighting: {style_config['lighting']}",
            f"Colors: {style_config['colors']}",
            f"Quality: {style_config['quality']}",
            f"Mood: {style_config['mood']}"
        ]
        
        if context:
            prompt_parts.append(f"Context: {context[:200]}")
        
        return ", ".join(prompt_parts)

