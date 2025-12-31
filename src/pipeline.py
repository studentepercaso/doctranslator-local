"""
Pipeline principale di traduzione
"""
import os
import threading
import json
from pathlib import Path
from typing import Optional, Callable, Dict, List
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
import io
from concurrent.futures import ThreadPoolExecutor, as_completed

from .extractors import PDFExtractor, DOCXExtractor, PPTXExtractor
from .rebuilders import DOCXRebuilder, PDFRebuilder, PPTXRebuilder
from .openai_client import OpenAITranslator
from .chunking import TextChunker
from .state import JobState
from .ocr import TesseractOCR, ImageOverlay
from .utils import ensure_temp_dir, generate_output_filename


class TranslationPipeline:
    """Pipeline completa di traduzione"""
    
    def __init__(
        self,
        input_file: str,
        source_lang: str,
        target_lang: str,
        output_format: str,
        output_dir: str,
        custom_filename: Optional[str] = None,
        translate_images: bool = False,
        remove_images: bool = False,
        improve_images: bool = False,
        improve_level: Optional[str] = None,
        generate_images: bool = False,
        generate_mode: Optional[str] = None,
        auto_ocr: bool = False,
        context: Optional[str] = None,
        translation_script: Optional[str] = None,
        glossary: Optional[List[str]] = None,
        template_name: Optional[str] = None,
        add_questions: bool = False,
        questions_type: Optional[str] = None,
        add_insights: bool = False,
        insights_type: Optional[str] = None,
        provider: str = "openai",
        provider_api_key: Optional[str] = None,
        progress_callback: Optional[Callable] = None,
        log_callback: Optional[Callable] = None,
        cancel_flag: Optional[threading.Event] = None
    ):
        self.input_file = input_file
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.output_format = output_format
        self.output_dir = Path(output_dir)
        self.custom_filename = custom_filename
        self.translate_images = translate_images
        self.remove_images = remove_images
        self.improve_images = improve_images
        self.improve_level = improve_level or "light"
        self.generate_images = generate_images
        self.generate_mode = generate_mode or "per_chapter"
        self.auto_ocr = auto_ocr
        self.context = context
        self.translation_script = translation_script
        self.glossary = glossary or []
        self.template_name = template_name
        self.add_questions = add_questions
        self.questions_type = questions_type or "comprehensive"
        self.add_insights = add_insights
        self.insights_type = insights_type or "comprehensive"
        self.provider = provider
        self.provider_api_key = provider_api_key
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        self.cancel_flag = cancel_flag or threading.Event()
        
        self.state = JobState(str(self.output_dir))
        self.translator = None
        self.chunker = TextChunker()
        self.start_time = None
        self.last_progress_time = None
        self.last_progress_value = 0.0
        self.extracted_data = None
        self.translated_chunks = []
        self.output_path = None
        
        # Logging
        self.log_entries = []
        self.start_time = None
        self.end_time = None
        self.stats = {
            'total_chunks': 0,
            'translated_chunks': 0,
            'skipped_chunks': 0,
            'errors': [],
            'images_processed': 0,
            'images_translated': 0,
            'images_improved': 0,
            'images_generated': 0,
            'images_removed': 0
        }
    
    def run(self) -> str:
        """Esegue la pipeline completa"""
        try:
            # Inizializza start_time all'inizio
            self.start_time = datetime.now()
            same_language = self.source_lang == self.target_lang
            if same_language:
                self._log("Inizio rielaborazione documento (lingue uguali)...")
            else:
                self._log("Inizio traduzione...")
            
            # Inizializza translator con provider selezionato
            self.translator = OpenAITranslator(provider=self.provider, api_key=self.provider_api_key)
            self._update_progress("Inizializzazione...", 1)
            
            # Estrai contenuto (2-3% del tempo totale)
            self._log("Estrazione contenuto...")
            self._update_progress("Estrazione contenuto...", 2)
            self.extracted_data = self._extract_content()
            if self.cancel_flag.is_set():
                raise InterruptedError("Operazione annullata")
            
            self._update_progress("Estrazione completata", 3)
            
            # OCR se necessario (5-10% del tempo totale, può variare molto)
            if self.auto_ocr and self.extracted_data.get('is_scanned'):
                self._log("Esecuzione OCR su PDF scansionato...")
                num_pages = self.extracted_data.get('num_pages', 1)
                self._update_progress(f"OCR pagina 1/{num_pages}...", 4)
                self._perform_ocr()
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                self._update_progress("OCR completato", 8)
            else:
                self._update_progress("Analisi documento completata", 3)
            
            # Chunking (1% del tempo totale)
            self._log("Divisione in chunk...")
            self._update_progress("Preparazione traduzione...", 8 if self.auto_ocr and self.extracted_data.get('is_scanned') else 3)
            text_to_translate = self.extracted_data.get('text', '')
            chunks = self.chunker.chunk_text(text_to_translate)
            self.stats['total_chunks'] = len(chunks)
            self._log(f"Creati {len(chunks)} chunk")
            
            if self.cancel_flag.is_set():
                raise InterruptedError("Operazione annullata")
            
            # Calcola progresso base per traduzione/rielaborazione (60-70% del tempo totale)
            translation_start = 9 if self.auto_ocr and self.extracted_data.get('is_scanned') else 4
            
            # Verifica se le lingue sono uguali (nessuna traduzione, solo rielaborazione)
            same_language = self.source_lang == self.target_lang
            
            if same_language:
                self._log("Lingue uguali rilevate: applicazione script personalizzato senza traduzione...")
                self._update_progress(f"Pronto per rielaborare {len(chunks)} chunk", translation_start)
            else:
                self._update_progress(f"Pronto per tradurre {len(chunks)} chunk", translation_start)
            
            # Traduzione o rielaborazione (60-70% del tempo totale)
            if same_language:
                self._log("Inizio rielaborazione chunk con script personalizzato...")
            else:
                self._log("Inizio traduzione chunk...")
            self.translated_chunks = self._translate_chunks(chunks)
            if self.cancel_flag.is_set():
                raise InterruptedError("Operazione annullata")
            
            # Fine traduzione/rielaborazione: 70% se ci sono immagini, 75% se no
            translation_end = 70 if (self.translate_images or self.improve_images or self.generate_images) else 75
            if same_language:
                self._update_progress("Rielaborazione completata", translation_end)
            else:
                self._update_progress("Traduzione completata", translation_end)
            
            # Gestione immagini (15-20% del tempo totale se ci sono immagini)
            translated_images = None
            improved_images = None
            generated_images = None
            images_count = len(self.extracted_data.get('images', []))
            if self.extracted_data.get('is_scanned'):
                images_count = self.extracted_data.get('num_pages', 0)
            
            # Calcola range progresso per immagini (70% -> 85-90%)
            images_start = translation_end
            images_end = 90 if images_count > 0 else images_start
            
            if self.remove_images:
                self._log("Rimozione immagini dal documento...")
                self.stats['images_removed'] = images_count
                # Le immagini verranno rimosse durante il rebuild
                self._update_progress("Rimozione immagini completata", images_end)
            elif self.improve_images:
                self._log(f"Miglioramento immagini (livello: {self.improve_level})...")
                self._update_progress("Miglioramento immagini...", images_start)
                improved_images = self._improve_images()
                if improved_images:
                    self.stats['images_improved'] = len(improved_images)
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                self._update_progress("Miglioramento immagini completato", images_end)
            elif self.translate_images:
                self._log("Traduzione immagini...")
                self._update_progress("Traduzione immagini...", images_start)
                translated_images = self._translate_images()
                if translated_images:
                    self.stats['images_translated'] = len(translated_images)
                self.stats['images_processed'] = images_count
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                self._update_progress("Traduzione immagini completata", images_end)
            else:
                # Mantieni immagini originali - estraile da extracted_data
                self._log("Immagini mantenute originali...")
                translated_images = self._extract_original_images()
                if translated_images:
                    self._log(f"Estratte {len(translated_images)} immagini originali da mantenere")
                images_end = images_start  # Nessuna operazione, non avanzare
            
            # Generazione immagini AI se richiesta (può essere lunga)
            if self.generate_images:
                self._log(f"Generazione immagini AI (modalità: {self.generate_mode})...")
                self._update_progress("Generazione immagini AI...", images_end)
                generated_images = self._generate_contextual_images()
                if generated_images:
                    self.stats['images_generated'] = len(generated_images)
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                images_end = 90  # Generazione immagini può essere lunga
            
            if images_count > 0:
                self._update_progress("Gestione immagini completata", images_end)
            
            # Generazione contenuti aggiuntivi (domande e approfondimenti) (3-5% del tempo totale)
            questions_content = None
            insights_content = None
            content_start = images_end
            
            if self.add_questions:
                self._log("Generazione domande a fine capitolo...")
                self._update_progress("Generazione domande...", content_start)
                questions_content = self._generate_questions()
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                content_start += 2
            
            if self.add_insights:
                self._log("Generazione approfondimenti...")
                self._update_progress("Generazione approfondimenti...", content_start)
                insights_content = self._generate_insights()
                if self.cancel_flag.is_set():
                    raise InterruptedError("Operazione annullata")
                content_start += 2
            
            # Riassemblaggio (5-10% del tempo totale)
            rebuild_start = content_start if (self.add_questions or self.add_insights) else images_end
            self._log("Ricostruzione documento...")
            self._update_progress("Ricostruzione documento...", rebuild_start)
            self.output_path = self._rebuild_document(translated_images, improved_images, generated_images, questions_content, insights_content)
            if self.cancel_flag.is_set():
                raise InterruptedError("Operazione annullata")
            
            self._update_progress("Salvataggio file...", 98)
            self._update_progress("Completato", 100)
            self.end_time = datetime.now()
            # Calcola durata solo se start_time è stato inizializzato
            if self.start_time is not None:
                duration = (self.end_time - self.start_time).total_seconds()
            else:
                duration = 0
            
            self._log(f"Traduzione completata: {self.output_path}")
            self.log_entries.append({
                'timestamp': self.end_time.isoformat(),
                'level': 'SUCCESS',
                'message': 'Traduzione completata con successo',
                'details': {
                    'output_path': str(self.output_path),
                    'duration_seconds': round(duration, 2)
                }
            })
            
            # Genera log file
            log_path = self._generate_log_file()
            self._log(f"Log salvato in: {log_path}")
            
            # Pulisci stato
            self.state.clear()
            
            return str(self.output_path)
            
        except InterruptedError:
            self.end_time = datetime.now()
            self.log_entries.append({
                'timestamp': self.end_time.isoformat(),
                'level': 'WARNING',
                'message': 'Operazione annullata dall\'utente'
            })
            self._generate_log_file()
            self._log("Operazione annullata dall'utente")
            raise
        except Exception as e:
            self.end_time = datetime.now()
            self.log_entries.append({
                'timestamp': self.end_time.isoformat(),
                'level': 'ERROR',
                'message': f'Errore durante la traduzione: {str(e)}',
                'error': str(e)
            })
            self._generate_log_file()
            self._log(f"Errore: {e}")
            raise
    
    def _extract_content(self) -> Dict:
        """Estrae contenuto dal file"""
        file_path = Path(self.input_file)
        ext = file_path.suffix.lower()
        
        if ext == '.pdf':
            extractor = PDFExtractor(self.input_file)
            return extractor.extract(force_ocr=self.auto_ocr)
        
        elif ext == '.docx':
            extractor = DOCXExtractor(self.input_file)
            return extractor.extract()
        
        elif ext == '.pptx':
            extractor = PPTXExtractor(self.input_file)
            return extractor.extract()
        
        else:
            raise ValueError(f"Formato non supportato: {ext}")
    
    def _perform_ocr(self):
        """Esegue OCR su PDF scansionato"""
        if not self.extracted_data.get('is_scanned'):
            return
        
        extractor = PDFExtractor(self.input_file)
        page_images = extractor.get_page_images()
        
        ocr = TesseractOCR(lang='ita+eng')
        all_text = []
        
        for page_num, img in page_images:
            if self.cancel_flag.is_set():
                break
            
            self._log(f"OCR pagina {page_num + 1}...")
            text = ocr.extract_text(img)
            all_text.append(text)
        
        # Aggiorna testo estratto
        self.extracted_data['text'] = '\n\n'.join(all_text)
    
    def _translate_chunks(self, chunks: List) -> List[str]:
        """Traduce tutti i chunk"""
        translated = []
        total = len(chunks)
        
        # Carica chunk già tradotti se presenti
        saved_chunks = self.state.get_translated_chunks()
        
        for chunk_id, chunk_text in chunks:
            if self.cancel_flag.is_set():
                break
            
            # Verifica se già tradotto
            if chunk_id in saved_chunks:
                self._log(f"Chunk {chunk_id + 1}/{total} già tradotto, riutilizzo")
                translated.append(saved_chunks[chunk_id])
                self.stats['skipped_chunks'] += 1
                continue
            
            # Traduci o rielabora
            same_language = self.source_lang == self.target_lang
            if same_language:
                self._log(f"Rielaborazione chunk {chunk_id + 1}/{total} con script personalizzato...")
            else:
                self._log(f"Traduzione chunk {chunk_id + 1}/{total}...")
            
            try:
                # Log verifica flusso: inizio traduzione chunk
                self._log(f"[VERIFICA FLUSSO] Inizio traduzione chunk {chunk_id + 1}/{total} (lunghezza: {len(chunk_text)} caratteri)")
                
                translated_text = self.translator.translate(
                    chunk_text,
                    self.source_lang,
                    self.target_lang,
                    self.context,
                    self.translation_script,
                    self.glossary,
                    retry_callback=self._log
                )
                
                # Log verifica flusso: traduzione completata
                has_markdown = any(marker in translated_text for marker in ['**', '*', '__', '`'])
                self._log(f"[VERIFICA FLUSSO] Chunk {chunk_id + 1} tradotto: {len(translated_text)} caratteri, contiene Markdown: {has_markdown}")
                
                translated.append(translated_text)
                self.stats['translated_chunks'] += 1
                
                # Salva checkpoint
                self.state.save_chunk_result(chunk_id, translated_text)
                
                # Aggiorna progresso con granularità migliore
                # Progresso proporzionale al tempo effettivo (60-70% del tempo totale)
                # Calcola progresso base in base a se c'è OCR
                translation_start = 9 if (hasattr(self, 'extracted_data') and self.extracted_data and 
                                         self.extracted_data.get('is_scanned') and self.auto_ocr) else 4
                translation_end = 70 if (self.translate_images or self.improve_images or self.generate_images) else 75
                translation_range = translation_end - translation_start
                progress = translation_start + ((chunk_id + 1) / total) * translation_range
                same_language = self.source_lang == self.target_lang
                if same_language:
                    self._update_progress(f"Rielaborazione chunk {chunk_id + 1}/{total}", progress)
                else:
                    self._update_progress(f"Traduzione chunk {chunk_id + 1}/{total}", progress)
                
            except Exception as e:
                error_msg = f"Errore traduzione chunk {chunk_id + 1}: {e}"
                self._log(error_msg)
                self.stats['errors'].append({
                    'chunk_id': chunk_id,
                    'error': str(e),
                    'timestamp': datetime.now().isoformat()
                })
                # In caso di errore, usa testo originale
                translated.append(chunk_text)
        
        return translated
    
    def _extract_original_images(self) -> Optional[Dict]:
        """Estrae immagini originali da extracted_data per mantenerle quando keep_images è True"""
        images_data = self.extracted_data.get('images', [])
        if not images_data:
            self._log("[VERIFICA FLUSSO] Nessuna immagine trovata in extracted_data")
            return None
        
        self._log(f"[VERIFICA FLUSSO] Trovate {len(images_data)} immagini in extracted_data")
        original_images = {}
        
        # Formato immagini varia per tipo documento
        for idx, img_info in enumerate(images_data):
            if isinstance(img_info, dict):
                # DOCX: {'type': 'inline', 'data': bytes o PIL.Image, 'position': int}
                if 'data' in img_info:
                    img_data = img_info['data']
                    
                    # Converti bytes in PIL.Image se necessario
                    if isinstance(img_data, bytes):
                        try:
                            img_data = Image.open(io.BytesIO(img_data))
                            self._log(f"[VERIFICA FLUSSO] Immagine {idx} convertita da bytes a PIL.Image")
                        except Exception as e:
                            self._log(f"[VERIFICA FLUSSO] Errore conversione immagine {idx}: {e}")
                            continue
                    
                    if img_info.get('type') == 'inline':
                        position = img_info.get('position', idx)
                        key = f'inline_{position}'
                        original_images[key] = img_data
                        self._log(f"[VERIFICA FLUSSO] Immagine inline aggiunta con chiave: {key}, posizione: {position}")
                    else:
                        key = f'image_{idx}'
                        original_images[key] = img_data
                        self._log(f"[VERIFICA FLUSSO] Immagine aggiunta con chiave: {key}")
                # PPTX: {'slide': int, 'data': PIL.Image}
                elif 'slide' in img_info:
                    slide_idx = img_info['slide']
                    img_data = img_info.get('data')
                    if img_data:
                        # Converti bytes in PIL.Image se necessario
                        if isinstance(img_data, bytes):
                            try:
                                img_data = Image.open(io.BytesIO(img_data))
                            except Exception as e:
                                self._log(f"[VERIFICA FLUSSO] Errore conversione immagine slide {slide_idx}: {e}")
                                continue
                        key = f'slide_{slide_idx}'
                        original_images[key] = img_data
                        self._log(f"[VERIFICA FLUSSO] Immagine slide aggiunta con chiave: {key}")
            elif hasattr(img_info, 'save'):  # PIL.Image direttamente
                key = f'image_{idx}'
                original_images[key] = img_info
                self._log(f"[VERIFICA FLUSSO] Immagine PIL.Image aggiunta con chiave: {key}")
        
        self._log(f"[VERIFICA FLUSSO] Totale immagini estratte: {len(original_images)}")
        return original_images if original_images else None
    
    def _translate_images(self) -> Optional[Dict]:
        """Traduce testi nelle immagini usando GPT-4 Vision (parallelizzato)"""
        if not self.translate_images:
            return None
        
        ocr = TesseractOCR(lang='ita+eng')
        overlay = ImageOverlay()
        translated_images = {}
        
        # Estrai immagini dal documento
        images_data = self.extracted_data.get('images', [])
        
        # Per PDF, estrai immagini delle pagine
        if self.extracted_data.get('is_scanned') or not images_data:
            extractor = PDFExtractor(self.input_file)
            page_images = extractor.get_page_images()
            
            # Funzione helper per processare una singola immagine
            def process_page_image(page_data):
                page_num, img = page_data
                if self.cancel_flag.is_set():
                    return None, None
                
                try:
                    self._log(f"Traduzione immagine pagina {page_num + 1} con GPT-4 Vision...")
                    
                    # Usa GPT-4 Vision per tradurre l'immagine
                    result = self.translator.translate_image(
                        img,
                        self.source_lang,
                        self.target_lang,
                        self.context,
                        self.translation_script,
                        self.glossary,
                        retry_callback=self._log
                    )
                    
                    translated_text = result['translated_text']
                    
                    # Per overlay, usa OCR per ottenere le posizioni del testo originale
                    boxes = ocr.extract_with_boxes(img)
                    
                    if boxes:
                        # Estrai testi originali
                        original_texts = [box['text'] for box in boxes]
                        
                        # Dividi il testo tradotto in blocchi
                        translated_lines = translated_text.split('\n')
                        translated_texts = translated_lines[:len(original_texts)]
                        
                        # Se non abbiamo abbastanza linee tradotte, usa tutto il testo
                        if len(translated_texts) < len(original_texts):
                            words_per_box = len(translated_text.split()) // len(original_texts) if original_texts else 0
                            translated_words = translated_text.split()
                            translated_texts = []
                            idx = 0
                            for _ in original_texts:
                                chunk = ' '.join(translated_words[idx:idx+words_per_box])
                                translated_texts.append(chunk)
                                idx += words_per_box
                        
                        # Overlay testo tradotto
                        translated_img = overlay.overlay_text(img, boxes, translated_texts)
                    else:
                        # Se OCR non trova box, crea overlay semplice
                        img_copy = img.copy()
                        draw = ImageDraw.Draw(img_copy)
                        
                        try:
                            font = ImageFont.truetype("arial.ttf", 20)
                        except:
                            font = ImageFont.load_default()
                        
                        # Aggiungi testo tradotto in basso
                        y_pos = img.height - 100
                        for line in translated_text.split('\n')[:5]:
                            draw.text((10, y_pos), line[:100], fill=(0, 0, 0), font=font)
                            y_pos += 25
                        
                        translated_img = img_copy
                    
                    self._log(f"✓ Immagine pagina {page_num + 1} tradotta")
                    return f'page_{page_num}', translated_img
                    
                except Exception as e:
                    self._log(f"Errore traduzione immagine pagina {page_num + 1}: {e}")
                    # Fallback: usa OCR tradizionale
                    try:
                        boxes = ocr.extract_with_boxes(img)
                        if boxes:
                            texts = [box['text'] for box in boxes]
                            translated_texts = []
                            for text in texts:
                                if self.cancel_flag.is_set():
                                    break
                                translated = self.translator.translate(
                                    text,
                                    self.source_lang,
                                    self.target_lang,
                                    self.context,
                                    self.translation_script,
                                    self.glossary
                                )
                                translated_texts.append(translated)
                            translated_img = overlay.overlay_text(img, boxes, translated_texts)
                            return f'page_{page_num}', translated_img
                        else:
                            return None, None
                    except Exception as e2:
                        self._log(f"Errore fallback OCR pagina {page_num + 1}: {e2}")
                        return None, None
            
            # Parallelizza il processing delle immagini
            max_workers = min(4, len(page_images))  # Max 4 thread per evitare rate limits
            images_start_progress = 70
            images_end_progress = 85
            total = len(page_images)
            completed = 0
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(process_page_image, (page_num, img)): page_num 
                          for page_num, img in page_images}
                
                for future in as_completed(futures):
                    if self.cancel_flag.is_set():
                        break
                    try:
                        key, translated_img = future.result()
                        if key and translated_img:
                            translated_images[key] = translated_img
                        completed += 1
                        # Progresso proporzionale: 70% -> 85%
                        progress = images_start_progress + (completed / total) * (images_end_progress - images_start_progress)
                        self._update_progress(f"Traduzione immagine {completed}/{total}...", progress)
                    except Exception as e:
                        page_num = futures[future]
                        self._log(f"Errore nel thread per pagina {page_num + 1}: {e}")
        
        return translated_images if translated_images else None
    
    def _improve_images(self) -> Optional[Dict]:
        """Migliora immagini esistenti (parallelizzato)"""
        if not self.improve_images:
            return None
        
        improved_images = {}
        images_data = self.extracted_data.get('images', [])
        
        # Funzione helper per processare una singola immagine
        def process_image_improvement(img_data):
            if isinstance(img_data, tuple):
                # Pagina PDF: (page_num, img)
                page_num, img = img_data
                key = f'page_{page_num}'
                display_name = f"pagina {page_num + 1}"
            else:
                # Immagine inline
                idx, img_data_dict = img_data
                if isinstance(img_data_dict, dict):
                    img = img_data_dict.get('image')
                else:
                    img = img_data_dict
                key = f'inline_{idx}'
                display_name = f"immagine {idx + 1}"
            
            if not img or self.cancel_flag.is_set():
                return None, None
            
            try:
                self._log(f"Miglioramento {display_name} (livello: {self.improve_level})...")
                
                improved_img = self.translator.improve_image(
                    img,
                    improve_level=self.improve_level,
                    context=self.context,
                    retry_callback=self._log
                )
                
                self._log(f"✓ {display_name.capitalize()} migliorata")
                return key, improved_img
                
            except Exception as e:
                self._log(f"Errore miglioramento {display_name}: {e}")
                # Fallback: mantieni originale
                return key, img
        
        # Per PDF scansionati, estrai immagini delle pagine
        if self.extracted_data.get('is_scanned') or not images_data:
            extractor = PDFExtractor(self.input_file)
            page_images = extractor.get_page_images()
            
            # Parallelizza il processing
            max_workers = min(3, len(page_images))  # Max 3 per miglioramento (più pesante)
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(process_image_improvement, (page_num, img)): page_num 
                          for page_num, img in page_images}
                
                completed = 0
                total = len(page_images)
                for future in as_completed(futures):
                    if self.cancel_flag.is_set():
                        break
                    try:
                        key, improved_img = future.result()
                        if key and improved_img:
                            improved_images[key] = improved_img
                        completed += 1
                        self._update_progress(f"Miglioramento immagine {completed}/{total}...", 75)
                    except Exception as e:
                        page_num = futures[future]
                        self._log(f"Errore nel thread per pagina {page_num + 1}: {e}")
        else:
            # Per immagini inline
            image_list = [(idx, img_data) for idx, img_data in enumerate(images_data)]
            
            # Parallelizza il processing
            max_workers = min(3, len(image_list))
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(process_image_improvement, img_data): idx 
                          for idx, img_data in enumerate(image_list)}
                
                for future in as_completed(futures):
                    if self.cancel_flag.is_set():
                        break
                    try:
                        key, improved_img = future.result()
                        if key and improved_img:
                            improved_images[key] = improved_img
                    except Exception as e:
                        idx = futures[future]
                        self._log(f"Errore nel thread per immagine {idx + 1}: {e}")
        
        return improved_images if improved_images else None
    
    def _generate_contextual_images(self) -> Optional[Dict]:
        """Genera immagini AI contestualizzate basate sul contenuto"""
        if not self.generate_images:
            return None
        
        generated_images = {}
        
        if self.generate_mode == "per_chapter":
            # Genera un'immagine per ogni capitolo/sezione
            self._log("Analisi struttura documento per identificare capitoli...")
            
            # Identifica capitoli/sezioni dal testo tradotto
            chapters = self._identify_chapters()
            
            self._log(f"Trovati {len(chapters)} capitoli/sezioni")
            
            # Raccogli immagini di riferimento una volta (condivise)
            reference_images = []
            images_data = self.extracted_data.get('images', [])
            if images_data:
                for img_data in images_data[:3]:  # Prendi prime 3 come riferimento
                    img = img_data.get('data')
                    if img and isinstance(img, Image.Image):
                        reference_images.append(img)
            
            # Funzione helper per generare immagine per un capitolo
            def generate_chapter_image(chapter_data):
                idx, chapter = chapter_data
                if self.cancel_flag.is_set():
                    return None
                
                chapter_title = chapter.get('title', f'Capitolo {idx + 1}')
                chapter_text = chapter.get('text', '')[:500]
                
                try:
                    self._log(f"Generazione immagine per: {chapter_title}...")
                    
                    # Genera prompt per l'immagine
                    image_prompt = f"{chapter_title}. {chapter_text}"
                    
                    generated_img = self.translator.generate_image_from_text(
                        image_prompt,
                        context=self.context,
                        style="professional",
                        retry_callback=self._log,
                        reference_images=reference_images if reference_images else None
                    )
                    
                    self._log(f"✓ Immagine generata per: {chapter_title}")
                    return {
                        'key': f'chapter_{idx}',
                        'image': generated_img,
                        'title': chapter_title,
                        'position': chapter.get('position', idx)
                    }
                except Exception as e:
                    self._log(f"Errore generazione immagine per {chapter_title}: {e}")
                    return None
            
            # Parallelizza la generazione (max 2 thread per evitare rate limits)
            max_workers = min(2, len(chapters))
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = {executor.submit(generate_chapter_image, (idx, chapter)): idx 
                          for idx, chapter in enumerate(chapters)}
                
                completed = 0
                total = len(chapters)
                # Progresso per generazione immagini: 85% -> 90%
                gen_start = 85
                gen_end = 90
                for future in as_completed(futures):
                    if self.cancel_flag.is_set():
                        break
                    try:
                        result = future.result()
                        if result:
                            generated_images[result['key']] = {
                                'image': result['image'],
                                'title': result['title'],
                                'position': result['position']
                            }
                        completed += 1
                        # Progresso proporzionale
                        progress = gen_start + (completed / total) * (gen_end - gen_start)
                        self._update_progress(f"Generazione immagine {completed}/{total}...", progress)
                    except Exception as e:
                        idx = futures[future]
                        self._log(f"Errore nel thread per generazione immagine capitolo {idx + 1}: {e}")
        
        elif self.generate_mode == "auto":
            # Il sistema decide quando generare immagini
            self._log("Analisi contenuto per determinare dove generare immagini...")
            
            # Analizza il testo per determinare punti chiave
            key_points = self._identify_key_points_for_images()
            
            self._log(f"Identificati {len(key_points)} punti chiave per immagini")
            
            for idx, point in enumerate(key_points):
                if self.cancel_flag.is_set():
                    break
                
                point_text = point.get('text', '')[:500]
                point_title = point.get('title', f'Sezione {idx + 1}')
                
                self._log(f"Generazione immagine automatica {idx + 1}: {point_title}...")
                self._update_progress(f"Generazione immagine {idx + 1}/{len(key_points)}...", 75)
                
                try:
                    # Raccogli immagini di riferimento dal documento originale per analisi stile
                    reference_images = []
                    images_data = self.extracted_data.get('images', [])
                    if images_data:
                        for img_data in images_data[:3]:  # Prendi prime 3 come riferimento
                            img = img_data.get('data')
                            if img and isinstance(img, Image.Image):
                                reference_images.append(img)
                    
                    generated_img = self.translator.generate_image_from_text(
                        point_text,
                        context=self.context,
                        style="professional",
                        retry_callback=self._log,
                        reference_images=reference_images if reference_images else None
                    )
                    
                    generated_images[f'auto_{idx}'] = {
                        'image': generated_img,
                        'title': point_title,
                        'position': point.get('position', idx)
                    }
                    self._log(f"✓ Immagine generata: {point_title}")
                except Exception as e:
                    self._log(f"Errore generazione immagine automatica {idx + 1}: {e}")
        
        return generated_images if generated_images else None
    
    def _generate_questions(self) -> Optional[Dict]:
        """Genera domande di verifica a fine capitolo"""
        if not self.add_questions:
            return None
        
        questions_content = {}
        chapters = self._identify_chapters()
        
        if not chapters:
            # Se non ci sono capitoli, genera domande per il documento completo
            full_text = ' '.join(self.translated_chunks)
            if full_text:
                self._log("Generazione domande per documento completo...")
                try:
                    questions = self.translator.generate_questions(
                        full_text,
                        questions_type=self.questions_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    questions_content['document'] = questions
                    self._log(f"✓ Domande generate per documento completo")
                except Exception as e:
                    self._log(f"Errore generazione domande: {e}")
        else:
            # Genera domande per ogni capitolo
            for idx, chapter in enumerate(chapters):
                if self.cancel_flag.is_set():
                    break
                
                chapter_title = chapter.get('title', f'Capitolo {idx + 1}')
                chapter_text = chapter.get('text', '')
                
                if not chapter_text:
                    continue
                
                self._log(f"Generazione domande per: {chapter_title}...")
                try:
                    questions = self.translator.generate_questions(
                        chapter_text,
                        questions_type=self.questions_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    questions_content[f'chapter_{idx}'] = {
                        'title': chapter_title,
                        'questions': questions,
                        'position': chapter.get('position', idx)
                    }
                    self._log(f"✓ Domande generate per: {chapter_title}")
                except Exception as e:
                    self._log(f"Errore generazione domande per {chapter_title}: {e}")
        
        return questions_content if questions_content else None
    
    def _generate_insights(self) -> Optional[Dict]:
        """Genera approfondimenti e note esplicative"""
        if not self.add_insights:
            return None
        
        insights_content = {}
        chapters = self._identify_chapters()
        
        if not chapters:
            # Se non ci sono capitoli, genera approfondimenti per il documento completo
            full_text = ' '.join(self.translated_chunks)
            if full_text:
                self._log("Generazione approfondimenti per documento completo...")
                try:
                    insights = self.translator.generate_insights(
                        full_text,
                        insights_type=self.insights_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    insights_content['document'] = insights
                    self._log(f"✓ Approfondimenti generati per documento completo")
                except Exception as e:
                    self._log(f"Errore generazione approfondimenti: {e}")
        else:
            # Genera approfondimenti per ogni capitolo
            for idx, chapter in enumerate(chapters):
                if self.cancel_flag.is_set():
                    break
                
                chapter_title = chapter.get('title', f'Capitolo {idx + 1}')
                chapter_text = chapter.get('text', '')
                
                if not chapter_text:
                    continue
                
                self._log(f"Generazione approfondimenti per: {chapter_title}...")
                try:
                    insights = self.translator.generate_insights(
                        chapter_text,
                        insights_type=self.insights_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    insights_content[f'chapter_{idx}'] = {
                        'title': chapter_title,
                        'insights': insights,
                        'position': chapter.get('position', idx)
                    }
                    self._log(f"✓ Approfondimenti generati per: {chapter_title}")
                except Exception as e:
                    self._log(f"Errore generazione approfondimenti per {chapter_title}: {e}")
        
        return insights_content if insights_content else None
    
    def _identify_chapters(self) -> List[Dict]:
        """Identifica capitoli/sezioni nel documento"""
        chapters = []
        
        # Usa la struttura originale se disponibile
        structure = self.extracted_data.get('structure', [])
        
        current_chapter = None
        current_text = []
        
        for item in structure:
            if item.get('type') == 'paragraph':
                text = item.get('text', '')
                
                # Rileva heading/titoli (euristiche)
                if len(text) < 200 and (text.isupper() or text.endswith(':')):
                    # Nuovo capitolo
                    if current_chapter:
                        chapters.append({
                            'title': current_chapter,
                            'text': ' '.join(current_text),
                            'position': len(chapters)
                        })
                    
                    current_chapter = text
                    current_text = []
                else:
                    current_text.append(text)
        
        # Aggiungi ultimo capitolo
        if current_chapter:
            chapters.append({
                'title': current_chapter,
                'text': ' '.join(current_text),
                'position': len(chapters)
            })
        
        # Se non trovati capitoli, dividi per paragrafi lunghi
        if not chapters:
            full_text = ' '.join(self.translated_chunks)
            paragraphs = full_text.split('\n\n')
            
            # Raggruppa paragrafi in sezioni
            section_size = max(3, len(paragraphs) // 5)  # Circa 5 sezioni
            for i in range(0, len(paragraphs), section_size):
                section_text = ' '.join(paragraphs[i:i+section_size])
                if section_text.strip():
                    chapters.append({
                        'title': f'Sezione {len(chapters) + 1}',
                        'text': section_text[:500],
                        'position': len(chapters)
                    })
        
        return chapters
    
    def _identify_key_points_for_images(self) -> List[Dict]:
        """Identifica punti chiave dove generare immagini automaticamente"""
        key_points = []
        
        # Analizza il testo tradotto per trovare concetti che beneficiano di immagini
        full_text = ' '.join(self.translated_chunks)
        
        # Cerca indicatori che suggeriscono bisogno di immagini
        indicators = [
            'diagramma', 'grafico', 'figura', 'immagine', 'schema', 'tabella',
            'processo', 'procedura', 'flusso', 'workflow', 'architettura',
            'concetto', 'idea', 'esempio', 'illustrazione'
        ]
        
        sentences = full_text.split('.')
        current_section = []
        
        for sentence in sentences:
            sentence_lower = sentence.lower()
            if any(indicator in sentence_lower for indicator in indicators):
                # Potrebbe beneficiare di un'immagine
                if current_section:
                    section_text = '. '.join(current_section)
                    key_points.append({
                        'title': f'Concetto chiave {len(key_points) + 1}',
                        'text': section_text[:500],
                        'position': len(key_points)
                    })
                    current_section = []
            
            current_section.append(sentence)
            if len(current_section) > 5:  # Limita dimensione sezione
                if current_section:
                    section_text = '. '.join(current_section)
                    key_points.append({
                        'title': f'Sezione {len(key_points) + 1}',
                        'text': section_text[:500],
                        'position': len(key_points)
                    })
                    current_section = []
        
        # Aggiungi ultima sezione
        if current_section:
            section_text = '. '.join(current_section)
            key_points.append({
                'title': f'Sezione {len(key_points) + 1}',
                'text': section_text[:500],
                'position': len(key_points)
            })
        
        # Limita a massimo 10 immagini
        return key_points[:10]
    
    def _rebuild_document(self, translated_images: Optional[Dict] = None, improved_images: Optional[Dict] = None, generated_images: Optional[Dict] = None, questions_content: Optional[Dict] = None, insights_content: Optional[Dict] = None) -> str:
        """Ricostruisce il documento tradotto"""
        # Genera nome file output
        if self.custom_filename:
            # Usa nome personalizzato
            from .utils import sanitize_filename
            ext_map = {
                'DOCX': '.docx',
                'PDF': '.pdf',
                'PPTX': '.pptx'
            }
            ext = ext_map.get(self.output_format.upper(), '.docx')
            # Rimuovi estensione se presente nel nome personalizzato
            custom_name = self.custom_filename.strip()
            if custom_name.endswith(ext):
                custom_name = custom_name[:-len(ext)]
            output_filename = sanitize_filename(custom_name + ext)
        else:
            # Usa nome automatico
            output_filename = generate_output_filename(
                self.input_file,
                self.source_lang,
                self.target_lang,
                self.output_format
            )
        
        # Crea cartella se non esiste
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self._log(f"📂 Cartella output: {self.output_dir}")
            self._log(f"📂 Cartella esiste: {self.output_dir.exists()}")
        except Exception as e:
            self._log(f"❌ ERRORE creazione cartella: {e}")
            raise
        
        output_path = self.output_dir / output_filename
        output_path_abs = output_path.resolve()
        
        self._log(f"💾 Salvataggio file in: {output_path_abs}")
        self._log(f"📄 Nome file: {output_filename}")
        
        # Ricostruisci in base al formato
        if self.output_format.upper() == 'DOCX':
            self._log(f"📋 Template selezionato: {self.template_name if self.template_name else 'Nessuno (formattazione originale)'}")
            if generated_images:
                self._log(f"🎨 Aggiungendo {len(generated_images)} immagini generate AI al documento")
            rebuilder = DOCXRebuilder(
                self.extracted_data, 
                ' '.join(self.translated_chunks),
                template_name=self.template_name
            )
            # Combina tutte le immagini (migliorate hanno priorità su tradotte)
            images_to_use = improved_images if improved_images else translated_images
            
            # Log verifica flusso immagini
            if images_to_use:
                self._log(f"[VERIFICA FLUSSO] Passando {len(images_to_use)} immagini al rebuilder DOCX")
                self._log(f"[VERIFICA FLUSSO] Chiavi immagini: {list(images_to_use.keys())}")
                # Verifica tipo immagini
                for key, img in list(images_to_use.items())[:3]:  # Prime 3 per log
                    img_type = type(img).__name__
                    if isinstance(img, Image.Image):
                        self._log(f"[VERIFICA FLUSSO] Immagine {key}: PIL.Image ({img.size})")
                    elif isinstance(img, bytes):
                        self._log(f"[VERIFICA FLUSSO] Immagine {key}: bytes ({len(img)} bytes)")
                    else:
                        self._log(f"[VERIFICA FLUSSO] Immagine {key}: {img_type}")
            else:
                self._log(f"[VERIFICA FLUSSO] Nessuna immagine da passare al rebuilder DOCX")
            
            rebuilder.rebuild(
                str(output_path), 
                translated_chunks=self.translated_chunks,
                remove_images=self.remove_images,
                translated_images=images_to_use,
                generated_images=generated_images,
                questions_content=questions_content,
                insights_content=insights_content
            )
        
        elif self.output_format.upper() == 'PDF':
            rebuilder = PDFRebuilder(self.extracted_data, ' '.join(self.translated_chunks))
            
            # Se abbiamo immagini tradotte di pagine, usale
            if translated_images and any(k.startswith('page_') for k in translated_images.keys()):
                # Ordina per numero pagina
                page_keys = sorted([k for k in translated_images.keys() if k.startswith('page_')], 
                                 key=lambda x: int(x.split('_')[1]))
                page_images = [translated_images[k] for k in page_keys]
                rebuilder.rebuild_from_images(str(output_path), page_images)
            else:
                rebuilder.rebuild(
                    str(output_path),
                    remove_images=self.remove_images
                )
        
        elif self.output_format.upper() == 'PPTX':
            rebuilder = PPTXRebuilder(self.extracted_data, ' '.join(self.translated_chunks))
            rebuilder.rebuild(
                str(output_path), 
                translated_chunks=self.translated_chunks,
                remove_images=self.remove_images,
                translated_images=translated_images
            )
        
        # Verifica che il file sia stato creato
        # Attendi un momento per assicurarsi che il file sia stato scritto
        import time
        time.sleep(0.5)
        
        if not output_path_abs.exists():
            if output_path_abs.parent.exists():
                files_in_dir = list(output_path_abs.parent.glob("*"))
                self._log(f"📋 File nella cartella ({len(files_in_dir)}):")
                for f in files_in_dir[:10]:
                    self._log(f"   - {f.name} ({f.stat().st_size} bytes)")
            
            error_msg = (
                f"File non creato!\n"
                f"Percorso tentato: {output_path_abs}\n"
                f"Cartella: {output_path_abs.parent}\n"
                f"Cartella esiste: {output_path_abs.parent.exists()}\n"
                f"Permessi scrittura: {os.access(output_path_abs.parent, os.W_OK) if output_path_abs.parent.exists() else 'N/A'}\n"
                f"Controlla i log per vedere i file nella cartella"
            )
            self._log(f"❌ ERRORE: {error_msg}")
            raise FileNotFoundError(error_msg)
        
        file_size = output_path_abs.stat().st_size
        self._log(f"✅ File salvato con successo!")
        self._log(f"📁 Percorso assoluto: {output_path_abs}")
        self._log(f"💾 Dimensione: {file_size} bytes ({file_size / 1024:.2f} KB)")
        self._log(f"📄 Nome file: {output_path_abs.name}")
        
        return str(output_path_abs)
    
    def _update_progress(self, step: str, progress: float):
        """Aggiorna progresso"""
        self.state.update_progress(step, progress)
        
        # Calcola tempo stimato
        estimated_time_remaining = None
        if self.start_time and progress > 0:
            current_time = datetime.now()
            elapsed_time = (current_time - self.start_time).total_seconds()
            
            # Calcola tempo stimato solo se il progresso è avanzato
            if progress > self.last_progress_value:
                # Usa media mobile per stabilità (considera ultimi 2 aggiornamenti)
                if self.last_progress_time and self.last_progress_value > 0:
                    # Calcola velocità basata su progresso recente
                    progress_delta = progress - self.last_progress_value
                    time_delta = (current_time - self.last_progress_time).total_seconds()
                    
                    if progress_delta > 0 and time_delta > 0:
                        # Velocità di progresso (percentuale per secondo)
                        progress_rate = progress_delta / time_delta
                        
                        if progress_rate > 0:
                            # Tempo rimanente = percentuale rimanente / velocità
                            remaining_progress = 100.0 - progress
                            estimated_seconds = remaining_progress / progress_rate
                            estimated_time_remaining = max(0, estimated_seconds)
                else:
                    # Prima stima basata su tempo totale
                    if progress > 1:  # Aspetta almeno 1% per avere stima più accurata
                        estimated_seconds = (elapsed_time / progress) * (100 - progress)
                        estimated_time_remaining = max(0, estimated_seconds)
            
            self.last_progress_time = current_time
            self.last_progress_value = progress
        
        if self.progress_callback:
            try:
                self.progress_callback(progress, step, estimated_time_remaining)
            except Exception as e:
                # Fallback per callback che non supportano tempo stimato
                try:
                    self.progress_callback(progress, step)
                except:
                    print(f"Errore callback progresso: {e}")
    
    def _log(self, message: str):
        """Log messaggio"""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'level': 'INFO',
            'message': message
        }
        self.log_entries.append(log_entry)
        
        if self.log_callback:
            try:
                self.log_callback(message)
            except Exception as e:
                print(f"Errore callback log: {e}")
        print(message)  # Fallback a console
    
    def _generate_log_file(self) -> str:
        """Genera file di log completo"""
        log_data = {
            'job_info': {
                'input_file': self.input_file,
                'source_lang': self.source_lang,
                'target_lang': self.target_lang,
                'output_format': self.output_format,
                'output_path': str(self.output_path) if self.output_path else None,
                'start_time': self.start_time.isoformat() if self.start_time else None,
                'end_time': self.end_time.isoformat() if self.end_time else None,
                'duration_seconds': (
                    round((self.end_time - self.start_time).total_seconds(), 2) 
                    if (self.start_time is not None and self.end_time is not None) 
                    else None
                )
            },
            'options': {
                'translate_images': self.translate_images,
                'remove_images': self.remove_images,
                'improve_images': self.improve_images,
                'improve_level': self.improve_level,
                'generate_images': self.generate_images,
                'generate_mode': self.generate_mode,
                'auto_ocr': self.auto_ocr,
                'has_context': bool(self.context),
                'has_translation_script': bool(self.translation_script),
                'glossary_rules_count': len(self.glossary)
            },
            'statistics': self.stats,
            'log_entries': self.log_entries,
            'errors': self.stats['errors']
        }
        
        # Genera nome file log
        if self.output_path:
            log_filename = Path(self.output_path).stem + "_log.json"
            log_path = self.output_dir / log_filename
        else:
            log_filename = f"translation_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            log_path = self.output_dir / log_filename
        
        # Salva log
        with open(log_path, 'w', encoding='utf-8') as f:
            json.dump(log_data, f, indent=2, ensure_ascii=False)
        
        return str(log_path)

