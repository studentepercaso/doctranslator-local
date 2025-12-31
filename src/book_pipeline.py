"""
Pipeline Book Mode: genera documenti in formato libro con rendering PDF avanzato
"""
import os
import json
from pathlib import Path
from typing import Optional, Dict, List, Callable
from datetime import datetime
import re

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

from .extractors import PDFExtractor, DOCXExtractor
from .openai_client import OpenAITranslator
from .chunking import TextChunker
from .ocr import TesseractOCR
from .renderers import PlaywrightPDFRenderer, LaTeXPDFRenderer, ReportLabPDFRenderer
from .template_manager import TemplateManager


class BookPipeline:
    """Pipeline per generazione documenti in formato libro"""
    
    def __init__(
        self,
        input_file: str,
        source_lang: str,
        target_lang: str,
        output_dir: str,
        template_name: str = "libro_semplificato",
        pdf_renderer: str = "playwright",
        provider: str = "openai",
        provider_api_key: Optional[str] = None,
        translate_images: bool = False,
        remove_images: bool = False,
        improve_images: bool = False,
        improve_images_level: str = "light",
        generate_images: bool = False,
        auto_ocr: bool = False,
        context: Optional[str] = None,
        translation_script: Optional[str] = None,
        add_questions: bool = False,
        questions_type: Optional[str] = None,
        add_insights: bool = False,
        insights_type: Optional[str] = None,
        progress_callback: Optional[Callable] = None,
        log_callback: Optional[Callable] = None
    ):
        self.input_file = input_file
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.output_dir = Path(output_dir)
        self.template_name = template_name
        self.pdf_renderer = pdf_renderer
        self.provider = provider
        self.provider_api_key = provider_api_key
        self.translate_images = translate_images
        self.remove_images = remove_images
        self.improve_images = improve_images
        self.improve_images_level = improve_images_level
        self.generate_images = generate_images
        self.auto_ocr = auto_ocr
        self.context = context
        self.translation_script = translation_script
        self.add_questions = add_questions
        self.questions_type = questions_type or "comprehensive"
        self.add_insights = add_insights
        self.insights_type = insights_type or "comprehensive"
        self.progress_callback = progress_callback
        self.log_callback = log_callback
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.translator = None
        self.extracted_data = None
        self.translated_text = ""
        self.images_data = {}
        self.questions_content = None
        self.insights_content = None
        
    def _log(self, message: str):
        """Log messaggio"""
        if self.log_callback:
            self.log_callback(message)
        else:
            print(f"[Book Pipeline] {message}")
    
    def _update_progress(self, message: str, percentage: float):
        """Aggiorna progresso"""
        if self.progress_callback:
            self.progress_callback(percentage, message, None)
    
    def run(self) -> Dict[str, str]:
        """
        Esegue pipeline completa Book Mode
        
        Returns:
            Dict con percorsi file generati: {"markdown": "...", "html": "...", "pdf": "..."}
        """
        try:
            # 1. Inizializzazione (0-5%)
            self._log("Inizializzazione Book Mode...")
            self._update_progress("Inizializzazione...", 0)
            
            # Verifica che il provider sia disponibile prima di inizializzare
            if self.provider == "gemini":
                try:
                    import google.generativeai as genai
                except ImportError:
                    raise ImportError(
                        "google-generativeai non è installato per il provider Gemini.\n\n"
                        "Installa con: pip install google-generativeai\n\n"
                        "Oppure seleziona un altro provider (OpenAI o DeepSeek) nella GUI."
                    )
            
            self.translator = OpenAITranslator(
                provider=self.provider,
                api_key=self.provider_api_key
            )
            
            # 2. Estrazione (5-15%)
            self._log("Estrazione contenuto...")
            self._update_progress("Estrazione contenuto...", 5)
            self.extracted_data = self._extract_content()
            
            # Estrai e salva immagini
            if not self.remove_images:
                self._log("Estrazione immagini...")
                self.images_data = self._extract_images()
            
            # 3. OCR se necessario (15-20%)
            if self.extracted_data.get('is_scanned'):
                self._log("Esecuzione OCR...")
                self._update_progress("OCR in corso...", 15)
                self._perform_ocr()
            
            # 4. Traduzione (20-60%)
            self._log("Traduzione contenuto...")
            self._update_progress("Traduzione in corso...", 20)
            self.translated_text = self._translate_content()
            
            # 4.3. Strutturazione intelligente del testo con AI (60-68%)
            self._log("Strutturazione testo con AI...")
            self._update_progress("Strutturazione intelligente...", 60)
            self.translated_text = self._structure_text_with_ai()
            
            # 4.5. Generazione contenuti aggiuntivi (domande e approfondimenti) (68-75%)
            content_start = 70
            if self.add_questions:
                self._log("Generazione domande a fine capitolo...")
                self._update_progress("Generazione domande...", content_start)
                self.questions_content = self._generate_questions()
                content_start += 2
            
            if self.add_insights:
                self._log("Generazione approfondimenti...")
                self._update_progress("Generazione approfondimenti...", content_start)
                self.insights_content = self._generate_insights()
                content_start += 2
            
            # 5. Generazione Markdown (75-80%)
            self._log("Generazione Markdown...")
            self._update_progress("Generazione Markdown...", content_start if (self.add_questions or self.add_insights) else 70)
            markdown_path = self._generate_markdown()
            
            # 5.5. Validazione pre-render: verifica che tutte le immagini esistano
            self._log("Validazione immagini pre-render...")
            self._validate_images_before_render(markdown_path)
            
            # 6. Generazione HTML (75-80%)
            self._log("Generazione HTML...")
            self._update_progress("Generazione HTML...", 75)
            html_path = self._generate_html(markdown_path)
            
            # 7. Render PDF (80-95%)
            self._log(f"Render PDF con {self.pdf_renderer}...")
            self._update_progress(f"Render PDF ({self.pdf_renderer})...", 80)
            pdf_path = self._render_pdf(markdown_path, html_path)
            
            # 8. Completamento (95-100%)
            self._log("Completamento...")
            self._update_progress("Completamento...", 95)
            self._save_log(markdown_path, html_path, pdf_path)
            
            self._update_progress("Completato!", 100)
            
            return {
                "markdown": str(markdown_path),
                "html": str(html_path),
                "pdf": str(pdf_path)
            }
            
        except Exception as e:
            self._log(f"Errore pipeline: {e}")
            raise
    
    def _extract_content(self) -> Dict:
        """Estrae contenuto dal file input"""
        input_path = Path(self.input_file)
        
        if input_path.suffix.lower() == '.pdf':
            extractor = PDFExtractor(self.input_file)
            return extractor.extract()
        elif input_path.suffix.lower() in ['.docx', '.doc']:
            extractor = DOCXExtractor(self.input_file)
            return extractor.extract()
        else:
            raise ValueError(f"Formato file non supportato: {input_path.suffix}")
    
    def _perform_ocr(self):
        """Esegue OCR su PDF scansionato"""
        if not self.extracted_data.get('is_scanned'):
            return
        
        ocr = TesseractOCR()
        page_images = self.extracted_data.get('page_images', [])
        
        for page_num, img in enumerate(page_images):
            text = ocr.extract_text(img)
            if text:
                self.extracted_data['text'] = self.extracted_data.get('text', '') + '\n\n' + text
    
    def _translate_content(self) -> str:
        """Traduce contenuto"""
        text = self.extracted_data.get('text', '')
        if not text:
            return ""
        
        # Chunking
        chunker = TextChunker(chunk_size=5000)
        chunks = chunker.chunk_text(text)
        
        translated_chunks = []
        total_chunks = len(chunks)
        
        for i, chunk in enumerate(chunks):
            progress = 20 + (i / total_chunks) * 50  # 20-70%
            self._update_progress(f"Traduzione chunk {i+1}/{total_chunks}...", progress)
            
            translated = self.translator.translate(
                text=chunk,
                source_lang=self.source_lang,
                target_lang=self.target_lang,
                context=self.context,
                translation_script=self.translation_script
            )
            # Assicura che translated sia una stringa (non una tuple)
            if isinstance(translated, (tuple, list)):
                # Se è una tuple/list, estrai solo la parte testuale
                translated = translated[-1] if len(translated) > 1 else str(translated[0]) if translated else ""
            translated_chunks.append(str(translated))
        
        # Ricostruisci testo
        reconstructed = chunker.reconstruct_text(translated_chunks)
        
        # PULIZIA FINALE: rimuovi eventuali tuple/liste residue
        if isinstance(reconstructed, (tuple, list)):
            reconstructed = ' '.join(str(item) for item in reconstructed if not isinstance(item, (int, float)))
        
        return str(reconstructed)
    
    def _structure_text_with_ai(self) -> str:
        """
        Usa AI per strutturare e formattare il testo tradotto.
        Trova paragrafi, titoli, capitoli, liste e li formatta in Markdown.
        """
        if not self.translated_text:
            return ""
        
        try:
            # Determina contesto basato sul template
            context_hints = {
                "libro_semplificato": "Documento didattico/libro di testo semplificato per studenti",
                "dispensa_formativa": "Dispensa formativa/materiale didattico per corsi",
                "manuale_tecnico": "Manuale tecnico/documentazione professionale"
            }
            context = context_hints.get(self.template_name, "Documento generico")
            
            if self.context:
                context = f"{context}. {self.context}"
            
            # Per testi molto lunghi, struttura in blocchi
            if len(self.translated_text) > 10000:
                self._log(f"Testo lungo ({len(self.translated_text)} caratteri), strutturazione in blocchi...")
                
                # Dividi in blocchi di ~8000 caratteri
                chunks = []
                current_chunk = ""
                for paragraph in self.translated_text.split('\n\n'):
                    if len(current_chunk) + len(paragraph) > 8000:
                        if current_chunk:
                            chunks.append(current_chunk)
                        current_chunk = paragraph
                    else:
                        current_chunk += "\n\n" + paragraph if current_chunk else paragraph
                if current_chunk:
                    chunks.append(current_chunk)
                
                structured_chunks = []
                for i, chunk in enumerate(chunks):
                    self._log(f"Strutturazione blocco {i+1}/{len(chunks)}...")
                    self._update_progress(f"Strutturazione blocco {i+1}/{len(chunks)}...", 60 + (i/len(chunks))*8)
                    
                    structured = self.translator.structure_text(
                        text=chunk,
                        target_lang=self.target_lang,
                        context=context,
                        retry_callback=self._log
                    )
                    structured_chunks.append(structured)
                
                result = "\n\n".join(structured_chunks)
            else:
                # Testo breve, struttura tutto in una volta
                result = self.translator.structure_text(
                    text=self.translated_text,
                    target_lang=self.target_lang,
                    context=context,
                    retry_callback=self._log
                )
            
            self._log(f"[OK] Testo strutturato: {len(result)} caratteri")
            return result
            
        except Exception as e:
            self._log(f"[WARN] Errore strutturazione AI: {e}. Uso testo non strutturato.")
            # Fallback: restituisci testo originale
            return self.translated_text
    
    def _extract_images(self) -> Dict:
        """Estrae immagini da extracted_data e le salva"""
        images_data = {}
        images_list = self.extracted_data.get('images', [])
        
        self._log(f"Estrazione immagini: trovate {len(images_list)} immagini in extracted_data")
        
        # Log dettagli formato immagini per debug
        if images_list:
            first_img = images_list[0]
            if isinstance(first_img, dict):
                img_type = first_img.get('type', 'unknown')
                has_data = 'data' in first_img and first_img.get('data') is not None
                position = first_img.get('position', 'N/A')
                self._log(f"Formato immagini: tipo={img_type}, ha_data={has_data}, position={position}")
        
        if not images_list:
            self._log("Nessuna immagine trovata in extracted_data")
            return images_data
        
        # Crea cartella per immagini (usa assets/ invece di images/)
        images_dir = self.output_dir / "assets"
        images_dir.mkdir(exist_ok=True)
        self._log(f"Cartella immagini: {images_dir}")
        
        for idx, img_info in enumerate(images_list):
            try:
                # Gestisci diversi formati di immagini
                img_data = None
                position = idx
                
                if isinstance(img_info, dict):
                    # Formato DOCX: {'type': 'inline', 'data': bytes, 'position': ...}
                    # Formato DOCX embedded: {'type': 'embedded', 'data': bytes, 'position': -1}
                    # Formato PPTX: {'slide': ..., 'data': PIL.Image}
                    img_data = img_info.get('data')
                    # Usa position se disponibile, altrimenti slide, altrimenti idx
                    position = img_info.get('position')
                    if position is None:
                        position = img_info.get('slide', idx)
                    # Se position è -1 (embedded senza posizione), usa idx per ordinamento
                    if position == -1:
                        position = idx + 1000  # Metti alla fine
                elif hasattr(img_info, 'save'):
                    # Formato diretto PIL.Image
                    img_data = img_info
                    position = idx
                else:
                    self._log(f"[WARN] Immagine {idx + 1}: formato non riconosciuto: {type(img_info)}")
                    continue
                
                if img_data:
                    # Converti bytes in PIL.Image se necessario
                    original_format = None
                    if isinstance(img_data, bytes):
                        from PIL import Image
                        import io
                        img_data = Image.open(io.BytesIO(img_data))
                        original_format = img_data.format
                        self._log(f"Immagine {idx + 1}: convertita da bytes a PIL.Image (formato: {original_format})")
                    elif hasattr(img_data, 'save'):
                        original_format = getattr(img_data, 'format', None)
                        self._log(f"Immagine {idx + 1}: già PIL.Image (formato: {original_format})")
                    else:
                        self._log(f"[WARN] Immagine {idx + 1}: tipo sconosciuto: {type(img_data)}")
                        continue
                    
                    # Converti formati problematici in PNG (WebP, BMP, TIFF, JFIF, etc.)
                    problematic_formats = {'WEBP', 'BMP', 'TIFF', 'TIF', 'JFIF', 'ICO', 'HEIC', 'HEIF'}
                    if original_format and original_format.upper() in problematic_formats:
                        self._log(f"Immagine {idx + 1}: conversione formato problematico {original_format} -> PNG")
                        # Converti in RGB se necessario (alcuni formati potrebbero essere in modalità diversa)
                        if img_data.mode not in ('RGB', 'RGBA', 'L', 'LA'):
                            img_data = img_data.convert('RGB')
                    
                    # Salva immagine con nome deterministico: fig_0001.png, fig_0002.png, ...
                    img_filename = f"fig_{idx + 1:04d}.png"
                    img_path = images_dir / img_filename
                    
                    if hasattr(img_data, 'save'):
                        # Migliora immagine se richiesto
                        if self.improve_images and self.translator:
                            try:
                                self._log(f"Miglioramento immagine {idx + 1} (livello: {self.improve_images_level})...")
                                img_data = self.translator.improve_image(
                                    image=img_data,
                                    improve_level=self.improve_images_level,
                                    context=self.context
                                )
                                self._log(f"[OK] Immagine {idx + 1} migliorata")
                            except Exception as e:
                                self._log(f"[WARN] Errore miglioramento immagine {idx + 1}: {e}")
                        
                        # Converti sempre in PNG (formato universale per LaTeX e Playwright)
                        # Salva come PNG (converte automaticamente se necessario)
                        img_data.save(img_path, format='PNG')
                        
                        images_data[f"fig_{idx + 1:04d}"] = {
                            'path': img_path,
                            'position': position,
                            'original_format': original_format
                        }
                        self._log(f"[OK] Immagine {idx + 1} salvata: {img_path} (formato originale: {original_format or 'N/A'}, posizione: {position})")
                    else:
                        self._log(f"[WARN] Immagine {idx + 1}: non ha metodo save()")
                else:
                    self._log(f"[WARN] Immagine {idx + 1}: 'data' è None o vuoto")
            except Exception as e:
                self._log(f"[ERROR] Errore estrazione immagine {idx}: {e}")
                import traceback
                self._log(f"Traceback: {traceback.format_exc()}")
        
        self._log(f"[OK] Estrazione completata: {len(images_data)} immagini salvate su {len(images_list)} trovate")
        
        # VALIDAZIONE CRITICA: verifica che la cartella assets/ esista e contenga file
        if images_data:
            assets_dir = self.output_dir / "assets"
            if not assets_dir.exists():
                self._log(f"[ERROR] ERRORE CRITICO: cartella assets/ non esiste dopo estrazione!")
                raise FileNotFoundError(f"Cartella assets/ non creata: {assets_dir}")
            
            # Conta file effettivamente salvati
            saved_files = list(assets_dir.glob("fig_*.png"))
            self._log(f"[OK] Validazione: {len(saved_files)} file PNG trovati in {assets_dir}")
            
            if len(saved_files) != len(images_data):
                self._log(f"[WARN] WARNING: {len(images_data)} immagini nella mappa ma {len(saved_files)} file salvati")
            
            # Log primi 5 path assoluti
            if saved_files:
                self._log(f"Prime 5 immagini salvate:")
                for img_file in saved_files[:5]:
                    self._log(f"  - {img_file.resolve()}")
        else:
            self._log("[WARN] Nessuna immagine estratta - cartella assets/ potrebbe non essere necessaria")
        
        return images_data
    
    def _generate_markdown(self) -> Path:
        """Genera file Markdown dal testo tradotto con immagini nelle posizioni corrette"""
        markdown_path = self.output_dir / "book.md"
        
        # Converti testo in Markdown con formattazione
        markdown_content = self._text_to_markdown(self.translated_text)
        
        # NORMALIZZAZIONE PARAGRAFI: rimuovi \n\n letterali e normalizza
        markdown_content = self._normalize_paragraphs(markdown_content)
        
        # Inserisci immagini nel Markdown nelle posizioni corrette
        self._log(f"Verifica immagini per Markdown: images_data={len(self.images_data) if self.images_data else 0}, remove_images={self.remove_images}")
        
        if self.images_data and not self.remove_images:
            # Ordina immagini per posizione (quelle con position=-1 o negative vanno alla fine)
            images_list = sorted(
                self.images_data.items(), 
                key=lambda x: (x[1].get('position', 9999) if x[1].get('position', 9999) >= 0 else 9999, x[0])
            )
            
            if not images_list:
                self._log("[WARN] Nessuna immagine da inserire (lista vuota)")
            else:
                self._log(f"Inserimento {len(images_list)} immagini nel Markdown...")
                # Log posizioni per debug
                positions = [img[1].get('position', -1) for img in images_list]
                self._log(f"Posizioni immagini: {positions[:10]}...")  # Mostra prime 10
                
                # Dividi il contenuto in paragrafi (mantieni separatori per liste)
                # Usa split più intelligente per preservare liste e formattazione
                paragraphs = []
                current_para = []
                for line in markdown_content.split('\n'):
                    line_stripped = line.strip()
                    if not line_stripped:
                        if current_para:
                            paragraphs.append('\n'.join(current_para))
                            current_para = []
                    elif line_stripped.startswith(('#', '-', '*')) or (line_stripped and line_stripped[0].isdigit() and '.' in line_stripped[:3]):
                        # Se è un titolo o elemento lista, aggiungi al paragrafo corrente
                        current_para.append(line)
                    else:
                        if current_para:
                            paragraphs.append('\n'.join(current_para))
                            current_para = []
                        current_para.append(line)
                if current_para:
                    paragraphs.append('\n'.join(current_para))
                
                new_paragraphs = []
                image_idx = 0
                
                # Inserisci immagini distribuite nel documento
                for para_idx, para in enumerate(paragraphs):
                    new_paragraphs.append(para)
                    
                    # Inserisci immagine dopo titoli h1, dopo gruppi di liste, o ogni 4 paragrafi
                    insert_here = False
                    
                    # Dopo titoli principali (h1)
                    if para.strip().startswith('# ') and not para.strip().startswith('##'):
                        if image_idx < len(images_list):
                            insert_here = True
                    # Dopo gruppi di liste (se il paragrafo contiene più di 3 elementi lista)
                    elif para.count('\n- ') >= 3 or para.count('\n* ') >= 3:
                        if image_idx < len(images_list):
                            insert_here = True
                    # Distribuzione: ogni 4 paragrafi (ridotto da 5 per distribuzione migliore)
                    elif para_idx > 0 and para_idx % 4 == 0 and image_idx < len(images_list):
                        insert_here = True
                    
                    if insert_here:
                        img_key, img_info = images_list[image_idx]
                        img_path = img_info['path']
                        rel_path = img_path.relative_to(self.output_dir)
                        # Normalizza: usa assets/ invece di images/
                        rel_path_str = str(rel_path).replace('\\', '/')
                        # Se il path contiene "images/", convertilo in "assets/"
                        if 'images/' in rel_path_str:
                            rel_path_str = rel_path_str.replace('images/', 'assets/')
                        new_paragraphs.append(f"\n\n![Immagine]({rel_path_str})\n")
                        self._log(f"Immagine {image_idx + 1}/{len(images_list)} inserita dopo paragrafo {para_idx}: {rel_path_str}")
                        image_idx += 1
                
                # Aggiungi immagini rimanenti alla fine
                if image_idx < len(images_list):
                    self._log(f"Aggiunta {len(images_list) - image_idx} immagini rimanenti alla fine")
                    for i in range(image_idx, len(images_list)):
                        img_key, img_info = images_list[i]
                        img_path = img_info['path']
                        # Usa sempre path relativo normalizzato: assets/fig_XXXX.png
                        rel_path_str = f"assets/{img_path.name}"
                        new_paragraphs.append(f"\n\n![Immagine]({rel_path_str})\n")
                        self._log(f"Immagine {i + 1}/{len(images_list)} aggiunta alla fine: {rel_path_str}")
                
                # Unisci paragrafi preservando le liste
                markdown_content = '\n\n'.join(new_paragraphs)
                # Rimuovi doppi newline eccessivi ma mantieni separazione liste
                markdown_content = re.sub(r'\n{4,}', '\n\n\n', markdown_content)
                self._log(f"[OK] Markdown con {len(images_list)} immagini generato")
        
        # Normalizza tutti i link immagini nel Markdown: assicura che puntino a assets/fig_XXXX.png
        markdown_content = self._normalize_image_links(markdown_content)
        
        # Aggiungi domande e approfondimenti se presenti
        if self.questions_content:
            self._log("Aggiunta domande al Markdown...")
            markdown_content += "\n\n---\n\n## Domande di Verifica\n\n"
            markdown_content += self._format_questions(self.questions_content)
        
        if self.insights_content:
            self._log("Aggiunta approfondimenti al Markdown...")
            markdown_content += "\n\n---\n\n## Approfondimenti\n\n"
            markdown_content += self._format_insights(self.insights_content)
        
        # Aggiungi domande e approfondimenti se presenti
        if self.questions_content:
            self._log("Aggiunta domande al Markdown...")
            markdown_content += "\n\n---\n\n## Domande di Verifica\n\n"
            markdown_content += self._format_questions(self.questions_content)
        
        if self.insights_content:
            self._log("Aggiunta approfondimenti al Markdown...")
            markdown_content += "\n\n---\n\n## Approfondimenti\n\n"
            markdown_content += self._format_insights(self.insights_content)
        
        # PULIZIA FINALE: rimuovi eventuali wrapper code block prima di salvare
        markdown_content = self._clean_markdown_code_blocks(markdown_content)
        
        markdown_path.write_text(markdown_content, encoding='utf-8')
        self._log(f"Markdown salvato: {markdown_path}")
        
        return markdown_path
    
    def _text_to_markdown(self, text: str) -> str:
        """Converte testo in Markdown con formattazione migliorata"""
        import re
        
        # PULIZIA CRITICA: rimuovi tuple, liste, frammenti residui
        text = self._sanitize_text(text)
        
        lines = []
        paragraphs = text.split('\n\n')
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            # Gestisci liste multiple (più elementi lista nello stesso paragrafo)
            if '\n•' in para or '\n-' in para or '\n*' in para:
                # Dividi in righe e processa ogni elemento lista
                para_lines = para.split('\n')
                for line in para_lines:
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith(('•', '-', '*')):
                        cleaned = line[1:].strip()
                        lines.append(f"- {cleaned}")
                    else:
                        lines.append(line)
                lines.append("")
                continue
            
            # PULIZIA: rimuovi heading doppi già presenti PRIMA di processare
            para = re.sub(r'^#\s+#+\s+', lambda m: '#' * (len(m.group(0).strip()) - 1) + ' ', para)
            para = re.sub(r'^#\s+##\s+', '## ', para)
            para = re.sub(r'^#\s+###\s+', '### ', para)
            
            # Se inizia già con heading Markdown, usa quello (dopo pulizia)
            if para.startswith('#'):
                # Conta quanti # ci sono
                heading_level = len(para) - len(para.lstrip('#'))
                if heading_level > 0 and heading_level <= 6:
                    # Rimuovi spazi extra dopo #
                    para = re.sub(r'^#+\s+', lambda m: m.group(0).rstrip() + ' ', para, count=1)
                    lines.append(para)
                    lines.append("")
                    continue
            
            # Riconosci titoli principali (CAPITOLO, Capitolo, etc.)
            para_upper = para.upper()
            if (para_upper.startswith(('CAPITOLO', 'CHAPTER', 'PARTE', 'PART', 'SEZIONE', 'SECTION')) or
                (len(para) < 100 and (para.isupper() or para.endswith(':')))):
                lines.append(f"# {para}")
            # Riconosci sottotitoli (inizia con maiuscola, breve, potrebbe essere un titolo)
            elif (len(para) < 150 and 
                  para[0].isupper() and 
                  not para.endswith(('.', '!', '?')) and
                  not para.startswith(('•', '-', '*', '1.', '2.', '3.', '4.', '5.'))):
                # Verifica se sembra un titolo (non una frase completa)
                words = para.split()
                if len(words) < 10:  # Titoli sono generalmente brevi
                    lines.append(f"## {para}")
                else:
                    lines.append(para)
            elif para.startswith(('•', '-', '*')):
                # Gestisci liste con bullet points, mantenendo la formattazione
                cleaned = para[1:].strip()
                # Mantieni grassetto (**text**) e altri formati Markdown
                lines.append(f"- {cleaned}")
            else:
                lines.append(para)
            lines.append("")
        
        return '\n'.join(lines)
    
    def _generate_html(self, markdown_path: Path) -> Path:
        """Genera HTML da Markdown con template CSS"""
        html_path = self.output_dir / "book.html"
        
        # Leggi Markdown
        markdown_content = markdown_path.read_text(encoding='utf-8')
        
        # PULIZIA CRITICA: rimuovi wrapper code block se presenti
        # L'AI a volte restituisce il Markdown dentro ```markdown ... ```
        markdown_content = self._clean_markdown_code_blocks(markdown_content)
        
        # Converti Markdown -> HTML con supporto tabelle e headings
        if MarkdownIt is None:
            raise ImportError("markdown-it-py non è installato. Installa con: pip install markdown-it-py")
        
        # Abilita estensioni: tabelle, fenced code, strikethrough
        try:
            # Prova con estensioni comuni (tabelle, strikethrough)
            md = MarkdownIt("commonmark").enable(['table', 'strikethrough'])
            self._log("MarkdownIt: estensioni tabelle e strikethrough abilitate")
        except Exception as e:
            # Fallback se le estensioni non sono disponibili
            self._log(f"Warning: estensioni Markdown non disponibili: {e}, uso base")
            md = MarkdownIt()
        
        html_body = md.render(markdown_content)
        
        # Verifica immagini nel Markdown prima della conversione
        img_markdown_count = markdown_content.count('![')
        self._log(f"Immagini nel Markdown (sintassi ![): {img_markdown_count}")
        
        # Verifica immagini nell'HTML dopo conversione
        img_html_before = html_body.count('<img')
        self._log(f"Immagini nell'HTML dopo conversione Markdown: {img_html_before}")
        
        # Post-processing: converti box didattici e figure
        html_body = self._post_process_html(html_body)
        
        # Normalizza path immagini: converti images/ in assets/ nell'HTML
        html_body = re.sub(r'src=["\']images/([^"\']+)["\']', r'src="assets/\1"', html_body)
        
        # Per Playwright, usa path relativi invece di base64 (funziona meglio con file://)
        html_body = self._fix_image_paths(html_body, use_relative_paths=True)
        
        # Carica template CSS
        css_path = Path(__file__).parent.parent / "templates" / self.template_name / "template.css"
        css_content = ""
        if css_path.exists():
            css_content = css_path.read_text(encoding='utf-8')
        else:
            self._log(f"Warning: CSS template non trovato: {css_path}")
        
        # Aggiungi CSS minimo richiesto se mancante
        css_minimo = """
/* CSS minimo richiesto per Book Mode */
h1 { page-break-before: always; }
h2 { page-break-after: avoid; }
h3 { page-break-after: avoid; }
figure { text-align: center; margin: 24px 0; }
img { max-width: 80%; height: auto; display: block; margin: 0 auto; }
.box { padding: 12px; border-left: 4px solid; margin: 16px 0; }
.box.note { background-color: #e3f2fd; border-left-color: #2196f3; }
.box.warning { background-color: #fff3e0; border-left-color: #ff9800; }
.box.example { background-color: #f3e5f5; border-left-color: #9c27b0; }
"""
        # Verifica se il CSS minimo è già presente
        if 'page-break-before: always' not in css_content:
            css_content = css_minimo + "\n" + css_content
            self._log("CSS minimo aggiunto al template")
        
        # Costruisci HTML completo
        html_full = f"""<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Book Document</title>
    <style>
{css_content}
    </style>
</head>
<body>
{html_body}
</body>
</html>"""
        
        html_path.write_text(html_full, encoding='utf-8')
        html_path_absolute = html_path.resolve()
        self._log(f"HTML salvato: {html_path}")
        self._log(f"HTML path assoluto: {html_path_absolute}")
        self._log(f"HTML URI: {html_path_absolute.as_uri()}")
        
        # Log directory immagini per debug
        assets_dir = self.output_dir / "assets"
        if assets_dir.exists():
            img_files = list(assets_dir.glob("*.png")) + list(assets_dir.glob("*.jpg")) + list(assets_dir.glob("*.jpeg"))
            self._log(f"Immagini in assets/: {len(img_files)}")
            if img_files:
                self._log(f"Prime 5 immagini: {[f.name for f in img_files[:5]]}")
        
        return html_path
    
    def _post_process_html(self, html: str) -> str:
        """Post-processing HTML per box didattici, figure e normalizzazione paragrafi"""
        import re
        
        # NORMALIZZAZIONE: Rimuovi \n\n letterali dentro <p> (devono diventare paragrafi separati)
        # Pattern: <p>testo\n\ntesto</p> -> <p>testo</p><p>testo</p>
        def split_paragraphs(match):
            p_content = match.group(1)
            # Dividi su \n\n
            parts = p_content.split('\n\n')
            if len(parts) > 1:
                # Crea paragrafi separati
                return ''.join(f'<p>{part.strip()}</p>' for part in parts if part.strip())
            return match.group(0)
        
        # Applica solo se il paragrafo è molto lungo (probabilmente contiene \n\n letterali)
        html = re.sub(r'<p>([^<]{200,})</p>', split_paragraphs, html, flags=re.DOTALL)
        
        # Converti blockquote in box didattici
        # Pattern: > **Nota didattica:** ... -> <div class="box note">...</div>
        html = re.sub(
            r'<blockquote>\s*<p><strong>Nota didattica:</strong>\s*(.*?)</p>\s*</blockquote>',
            r'<div class="box note">\1</div>',
            html,
            flags=re.DOTALL | re.IGNORECASE
        )
        
        html = re.sub(
            r'<blockquote>\s*<p><strong>Attenzione:</strong>\s*(.*?)</p>\s*</blockquote>',
            r'<div class="box warning">\1</div>',
            html,
            flags=re.DOTALL | re.IGNORECASE
        )
        
        html = re.sub(
            r'<blockquote>\s*<p><strong>Esempio:</strong>\s*(.*?)</p>\s*</blockquote>',
            r'<div class="box example">\1</div>',
            html,
            flags=re.DOTALL | re.IGNORECASE
        )
        
        # Converti immagini in figure con figcaption
        # Pattern: <p><img alt="..." src="..."></p> -> <figure><img><figcaption>...</figcaption></figure>
        html = re.sub(
            r'<p><img alt="([^"]*)" src="([^"]*)"[^>]*></p>',
            r'<figure><img src="\2" alt="\1"><figcaption>\1</figcaption></figure>',
            html
        )
        
        # Gestisci anche immagini standalone (senza <p> wrapper)
        html = re.sub(
            r'(?<!<figure>)<img alt="([^"]+)" src="([^"]*)"[^>]*>(?!</figcaption>)',
            lambda m: f'<figure><img src="{m.group(2)}" alt="{m.group(1)}"><figcaption>{m.group(1)}</figcaption></figure>' if m.group(1) and m.group(1) != 'Immagine' else f'<img src="{m.group(2)}" alt="{m.group(1)}">',
            html
        )
        
        # Migliora formattazione liste: assicura che le liste abbiano spaziatura corretta
        # Aggiungi classe alle liste per styling
        html = re.sub(
            r'<ul>',
            r'<ul class="book-list">',
            html
        )
        html = re.sub(
            r'<ol>',
            r'<ol class="book-list">',
            html
        )
        
        # Assicura che gli elementi lista abbiano spaziatura
        html = re.sub(
            r'<li>',
            r'<li style="margin-bottom: 0.5em;">',
            html
        )
        
        return html
    
    def _fix_image_paths(self, html: str, use_relative_paths: bool = False) -> str:
        """
        Converte immagini in base64 inline O usa path relativi per Playwright
        
        Args:
            html: HTML da processare
            use_relative_paths: Se True, usa path relativi invece di base64 (per Playwright con file://)
        """
        import re
        import base64
        
        # Conta immagini prima della conversione
        img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
        img_matches_before = re.findall(img_pattern, html)
        self._log(f"Immagini trovate nell'HTML da convertire: {len(img_matches_before)}")
        if img_matches_before:
            self._log(f"Percorsi immagini: {img_matches_before[:3]}...")  # Mostra primi 3
        
        converted_count = 0
        failed_count = 0
        
        # Trova tutti i tag img con src
        def replace_image_path(match):
            nonlocal converted_count, failed_count
            img_tag = match.group(0)
            src_match = re.search(r'src=["\']([^"\']+)["\']', img_tag)
            if src_match:
                rel_path = src_match.group(1)
                # Se è già base64 o URL, lascia così
                if rel_path.startswith(('data:', 'http://', 'https://')):
                    return img_tag
                
                # Percorso relativo - convertilo in base64
                try:
                    # Normalizza sempre il percorso (rimuovi ./ se presente)
                    clean_path = rel_path.lstrip('./')
                    
                    # Prova prima come percorso relativo
                    img_path = (self.output_dir / rel_path).resolve()
                    
                    # Se non esiste, prova con il percorso pulito
                    if not img_path.exists():
                        img_path = (self.output_dir / clean_path).resolve()
                    
                    # Se ancora non esiste, prova nella cartella assets/ (normalizzato da images/)
                    if not img_path.exists():
                        # Prova prima con assets/
                        img_path = (self.output_dir / "assets" / Path(rel_path).name).resolve()
                        # Se non esiste, prova anche con images/ (per retrocompatibilità)
                        if not img_path.exists():
                            img_path = (self.output_dir / "images" / Path(rel_path).name).resolve()
                    
                    if img_path.exists():
                        if use_relative_paths:
                            # Usa path relativo (funziona con file:// in Playwright)
                            # Normalizza: assicura che inizi con assets/
                            clean_path_normalized = clean_path if clean_path.startswith('assets/') else f"assets/{Path(clean_path).name}"
                            new_src = f'src="{clean_path_normalized}"'
                            img_tag = re.sub(r'src=["\'][^"\']+["\']', new_src, img_tag)
                            converted_count += 1
                            self._log(f"[OK] Immagine path relativo: {rel_path} -> {clean_path_normalized} (file: {img_path.name}, size: {img_path.stat().st_size} bytes)")
                        else:
                            # Converti in base64 (fallback per altri renderer)
                            img_data = img_path.read_bytes()
                            img_base64 = base64.b64encode(img_data).decode('utf-8')
                            
                            # Determina tipo MIME dall'estensione
                            ext = img_path.suffix.lower()
                            mime_types = {
                                '.png': 'image/png',
                                '.jpg': 'image/jpeg',
                                '.jpeg': 'image/jpeg',
                                '.gif': 'image/gif',
                                '.webp': 'image/webp'
                            }
                            mime_type = mime_types.get(ext, 'image/png')
                            
                            # Sostituisci con data URI
                            data_uri = f"data:{mime_type};base64,{img_base64}"
                            new_src = f'src="{data_uri}"'
                            img_tag = re.sub(r'src=["\'][^"\']+["\']', new_src, img_tag)
                            converted_count += 1
                            self._log(f"[OK] Immagine convertita in base64: {rel_path} -> {img_path.name} ({len(img_data)} bytes)")
                        return img_tag
                    else:
                        failed_count += 1
                        self._log(f"✗ Immagine non trovata: {rel_path} (provato: {img_path})")
                        return img_tag
                except Exception as e:
                    failed_count += 1
                    self._log(f"✗ Errore conversione immagine {rel_path}: {e}")
                    return img_tag
            return img_tag
        
        # Trova tutti i tag img e sostituisci i percorsi con base64
        img_tags_before = len(re.findall(r'<img[^>]+>', html))
        self._log(f"Tag <img> trovati nell'HTML prima della conversione: {img_tags_before}")
        html = re.sub(r'<img[^>]+src=["\'][^"\']+["\'][^>]*>', replace_image_path, html)
        
        # Verifica risultato
        img_tags_after = len(re.findall(r'<img[^>]+>', html))
        img_base64_count = html.count('data:image')
        self._log(f"Tag <img> dopo conversione: {img_tags_after}, immagini base64: {img_base64_count}")
        self._log(f"Riepilogo conversione: {converted_count} convertite, {failed_count} fallite")
        
        # Conta immagini convertite
        img_count_base64 = len(re.findall(r'<img[^>]+src=["\']data:image', html))
        img_count_total = len(re.findall(r'<img[^>]+>', html))
        
        self._log(f"Immagini trovate in HTML: {img_count_total} (prima: {img_tags_before})")
        if img_count_base64 > 0:
            self._log(f"[OK] {img_count_base64} immagini convertite in base64 (inline)")
        if img_count_total > img_count_base64:
            self._log(f"[WARN] {img_count_total - img_count_base64} immagini non convertite")
        
        return html
    
    def _render_pdf(self, markdown_path: Path, html_path: Path) -> Path:
        """Renderizza PDF usando il renderer selezionato"""
        pdf_path = self.output_dir / "book.pdf"
        
        # Se il file esiste ed è bloccato, usa un nome alternativo
        if pdf_path.exists():
            try:
                # Prova ad aprire il file in scrittura per verificare se è bloccato
                with open(pdf_path, 'r+b'):
                    pass
            except PermissionError:
                # File è bloccato, usa nome alternativo con timestamp
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                pdf_path = self.output_dir / f"book_{timestamp}.pdf"
                self._log(f"File book.pdf è aperto, uso nome alternativo: {pdf_path.name}")
        
        try:
            if self.pdf_renderer == "playwright":
                if not PlaywrightPDFRenderer.check_playwright_available():
                    raise RuntimeError("Playwright non disponibile")
                if not PlaywrightPDFRenderer.check_chromium_installed():
                    raise RuntimeError("Chromium non installato")
                
                # Usa template per margini
                template_config = TemplateManager.TEMPLATES.get(self.template_name, {})
                margins = template_config.get('margins', {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5})
                # Converti da punti a cm
                margins_cm = {k: v / 28.35 for k, v in margins.items()}
                
                css_path = Path(__file__).parent.parent / "templates" / self.template_name / "template.css"
                
                try:
                    PlaywrightPDFRenderer.render(
                        html_path=str(html_path),
                        css_path=str(css_path) if css_path.exists() else None,
                        output_path=str(pdf_path),
                        page_size=template_config.get('page_size', 'A4'),
                        margins=margins_cm
                    )
                except PermissionError as e:
                    # File è bloccato, prova con nome alternativo
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    pdf_path = self.output_dir / f"book_{timestamp}.pdf"
                    self._log(f"[WARN] File PDF bloccato, uso nome alternativo: {pdf_path.name}")
                    self._log("💡 Suggerimento: Chiudi il file PDF se è aperto in un visualizzatore")
                    PlaywrightPDFRenderer.render(
                        html_path=str(html_path),
                        css_path=str(css_path) if css_path.exists() else None,
                        output_path=str(pdf_path),
                        page_size=template_config.get('page_size', 'A4'),
                        margins=margins_cm
                    )
                
            elif self.pdf_renderer == "latex":
                if not LaTeXPDFRenderer.check_available():
                    raise RuntimeError("Pandoc non disponibile")
                
                # CRITICO: passa working_dir per risolvere path relativi assets/
                LaTeXPDFRenderer.render(
                    markdown_path=str(markdown_path),
                    output_path=str(pdf_path),
                    template_name=self.template_name,
                    working_dir=str(self.output_dir)  # Usa output_dir come cwd
                )
                
            elif self.pdf_renderer == "reportlab":
                template_config = TemplateManager.TEMPLATES.get(self.template_name, {})
                margins = template_config.get('margins', {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5})
                margins_cm = {k: v / 28.35 for k, v in margins.items()}
                
                ReportLabPDFRenderer.render(
                    markdown_path=str(markdown_path),
                    output_path=str(pdf_path),
                    page_size=template_config.get('page_size', 'A4'),
                    margins=margins_cm
                )
            else:
                raise ValueError(f"Renderer sconosciuto: {self.pdf_renderer}")
            
            self._log(f"PDF generato: {pdf_path}")
            return pdf_path
            
        except PermissionError as e:
            # File è bloccato, prova con nome alternativo
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            pdf_path = self.output_dir / f"book_{timestamp}.pdf"
            self._log(f"[WARN] File PDF bloccato (aperto in altro programma), uso nome alternativo: {pdf_path.name}")
            self._log("💡 Suggerimento: Chiudi il file PDF se è aperto in un visualizzatore")
            
            # Riprova con nome alternativo
            try:
                if self.pdf_renderer == "playwright":
                    template_config = TemplateManager.TEMPLATES.get(self.template_name, {})
                    margins = template_config.get('margins', {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5})
                    margins_cm = {k: v / 28.35 for k, v in margins.items()}
                    css_path = Path(__file__).parent.parent / "templates" / self.template_name / "template.css"
                    PlaywrightPDFRenderer.render(
                        html_path=str(html_path),
                        css_path=str(css_path) if css_path.exists() else None,
                        output_path=str(pdf_path),
                        page_size=template_config.get('page_size', 'A4'),
                        margins=margins_cm
                    )
                else:
                    raise e
            except Exception as e2:
                raise RuntimeError(f"Errore generazione PDF: {e2}. Assicurati che il file non sia aperto in un altro programma.")
        except Exception as e:
            self._log(f"Errore render {self.pdf_renderer}: {e}")
            
            # Catena di fallback intelligente: Playwright -> ReportLab
            fallback_renderers = []
            
            # Se non siamo già su Playwright, provalo prima (qualità migliore)
            if self.pdf_renderer != "playwright":
                if PlaywrightPDFRenderer.check_playwright_available() and PlaywrightPDFRenderer.check_chromium_installed():
                    fallback_renderers.append("playwright")
            
            # ReportLab è sempre disponibile come ultima risorsa
            if self.pdf_renderer != "reportlab":
                fallback_renderers.append("reportlab")
            
            for fallback_renderer in fallback_renderers:
                self._log(f"Tentativo fallback su {fallback_renderer}...")
                try:
                    template_config = TemplateManager.TEMPLATES.get(self.template_name, {})
                    margins = template_config.get('margins', {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5})
                    margins_cm = {k: v / 28.35 for k, v in margins.items()}
                    
                    if fallback_renderer == "playwright":
                        css_path = Path(__file__).parent.parent / "templates" / self.template_name / "template.css"
                        PlaywrightPDFRenderer.render(
                            html_path=str(html_path),
                            css_path=str(css_path) if css_path.exists() else None,
                            output_path=str(pdf_path),
                            page_size=template_config.get('page_size', 'A4'),
                            margins=margins_cm
                        )
                    else:  # reportlab
                        ReportLabPDFRenderer.render(
                            markdown_path=str(markdown_path),
                            output_path=str(pdf_path),
                            page_size=template_config.get('page_size', 'A4'),
                            margins=margins_cm
                        )
                    
                    self._log(f"Fallback {fallback_renderer} riuscito")
                    return pdf_path
                except PermissionError:
                    # File bloccato, usa nome alternativo
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    pdf_path = self.output_dir / f"book_{timestamp}.pdf"
                    self._log(f"[WARN] File PDF bloccato, uso nome alternativo: {pdf_path.name}")
                    try:
                        if fallback_renderer == "playwright":
                            css_path = Path(__file__).parent.parent / "templates" / self.template_name / "template.css"
                            PlaywrightPDFRenderer.render(
                                html_path=str(html_path),
                                css_path=str(css_path) if css_path.exists() else None,
                                output_path=str(pdf_path),
                                page_size=template_config.get('page_size', 'A4'),
                                margins=margins_cm
                            )
                        else:
                            ReportLabPDFRenderer.render(
                                markdown_path=str(markdown_path),
                                output_path=str(pdf_path),
                                page_size=template_config.get('page_size', 'A4'),
                                margins=margins_cm
                            )
                        self._log(f"Fallback {fallback_renderer} riuscito con nome alternativo")
                        return pdf_path
                    except Exception:
                        continue  # Prova prossimo fallback
                except Exception as e2:
                    self._log(f"Fallback {fallback_renderer} fallito: {e2}")
                    continue  # Prova prossimo fallback
            
            # Se tutti i fallback falliscono, rilancia l'errore originale
            raise
    
    def _save_log(self, markdown_path: Path, html_path: Path, pdf_path: Path):
        """Salva log JSON con informazioni generazione"""
        log_data = {
            "timestamp": datetime.now().isoformat(),
            "input_file": self.input_file,
            "template": self.template_name,
            "pdf_renderer": self.pdf_renderer,
            "output_files": {
                "markdown": str(markdown_path),
                "html": str(html_path),
                "pdf": str(pdf_path)
            },
            "stats": {
                "text_length": len(self.translated_text),
                "images_count": len(self.images_data)
            }
        }
        
        log_path = self.output_dir / "book_log.json"
        log_path.write_text(json.dumps(log_data, indent=2, ensure_ascii=False), encoding='utf-8')
        self._log(f"Log salvato: {log_path}")
    
    def _generate_questions(self) -> Optional[Dict]:
        """Genera domande di verifica a fine capitolo"""
        if not self.add_questions:
            return None
        
        questions_content = {}
        
        # Identifica capitoli nel testo tradotto (testo sanificato)
        chapters = self._identify_chapters()
        
        if not chapters:
            # Se non ci sono capitoli, genera domande per il documento completo
            if self.translated_text:
                self._log("Generazione domande per documento completo...")
                try:
                    questions = self.translator.generate_questions(
                        self._sanitize_text(self.translated_text),
                        questions_type=self.questions_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    questions_content['document'] = questions
                    self._log(f"[OK] Domande generate per documento completo")
                except Exception as e:
                    self._log(f"Errore generazione domande: {e}")
        else:
            # Genera domande per ogni capitolo
            for idx, chapter in enumerate(chapters):
                chapter_title = self._sanitize_text(chapter.get('title', f'Capitolo {idx + 1}'))
                chapter_text = self._sanitize_text(chapter.get('text', ''))
                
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
                    self._log(f"[OK] Domande generate per: {chapter_title}")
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
            if self.translated_text:
                self._log("Generazione approfondimenti per documento completo...")
                try:
                    insights = self.translator.generate_insights(
                        self._sanitize_text(self.translated_text),
                        insights_type=self.insights_type,
                        target_lang=self.target_lang,
                        context=self.context,
                        retry_callback=self._log
                    )
                    insights_content['document'] = insights
                    self._log(f"[OK] Approfondimenti generati per documento completo")
                except Exception as e:
                    self._log(f"Errore generazione approfondimenti: {e}")
        else:
            # Genera approfondimenti per ogni capitolo
            for idx, chapter in enumerate(chapters):
                chapter_title = self._sanitize_text(chapter.get('title', f'Capitolo {idx + 1}'))
                chapter_text = self._sanitize_text(chapter.get('text', ''))
                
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
                    self._log(f"[OK] Approfondimenti generati per: {chapter_title}")
                except Exception as e:
                    self._log(f"Errore generazione approfondimenti per {chapter_title}: {e}")
        
        return insights_content if insights_content else None
    
    def _identify_chapters(self) -> List[Dict]:
        """Identifica capitoli/sezioni nel documento tradotto"""
        chapters = []
        sanitized_text = self._sanitize_text(self.translated_text)
        lines = sanitized_text.split('\n\n')
        current_chapter = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Riconosci titoli di capitolo
            if (line.upper().startswith(('CAPITOLO', 'CHAPTER', 'PARTE', 'PART', 'SEZIONE', 'SECTION')) or
                (len(line) < 100 and (line.isupper() or line.endswith(':')))):
                # Salva capitolo precedente se esiste
                if current_chapter:
                    chapters.append(current_chapter)
                
                # Inizia nuovo capitolo
                current_chapter = {
                    'title': line,
                    'text': line + '\n\n',
                    'position': len(chapters)
                }
            elif current_chapter:
                # Aggiungi testo al capitolo corrente
                current_chapter['text'] += line + '\n\n'
            else:
                # Testo prima del primo capitolo
                if not chapters:
                    chapters.append({
                        'title': 'Introduzione',
                        'text': line + '\n\n',
                        'position': 0
                    })
                    current_chapter = chapters[0]
                else:
                    chapters[-1]['text'] += line + '\n\n'
        
        # Aggiungi ultimo capitolo
        if current_chapter:
            chapters.append(current_chapter)
        
        return chapters
    
    def _format_questions(self, questions_content: Dict) -> str:
        """Formatta domande in Markdown"""
        formatted = ""
        
        if 'document' in questions_content:
            # Domande per documento completo
            questions = questions_content['document']
            if questions:
                formatted += questions + "\n\n"
        else:
            # Domande per capitolo
            for key in sorted(questions_content.keys(), key=lambda x: int(x.split('_')[1]) if '_' in x else 0):
                chapter_data = questions_content[key]
                title = chapter_data.get('title', '')
                questions = chapter_data.get('questions', '')
                
                if title:
                    formatted += f"### {title}\n\n"
                if questions:
                    formatted += questions + "\n\n"
        
        return formatted
    
    def _format_insights(self, insights_content: Dict) -> str:
        """Formatta approfondimenti in Markdown"""
        formatted = ""
        
        if 'document' in insights_content:
            # Approfondimenti per documento completo
            insights = insights_content['document']
            if insights:
                formatted += insights + "\n\n"
        else:
            # Approfondimenti per capitolo
            for key in sorted(insights_content.keys(), key=lambda x: int(x.split('_')[1]) if '_' in x else 0):
                chapter_data = insights_content[key]
                title = chapter_data.get('title', '')
                insights = chapter_data.get('insights', '')
                
                if title:
                    formatted += f"### {title}\n\n"
                if insights:
                    formatted += insights + "\n\n"
        
        return formatted

    def _normalize_image_links(self, markdown_content: str) -> str:
        """Normalizza tutti i link immagini nel Markdown a assets/fig_XXXX.png"""
        import re
        
        # Pattern per trovare link immagini: ![alt](path)
        img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
        
        def replace_link(match):
            alt_text = match.group(1)
            img_path = match.group(2)
            
            # Se è già un URL o data URI, lascia così
            if img_path.startswith(('http://', 'https://', 'data:')):
                return match.group(0)
            
            # Estrai nome file dal path
            img_name = Path(img_path).name
            
            # Se il nome file è già nel formato fig_XXXX.png, usa quello
            if img_name.startswith('fig_') and img_name.endswith('.png'):
                normalized_path = f"assets/{img_name}"
                self._log(f"Link immagine normalizzato: {img_path} -> {normalized_path}")
                return f"![{alt_text}]({normalized_path})"
            
            # Altrimenti, cerca corrispondenza nella mappa immagini
            # Cerca per nome file o per indice
            found_match = None
            for img_key, img_info in self.images_data.items():
                img_file_path = img_info['path']
                if img_file_path.name == img_name or img_key in img_path:
                    found_match = img_file_path.name
                    break
            
            if found_match:
                normalized_path = f"assets/{found_match}"
                self._log(f"Link immagine normalizzato: {img_path} -> {normalized_path}")
                return f"![{alt_text}]({normalized_path})"
            else:
                self._log(f"[WARN] Link immagine non trovato nella mappa: {img_path}")
                # Prova a normalizzare comunque
                normalized_path = f"assets/{img_name}"
                return f"![{alt_text}]({normalized_path})"
        
        # Sostituisci tutti i link immagini
        normalized_markdown = re.sub(img_pattern, replace_link, markdown_content)
        
        # Log riepilogo
        img_links = re.findall(img_pattern, normalized_markdown)
        self._log(f"Link immagini nel Markdown normalizzato: {len(img_links)}")
        if img_links:
            self._log(f"Prime 5 link: {[link[1] for link in img_links[:5]]}")
        
        return normalized_markdown
    
    def _validate_images_before_render(self, markdown_path: Path):
        """Valida che tutte le immagini referenziate nel Markdown esistano su filesystem"""
        import re
        
        markdown_content = markdown_path.read_text(encoding='utf-8')
        
        # Trova tutti i link immagini
        img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
        img_links = re.findall(img_pattern, markdown_content)
        
        missing_images = []
        valid_images = []
        
        for alt_text, img_path in img_links:
            # Salta URL e data URI
            if img_path.startswith(('http://', 'https://', 'data:')):
                continue
            
            # Risolvi path relativo
            if img_path.startswith('assets/'):
                full_path = self.output_dir / img_path
            else:
                # Prova come path relativo
                full_path = (self.output_dir / img_path).resolve()
            
            if full_path.exists():
                valid_images.append(img_path)
            else:
                missing_images.append((img_path, str(full_path)))
        
        # Log risultati
        self._log(f"Validazione immagini: {len(valid_images)} valide, {len(missing_images)} mancanti")
        
        if valid_images:
            self._log(f"Immagini valide (prime 5): {valid_images[:5]}")
        
        if missing_images:
            error_msg = f"ERRORE VALIDAZIONE: {len(missing_images)} immagini referenziate nel Markdown non esistono su filesystem:\n"
            for img_path, full_path in missing_images:
                error_msg += f"  - {img_path} (cercato in: {full_path})\n"
            self._log(error_msg)
            raise FileNotFoundError(error_msg)
        
        self._log("[OK] Validazione immagini: tutte le immagini referenziate esistono")
    
    def _clean_markdown_code_blocks(self, text: str) -> str:
        """
        Rimuove wrapper code blocks (```markdown ... ```) che l'AI potrebbe aggiungere.
        Questo evita che il Markdown venga renderizzato come <pre><code>.
        """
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
            self._log("[OK] Rimosso wrapper code block markdown")
        else:
            # Rimuovi solo apertura/chiusura se presenti
            if re.match(r'^```(?:markdown|md)?\s*\n?', result):
                result = re.sub(r'^```(?:markdown|md)?\s*\n?', '', result)
                self._log("[OK] Rimossa apertura code block markdown")
            if re.search(r'\n?```\s*$', result):
                result = re.sub(r'\n?```\s*$', '', result)
                self._log("[OK] Rimossa chiusura code block markdown")
        
        return result.strip()
    
    def _sanitize_text(self, text: str) -> str:
        """
        Pulisce il testo da tuple, liste, frammenti residui e heading doppi
        
        Rimuove:
        - Tuple serializzate: "(0, 'testo')" -> "testo"
        - Frammenti: ")(1," -> ""
        - Heading doppi: "# ## Titolo" -> "## Titolo"
        - Liste serializzate: "[0, 'testo']" -> "testo"
        """
        import re
        
        # Log testo originale per debug
        original_len = len(text)
        has_suspicious_chars = any(char in text for char in ['(', ')', '[', ']'])
        
        if has_suspicious_chars:
            self._log(f"[WARN] Testo contiene caratteri sospetti, applicando pulizia...")
        
        # Rimuovi tuple Python serializzate: (0, 'testo') o (index, 'testo')
        # Pattern: (numero, 'testo') o (numero, "testo")
        text = re.sub(r'\((\d+),\s*[\'"]([^\'"]*)[\'"]\)', r'\2', text)
        text = re.sub(r'\((\d+),\s*([^\)]+)\)', r'\2', text)
        
        # Rimuovi liste Python serializzate: [0, 'testo'] o [index, 'testo']
        text = re.sub(r'\[(\d+),\s*[\'"]([^\'"]*)[\'"]\]', r'\2', text)
        text = re.sub(r'\[(\d+),\s*([^\]]+)\]', r'\2', text)
        
        # Rimuovi frammenti residui: ")(1," o ")(0," ecc.
        text = re.sub(r'\)\s*\(\d+,\s*', '', text)
        text = re.sub(r'\)\s*\(\d+\)', '', text)
        
        # Rimuovi tuple vuote o malformate (ma preserva parentesi normali nel testo)
        # Pattern più selettivo: solo tuple che sembrano serializzazioni Python
        text = re.sub(r'\((\d+),\s*\)', '', text)
        text = re.sub(r'\(\s*(\d+)\s*\)', '', text)
        
        # Correggi heading doppi: "# ## Titolo" -> "## Titolo"
        text = re.sub(r'^#\s+#+\s+', lambda m: '#' * (len(m.group(0).strip()) - 1) + ' ', text, flags=re.MULTILINE)
        # Pattern più specifico: "# ## " -> "## "
        text = re.sub(r'^#\s+##\s+', '## ', text, flags=re.MULTILINE)
        text = re.sub(r'^#\s+###\s+', '### ', text, flags=re.MULTILINE)
        
        # Rimuovi spazi multipli (ma preserva newline)
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # Rimuovi spazi multipli nella riga
            line = re.sub(r' +', ' ', line)
            line = line.strip()
            # Salta righe vuote o che contengono solo caratteri speciali/numeri
            if not line or re.match(r'^[\(\)\[\],\s\d]+$', line):
                continue
            cleaned_lines.append(line)
        text = '\n'.join(cleaned_lines)
        
        # Log se è stato pulito
        if has_suspicious_chars:
            self._log(f"[WARN] Dopo pulizia: {original_len} -> {len(text)} caratteri")
        
        return text
    
    def _normalize_paragraphs(self, markdown_content: str) -> str:
        """
        Normalizza paragrafi nel Markdown:
        - Rimuove sequenze "\\n\\n" letterali (escape)
        - Assicura che i doppi newline separino paragrafi reali
        - Evita che tutto finisca in un singolo paragrafo
        """
        import re
        
        # Rimuovi sequenze "\\n\\n" letterali (escape)
        markdown_content = markdown_content.replace('\\n\\n', '\n\n')
        markdown_content = markdown_content.replace('\\n', '\n')
        
        # Assicura che i doppi newline separino paragrafi reali
        # Rimuovi spazi/tab prima di newline
        markdown_content = re.sub(r'[ \t]+\n', '\n', markdown_content)
        
        # Normalizza triple+ newline a doppio newline
        markdown_content = re.sub(r'\n{3,}', '\n\n', markdown_content)
        
        # Se una riga contiene \n\n letterali dentro un paragrafo Markdown (non heading/list),
        # dividi in paragrafi separati
        lines = markdown_content.split('\n')
        normalized_lines = []
        current_para = []
        
        for line in lines:
            stripped = line.strip()
            
            # Se è una riga vuota, chiudi paragrafo corrente
            if not stripped:
                if current_para:
                    normalized_lines.append(' '.join(current_para))
                    current_para = []
                normalized_lines.append('')
                continue
            
            # Se è un heading, lista, o altro elemento block, chiudi paragrafo
            if stripped.startswith(('#', '-', '*', '>', '|', '```', '`', '![')):
                if current_para:
                    normalized_lines.append(' '.join(current_para))
                    current_para = []
                normalized_lines.append(line)
                continue
            
            # Se contiene \n\n letterali, dividi
            if '\\n\\n' in stripped or (stripped.count('\n') > 0 and '\n\n' in stripped):
                parts = re.split(r'\\n\\n|\n\n', stripped)
                for i, part in enumerate(parts):
                    part = part.strip()
                    if part:
                        if current_para:
                            normalized_lines.append(' '.join(current_para))
                            current_para = []
                        normalized_lines.append(part)
                        if i < len(parts) - 1:
                            normalized_lines.append('')
                continue
            
            # Aggiungi alla riga corrente
            current_para.append(stripped)
        
        # Chiudi ultimo paragrafo
        if current_para:
            normalized_lines.append(' '.join(current_para))
        
        return '\n'.join(normalized_lines)

