"""
Ricostruttore DOCX con testo tradotto usando Pandoc e LaTeX per formattazione professionale
"""
from pathlib import Path
from typing import Dict, List, Optional, TYPE_CHECKING
from docx import Document
from docx.shared import Inches, Pt
from PIL import Image
import io

if TYPE_CHECKING:
    from docx.text.paragraph import Paragraph


class DOCXRebuilder:
    """Ricostruisce DOCX con testo tradotto"""
    
    def __init__(self, original_data: Dict, translated_text: str, template_name: Optional[str] = None):
        """
        Args:
            original_data: Dati estratti dall'extractor
            translated_text: Testo completo tradotto
            template_name: Nome template da applicare (opzionale)
        """
        self.original_data = original_data
        self.translated_text = translated_text
        self.original_doc = original_data.get('document')
        self.template_name = template_name
    
    def rebuild(
        self, 
        output_path: str, 
        translated_chunks: Optional[List[str]] = None,
        remove_images: bool = False,
        translated_images: Optional[Dict] = None,
        generated_images: Optional[Dict] = None,
        questions_content: Optional[Dict] = None,
        insights_content: Optional[Dict] = None
    ):
        """
        Ricostruisce il documento usando Pandoc e LaTeX per formattazione professionale
        
        Args:
            output_path: Percorso file output
            translated_chunks: Chunk tradotti in ordine (opzionale, usa translated_text se None)
            remove_images: Se True, rimuove tutte le immagini
            translated_images: Dict con immagini tradotte/migliorate (opzionale)
            generated_images: Dict con immagini generate AI contestualizzate (opzionale)
        """
        # Log verifica flusso immagini
        if translated_images:
            print(f"[VERIFICA FLUSSO] Rebuilder ricevuto {len(translated_images)} immagini")
            print(f"[VERIFICA FLUSSO] Chiavi immagini ricevute: {list(translated_images.keys())}")
            # Verifica tipo prime 3 immagini
            for key, img in list(translated_images.items())[:3]:
                img_type = type(img).__name__
                if isinstance(img, Image.Image):
                    print(f"[VERIFICA FLUSSO] Immagine {key}: PIL.Image ({img.size})")
                elif isinstance(img, bytes):
                    print(f"[VERIFICA FLUSSO] Immagine {key}: bytes ({len(img)} bytes) - verrà convertita")
                else:
                    print(f"[VERIFICA FLUSSO] Immagine {key}: {img_type}")
        else:
            print(f"[VERIFICA FLUSSO] Rebuilder non ha ricevuto immagini")
        
        if remove_images:
            print(f"[VERIFICA FLUSSO] remove_images=True, tutte le immagini verranno rimosse")
        
        # Prova prima con Pandoc/LaTeX per formattazione professionale
        try:
            from ..pandoc_formatter import PandocFormatter
            
            if PandocFormatter.check_pandoc_available():
                # Prepara testo completo
                if translated_chunks:
                    full_text = '\n\n'.join(translated_chunks)
                else:
                    full_text = self.translated_text
                
                # Aggiungi domande e approfondimenti al testo
                if questions_content:
                    full_text += "\n\n"
                    for key, content in questions_content.items():
                        if isinstance(content, dict):
                            title = content.get('title', 'Domande di verifica')
                            questions = content.get('questions', '')
                        else:
                            title = 'Domande di verifica'
                            questions = content
                        
                        if questions:
                            full_text += f"\n\n## {title}\n\n{questions}\n"
                
                if insights_content:
                    full_text += "\n\n"
                    for key, content in insights_content.items():
                        if isinstance(content, dict):
                            title = content.get('title', 'Approfondimenti')
                            insights = content.get('insights', '')
                        else:
                            title = 'Approfondimenti'
                            insights = content
                        
                        if insights:
                            full_text += f"\n\n## {title}\n\n{insights}\n"
                
                # Combina tutte le immagini
                all_images = {}
                if not remove_images:
                    if translated_images:
                        all_images.update(translated_images)
                    if generated_images:
                        all_images.update(generated_images)
                
                # Usa Pandoc per formattare
                structure = self.original_data.get('structure', [])
                success = PandocFormatter.format_document(
                    translated_text=full_text,
                    output_path=output_path,
                    output_format="docx",
                    template_name=self.template_name,
                    structure=structure,
                    images=all_images if all_images else None
                )
                
                if success:
                    return
        except Exception as e:
            pass
        
        # Fallback: metodo tradizionale con python-docx
        # Se abbiamo un template, usa quello
        if self.template_name:
            self._rebuild_with_template(output_path, translated_chunks, remove_images, translated_images, generated_images, questions_content, insights_content)
        else:
            # Usa sempre _rebuild_structured se abbiamo struttura con formattazione
            # Questo preserva meglio la formattazione rispetto a _rebuild_from_original
            doc = Document()
            structure = self.original_data.get('structure', [])
            
            if structure and translated_chunks:
                # Usa struttura estratta con formattazione per preservare meglio la formattazione
                # _rebuild_structured salva il documento internamente
                self._rebuild_structured(doc, structure, translated_chunks, remove_images, translated_images, generated_images, questions_content, insights_content)
            elif self.original_doc:
                # Fallback: se non abbiamo struttura ma abbiamo documento originale, usa quello
                # _rebuild_from_original salva il documento internamente
                self._rebuild_from_original(output_path, translated_chunks, remove_images, translated_images, generated_images, questions_content, insights_content)
            else:
                # Ultimo fallback: ricostruzione semplice
                self._rebuild_simple(doc)
                # Salva documento per _rebuild_simple
                doc.save(output_path)
            
            # Aggiungi immagini generate AI se presenti
            if generated_images:
                doc.add_paragraph()  # Paragrafo vuoto per separazione
                
                # Ordina per posizione
                sorted_images = sorted(generated_images.items(), key=lambda x: x[1].get('position', 0) if isinstance(x[1], dict) else 0)
                
                for i, (key, img_data) in enumerate(sorted_images):
                    if isinstance(img_data, dict):
                        img = img_data.get('image')
                        title = img_data.get('title', f'Immagine {i+1}')
                    else:
                        img = img_data
                        title = f'Immagine {i+1}'
                    
                    if img:
                        if isinstance(img, Image.Image):
                            self.add_pil_image(doc, img, title)
                        else:
                            self.add_image_from_file(doc, img)
                        if i < len(sorted_images) - 1:
                            doc.add_paragraph()
            
            
            # Aggiungi domande e approfondimenti se presenti
            self._add_additional_content(doc, questions_content, insights_content)
            
            doc.save(output_path)
    
    def _rebuild_from_original(
        self,
        output_path: str,
        translated_chunks: Optional[List[str]] = None,
        remove_images: bool = False,
        translated_images: Optional[Dict] = None,
        generated_images: Optional[Dict] = None,
        questions_content: Optional[Dict] = None,
        insights_content: Optional[Dict] = None
    ):
        """Copia documento originale e sostituisce solo il testo, preservando tutta la formattazione"""
        from docx import Document
        from docx.oxml.table import CT_Tbl
        from docx.oxml.text.paragraph import CT_P
        from docx.text.paragraph import Paragraph
        from docx.table import Table
        
        # Crea nuovo documento
        doc = Document()
        
        # Copia tutti gli elementi del documento originale
        structure = self.original_data.get('structure', [])
        
        # Prepara testo tradotto per paragrafo
        if translated_chunks:
            # Ricostruisci testo completo dai chunk preservando paragrafi
            # Unisci chunk ma preserva \n\n se presenti
            full_text_parts = []
            for chunk in translated_chunks:
                if chunk.strip():
                    full_text_parts.append(chunk.strip())
            # Unisci preservando struttura paragrafi (usa \n\n se chunk contengono paragrafi)
            if any('\n\n' in chunk for chunk in translated_chunks):
                full_text = '\n\n'.join(full_text_parts)
            else:
                # Se non ci sono paragrafi espliciti, unisci con spazio
                full_text = ' '.join(full_text_parts)
        else:
            full_text = self.translated_text
        
        # Dividi il testo tradotto in paragrafi (approssimativo)
        # Usa la struttura originale per mappare il testo
        translated_paragraphs = self._split_translated_text(full_text, structure)
        
        # Prepara immagini generate per inserimento nelle posizioni corrette
        images_to_insert = {}
        if generated_images:
            for key, img_data in generated_images.items():
                if isinstance(img_data, dict):
                    position = img_data.get('position', -1)
                    if position >= 0:
                        images_to_insert[position] = img_data
        
        # Prepara domande e approfondimenti per inserimento nelle posizioni corrette
        questions_to_insert = {}
        if questions_content:
            for key, content in questions_content.items():
                if isinstance(content, dict):
                    position = content.get('position', -1)
                    if position >= 0:
                        questions_to_insert[position] = content
        
        insights_to_insert = {}
        if insights_content:
            for key, content in insights_content.items():
                if isinstance(content, dict):
                    position = content.get('position', -1)
                    if position >= 0:
                        insights_to_insert[position] = content
        
        para_idx = 0
        
        # Itera elementi originali
        for element in self.original_doc.element.body:
            if isinstance(element, CT_P):
                # Paragrafo
                para = Paragraph(element, self.original_doc)
                original_text = para.text.strip()
                
                if original_text:
                    # Sostituisci solo il testo, mantenendo tutta la formattazione
                    new_para = doc.add_paragraph()
                    
                    # Copia stile e allineamento
                    if para.style:
                        try:
                            new_para.style = para.style
                        except:
                            pass
                    if para.alignment:
                        new_para.alignment = para.alignment
                    
                    # Copia formattazione paragrafo (spacing, indent, ecc.) con rinforzo
                    if para.paragraph_format.space_before:
                        new_para.paragraph_format.space_before = para.paragraph_format.space_before
                    else:
                        # Default spacing prima se non presente
                        new_para.paragraph_format.space_before = Pt(0)
                    
                    if para.paragraph_format.space_after:
                        new_para.paragraph_format.space_after = para.paragraph_format.space_after
                    else:
                        # Default spacing dopo per migliore leggibilità
                        new_para.paragraph_format.space_after = Pt(8)
                    
                    if para.paragraph_format.line_spacing:
                        new_para.paragraph_format.line_spacing = para.paragraph_format.line_spacing
                    else:
                        # Default line spacing per migliore leggibilità
                        new_para.paragraph_format.line_spacing = 1.15
                    
                    if para.paragraph_format.left_indent:
                        new_para.paragraph_format.left_indent = para.paragraph_format.left_indent
                    if para.paragraph_format.first_line_indent:
                        new_para.paragraph_format.first_line_indent = para.paragraph_format.first_line_indent
                    
                    # Ottieni testo tradotto per questo paragrafo
                    if para_idx < len(translated_paragraphs):
                        translated_text = translated_paragraphs[para_idx]
                    else:
                        translated_text = original_text
                    
                    # Sostituisci testo preservando formattazione e struttura
                    # Usa sempre _replace_text_preserving_format per preservare tutta la formattazione
                    self._replace_text_preserving_format(para, new_para, translated_text)
                    para_idx += 1
                    
                    # Inserisci domande dopo questo paragrafo se necessario
                    if para_idx - 1 in questions_to_insert:
                        self._insert_questions_at_position(doc, questions_to_insert[para_idx - 1])
                    
                    # Inserisci approfondimenti dopo questo paragrafo se necessario
                    if para_idx - 1 in insights_to_insert:
                        self._insert_insights_at_position(doc, insights_to_insert[para_idx - 1])
                    
                    # Inserisci immagini generate dopo questo paragrafo se necessario
                    if para_idx - 1 in images_to_insert:
                        img_data = images_to_insert[para_idx - 1]
                        img = img_data.get('image')
                        title = img_data.get('title', f'Immagine')
                        if img:
                            # Aggiungi paragrafo vuoto per separazione
                            doc.add_paragraph()
                            # Aggiungi titolo se presente
                            if title:
                                title_para = doc.add_paragraph()
                                title_run = title_para.add_run(title)
                                title_run.bold = True
                                title_para.alignment = 1  # Centrato
                            # Aggiungi immagine
                            if isinstance(img, Image.Image):
                                self.add_pil_image(doc, img, title)
                            else:
                                self.add_image_from_file(doc, img)
                            # Aggiungi paragrafo vuoto dopo
                            doc.add_paragraph()
                    
                    # Inserisci domande dopo questo paragrafo se necessario
                    if para_idx - 1 in questions_to_insert:
                        self._insert_questions_at_position(doc, questions_to_insert[para_idx - 1])
                    
                    # Inserisci approfondimenti dopo questo paragrafo se necessario
                    if para_idx - 1 in insights_to_insert:
                        self._insert_insights_at_position(doc, insights_to_insert[para_idx - 1])
                    
                    # Gestisci immagini originali o tradotte per questo paragrafo
                    if not remove_images:
                        # Cerca immagini per questo paragrafo (usa para_idx - 1 perché para_idx è già incrementato)
                        img_key = f'inline_{para_idx - 1}'
                        if translated_images and img_key in translated_images:
                            # Aggiungi immagine originale o tradotta dopo il paragrafo
                            img_data = translated_images[img_key]
                            if isinstance(img_data, dict):
                                img_data = img_data.get('data', img_data.get('image'))
                            
                            # Converti bytes in PIL.Image se necessario
                            if isinstance(img_data, bytes):
                                try:
                                    img_data = Image.open(io.BytesIO(img_data))
                                    print(f"[VERIFICA FLUSSO] Immagine {img_key} convertita da bytes a PIL.Image")
                                except Exception as e:
                                    print(f"[VERIFICA FLUSSO] Errore conversione immagine {img_key}: {e}")
                                    img_data = None
                            
                            if img_data:
                                print(f"[VERIFICA FLUSSO] Aggiungendo immagine {img_key} dopo paragrafo {para_idx - 1}")
                                # Aggiungi paragrafo vuoto prima dell'immagine
                                doc.add_paragraph()
                                # Aggiungi immagine
                                if isinstance(img_data, Image.Image):
                                    self.add_pil_image(doc, img_data)
                                    print(f"[VERIFICA FLUSSO] Immagine {img_key} aggiunta come PIL.Image")
                                else:
                                    self.add_translated_image(doc, img_data)
                                    print(f"[VERIFICA FLUSSO] Immagine {img_key} aggiunta tramite add_translated_image")
                                # Aggiungi paragrafo vuoto dopo l'immagine
                                doc.add_paragraph()
                            else:
                                print(f"[VERIFICA FLUSSO] Immagine {img_key} non valida o non convertibile")
                        else:
                            # Prova anche con altre chiavi possibili
                            possible_keys = [f'inline_{para_idx - 1}', f'image_{para_idx - 1}', f'inline_{para_idx}']
                            found = False
                            for key in possible_keys:
                                if translated_images and key in translated_images:
                                    print(f"[VERIFICA FLUSSO] Immagine trovata con chiave alternativa: {key}")
                                    found = True
                                    break
                            if not found:
                                print(f"[VERIFICA FLUSSO] Nessuna immagine trovata per paragrafo {para_idx - 1}, chiavi disponibili: {list(translated_images.keys()) if translated_images else 'nessuna'}")
                else:
                    # Paragrafo vuoto - copialo così com'è
                    new_para = doc.add_paragraph()
                    if para.style:
                        try:
                            new_para.style = para.style
                        except:
                            pass
                    
                    # Gestisci immagini anche per paragrafi vuoti
                    if not remove_images:
                        # Cerca immagini per questo paragrafo (usa para_idx perché non è stato incrementato)
                        img_key = f'inline_{para_idx}'
                        if translated_images and img_key in translated_images:
                            # Aggiungi immagine originale o tradotta dopo il paragrafo vuoto
                            img_data = translated_images[img_key]
                            if isinstance(img_data, dict):
                                img_data = img_data.get('data', img_data.get('image'))
                            if img_data:
                                # Aggiungi immagine
                                if isinstance(img_data, Image.Image):
                                    self.add_pil_image(doc, img_data)
                                else:
                                    self.add_translated_image(doc, img_data)
                                # Aggiungi paragrafo vuoto dopo l'immagine
                                doc.add_paragraph()
            
            elif isinstance(element, CT_Tbl):
                # Tabella - copia struttura e sostituisci testo
                table = Table(element, self.original_doc)
                new_table = doc.add_table(rows=len(table.rows), cols=len(table.columns) if table.rows else 0)
                
                # Copia stile tabella
                if table.style:
                    try:
                        new_table.style = table.style
                    except:
                        pass
                
                # Sostituisci testo celle mantenendo formattazione
                for row_idx, row in enumerate(table.rows):
                    if row_idx < len(new_table.rows):
                        new_row = new_table.rows[row_idx]
                        for col_idx, cell in enumerate(row.cells):
                            if col_idx < len(new_row.cells):
                                new_cell = new_row.cells[col_idx]
                                # Sostituisci testo cella
                                cell_text = cell.text.strip()
                                if cell_text and para_idx < len(translated_paragraphs):
                                    # Cerca testo tradotto per questa cella
                                    # (semplificato: usa prossimo paragrafo)
                                    new_cell.text = translated_paragraphs[para_idx] if para_idx < len(translated_paragraphs) else cell_text
                                    para_idx += 1
                                else:
                                    new_cell.text = cell_text
        
        # Inserisci eventuali immagini generate rimanenti (se position >= numero paragrafi)
        remaining_images = {pos: img for pos, img in images_to_insert.items() if pos >= para_idx}
        if remaining_images:
            # Ordina per posizione
            sorted_remaining = sorted(remaining_images.items())
            for position, img_data in sorted_remaining:
                img = img_data.get('image')
                title = img_data.get('title', f'Immagine')
                if img:
                    doc.add_paragraph()  # Paragrafo vuoto per separazione
                    if title:
                        title_para = doc.add_paragraph()
                        title_run = title_para.add_run(title)
                        title_run.bold = True
                        title_para.alignment = 1  # Centrato
                    if isinstance(img, Image.Image):
                        self.add_pil_image(doc, img, title)
                    else:
                        self.add_image_from_file(doc, img)
                    doc.add_paragraph()
        
        
        # Aggiungi domande e approfondimenti se presenti
        self._add_additional_content(doc, questions_content, insights_content)
        
        # Salva
        doc.save(output_path)
    
    def _split_translated_text(self, translated_text: str, structure: List[Dict]) -> List[str]:
        """Divide il testo tradotto in paragrafi basandosi sulla struttura originale"""
        # Conta paragrafi originali
        para_count = sum(1 for item in structure if item['type'] == 'paragraph')
        
        if para_count == 0:
            return [translated_text]
        
        # Dividi approssimativamente il testo
        # Usa doppie newline se presenti, altrimenti divide proporzionalmente
        if '\n\n' in translated_text:
            parts = translated_text.split('\n\n')
            # Aggiusta numero parti al numero paragrafi
            if len(parts) < para_count:
                # Duplica ultimo paragrafo
                while len(parts) < para_count:
                    parts.append(parts[-1] if parts else '')
            elif len(parts) > para_count:
                # Unisci paragrafi extra
                parts = parts[:para_count]
                if len(parts) < para_count:
                    parts[-1] += ' ' + ' '.join(translated_text.split('\n\n')[para_count:])
            return parts[:para_count]
        else:
            # Dividi proporzionalmente
            text_len = len(translated_text)
            chunk_size = text_len // para_count if para_count > 0 else text_len
            parts = []
            for i in range(para_count):
                start = i * chunk_size
                end = (i + 1) * chunk_size if i < para_count - 1 else text_len
                parts.append(translated_text[start:end].strip())
            return parts
    
    def _replace_text_preserving_format(self, original_para, new_para, translated_text: str):
        """Sostituisce testo mantenendo formattazione dei run originali, incluso gestione di \n"""
        if not original_para.runs:
            # Nessun run - aggiungi testo semplice
            new_para.add_run(translated_text)
            return
        
        # Gestisci interruzioni di riga (\n) nel testo tradotto
        if '\n' in translated_text:
            # Dividi in righe preservando formattazione
            lines = translated_text.split('\n')
            for line_idx, line in enumerate(lines):
                if line.strip():
                    # Per ogni riga, distribuisci la formattazione proporzionalmente
                    if line_idx > 0:
                        # Aggiungi interruzione di riga mantenendo formattazione dell'ultimo run
                        if new_para.runs:
                            new_para.runs[-1].add_break()
                        else:
                            new_para.add_run().add_break()
                    
                    # Distribuisci questa riga ai run originali
                    original_length = sum(len(run.text) for run in original_para.runs if run.text)
                    if original_length > 0:
                        translated_chars = list(line.strip())
                        char_idx = 0
                        
                        for run in original_para.runs:
                            original_text = run.text
                            if not original_text:
                                continue
                            
                            if char_idx >= len(translated_chars):
                                break
                            
                            # Calcola quanti caratteri della riga vanno in questo run
                            run_ratio = len(original_text) / original_length
                            run_length = max(1, int(len(line.strip()) * run_ratio))
                            
                            # Estrai caratteri per questo run
                            run_text = ''.join(translated_chars[char_idx:char_idx + run_length])
                            char_idx += run_length
                            
                            if not run_text:
                                continue
                            
                            # Crea nuovo run copiando formattazione
                            new_run = new_para.add_run(run_text)
                            
                            # Copia tutta la formattazione
                            if run.bold is not None:
                                new_run.bold = run.bold
                            if run.italic is not None:
                                new_run.italic = run.italic
                            if run.underline is not None:
                                new_run.underline = run.underline
                            if run.font.name:
                                try:
                                    new_run.font.name = run.font.name
                                except:
                                    pass
                            if run.font.size:
                                try:
                                    new_run.font.size = run.font.size
                                except:
                                    pass
                            if run.font.color and run.font.color.rgb:
                                try:
                                    new_run.font.color.rgb = run.font.color.rgb
                                except:
                                    pass
                    else:
                        # Nessun testo originale, aggiungi riga semplice
                        new_para.add_run(line.strip())
        else:
            # Nessun \n - distribuisci normalmente
            original_length = sum(len(run.text) for run in original_para.runs if run.text)
            if original_length == 0:
                new_para.add_run(translated_text)
                return
            
            # Distribuisci testo tradotto proporzionalmente ai run
            translated_chars = list(translated_text)
            char_idx = 0
            
            for run in original_para.runs:
                original_text = run.text
                if not original_text:
                    continue
                
                if char_idx >= len(translated_chars):
                    break
                
                # Calcola quanti caratteri del testo tradotto vanno in questo run
                run_ratio = len(original_text) / original_length
                run_length = max(1, int(len(translated_text) * run_ratio))
                
                # Estrai caratteri per questo run
                run_text = ''.join(translated_chars[char_idx:char_idx + run_length])
                char_idx += run_length
                
                if not run_text:
                    continue
                
                # Crea nuovo run copiando formattazione
                new_run = new_para.add_run(run_text)
                
                # Copia tutta la formattazione
                if run.bold is not None:
                    new_run.bold = run.bold
                if run.italic is not None:
                    new_run.italic = run.italic
                if run.underline is not None:
                    new_run.underline = run.underline
                if run.font.name:
                    try:
                        new_run.font.name = run.font.name
                    except:
                        pass
                if run.font.size:
                    try:
                        new_run.font.size = run.font.size
                    except:
                        pass
                if run.font.color and run.font.color.rgb:
                    try:
                        new_run.font.color.rgb = run.font.color.rgb
                    except:
                        pass
            
            # Aggiungi caratteri rimanenti con formattazione dell'ultimo run
            if char_idx < len(translated_chars):
                remaining = ''.join(translated_chars[char_idx:])
                if remaining:
                    new_run = new_para.add_run(remaining)
                    # Applica formattazione dell'ultimo run originale se disponibile
                    if original_para.runs:
                        last_run = original_para.runs[-1]
                        if last_run.bold is not None:
                            new_run.bold = last_run.bold
                        if last_run.italic is not None:
                            new_run.italic = last_run.italic
                        if last_run.underline is not None:
                            new_run.underline = last_run.underline
                        if last_run.font.name:
                            try:
                                new_run.font.name = last_run.font.name
                            except:
                                pass
                        if last_run.font.size:
                            try:
                                new_run.font.size = last_run.font.size
                            except:
                                pass
                        if last_run.font.color and last_run.font.color.rgb:
                            try:
                                new_run.font.color.rgb = last_run.font.color.rgb
                            except:
                                pass
    
    def _rebuild_structured(
        self, 
        doc: Document, 
        structure: List[Dict], 
        chunks: List[str],
        remove_images: bool = False,
        translated_images: Optional[Dict] = None,
        generated_images: Optional[Dict] = None,
        questions_content: Optional[Dict] = None,
        insights_content: Optional[Dict] = None
    ):
        """Ricostruisce mantenendo struttura e formattazione"""
        chunk_idx = 0
        
        # Unisci chunk preservando paragrafi (\n\n)
        if any('\n\n' in chunk for chunk in chunks):
            # Se ci sono paragrafi nei chunk, preservali
            text_parts = []
            for chunk in chunks:
                chunk = chunk.strip()
                if chunk:
                    text_parts.append(chunk)
            full_text = '\n\n'.join(text_parts)
        else:
            # Altrimenti unisci con spazio
            full_text = ' '.join(chunks)
        
        # Dividi in paragrafi preservando struttura
        if '\n\n' in full_text:
            paragraphs = [p.strip() for p in full_text.split('\n\n') if p.strip()]
        elif '\n' in full_text:
            # Se ci sono solo \n, potrebbero essere righe separate
            lines = [l.strip() for l in full_text.split('\n') if l.strip()]
            paragraphs = lines
        else:
            paragraphs = [full_text] if full_text.strip() else []
        
        # Prepara immagini generate per inserimento nelle posizioni corrette
        images_to_insert = {}
        if generated_images:
            for key, img_data in generated_images.items():
                if isinstance(img_data, dict):
                    position = img_data.get('position', -1)
                    if position >= 0:
                        images_to_insert[position] = img_data
        
        para_idx = 0
        image_idx = 0
        
        for struct_item in structure:
            if struct_item['type'] == 'paragraph':
                # Crea nuovo paragrafo
                if para_idx < len(paragraphs):
                    translated_text = paragraphs[para_idx].strip()
                else:
                    translated_text = struct_item.get('text', '')
                
                # Crea paragrafo con formattazione
                para = doc.add_paragraph()
                
                # Applica stile paragrafo se presente
                formatting = struct_item.get('formatting', {})
                if formatting.get('style'):
                    try:
                        para.style = formatting['style']
                    except:
                        pass
                
                if formatting.get('alignment'):
                    para.alignment = formatting['alignment']
                
                # Applica formattazione ai run
                runs_format = formatting.get('runs', [])
                if runs_format and len(runs_format) > 0:
                    # Prova a mappare il testo tradotto ai run originali preservando formattazione
                    
                    # Verifica flusso: controlla se il testo contiene Markdown
                    has_markdown = any(marker in translated_text for marker in ['**', '*', '__', '`'])
                    if has_markdown:
                        print(f"[VERIFICA FLUSSO] Paragrafo {para_idx}: testo contiene Markdown, userò parser Markdown")
                    else:
                        print(f"[VERIFICA FLUSSO] Paragrafo {para_idx}: testo senza Markdown, userò formattazione estratta")
                    
                    self._add_formatted_text(para, translated_text, runs_format)
                    
                    # Verifica flusso: controlla che la formattazione sia stata applicata
                    bold_runs = [r for r in para.runs if r.bold]
                    italic_runs = [r for r in para.runs if r.italic]
                    print(f"[VERIFICA FLUSSO] Paragrafo {para_idx}: formattazione applicata - {len(bold_runs)} run in grassetto, {len(italic_runs)} run in corsivo")
                else:
                    # Fallback: aggiungi testo semplice (nessuna formattazione estratta)
                    print(f"[VERIFICA FLUSSO] Paragrafo {para_idx}: nessuna formattazione disponibile, testo semplice")
                    para.add_run(translated_text)
                
                para_idx += 1
                
                # Inserisci immagini generate dopo questo paragrafo se necessario
                if para_idx - 1 in images_to_insert:
                    img_data = images_to_insert[para_idx - 1]
                    img = img_data.get('image')
                    title = img_data.get('title', f'Immagine')
                    if img:
                        doc.add_paragraph()  # Paragrafo vuoto per separazione
                        if title:
                            title_para = doc.add_paragraph()
                            title_run = title_para.add_run(title)
                            title_run.bold = True
                            title_para.alignment = 1  # Centrato
                        if isinstance(img, Image.Image):
                            self.add_pil_image(doc, img, title)
                        else:
                            self.add_image_from_file(doc, img)
                        doc.add_paragraph()  # Paragrafo vuoto dopo
                
                # Gestisci immagini nel paragrafo
                if not remove_images:
                    # Cerca immagini tradotte o originali
                    position = struct_item.get("position", -1)
                    img_key = f'inline_{position}'
                    if translated_images and img_key in translated_images:
                        # Aggiungi immagine tradotta o originale
                        img_data = translated_images[img_key]
                        if isinstance(img_data, dict):
                            img_data = img_data.get('data', img_data.get('image'))
                        
                        # Converti bytes in PIL.Image se necessario
                        if isinstance(img_data, bytes):
                            try:
                                img_data = Image.open(io.BytesIO(img_data))
                                print(f"[VERIFICA FLUSSO] Immagine {img_key} convertita da bytes a PIL.Image in _rebuild_structured")
                            except Exception as e:
                                print(f"[VERIFICA FLUSSO] Errore conversione immagine {img_key}: {e}")
                                img_data = None
                        
                        if img_data:
                            print(f"[VERIFICA FLUSSO] Aggiungendo immagine {img_key} (posizione: {position}) in _rebuild_structured")
                            # Aggiungi paragrafo vuoto prima dell'immagine
                            doc.add_paragraph()
                            if isinstance(img_data, Image.Image):
                                self.add_pil_image(doc, img_data)
                                print(f"[VERIFICA FLUSSO] Immagine {img_key} aggiunta come PIL.Image")
                            else:
                                self.add_translated_image(doc, img_data)
                                print(f"[VERIFICA FLUSSO] Immagine {img_key} aggiunta tramite add_translated_image")
                            # Aggiungi paragrafo vuoto dopo l'immagine
                            doc.add_paragraph()
                        else:
                            print(f"[VERIFICA FLUSSO] Immagine {img_key} non valida o non convertibile")
                    else:
                        # Prova anche con altre chiavi possibili
                        possible_keys = [f'inline_{position}', f'image_{position}', f'inline_{para_idx}']
                        found = False
                        for key in possible_keys:
                            if translated_images and key in translated_images:
                                print(f"[VERIFICA FLUSSO] Immagine trovata con chiave alternativa: {key}")
                                found = True
                                break
                        if not found:
                            print(f"[VERIFICA FLUSSO] Nessuna immagine trovata per posizione {position}, chiavi disponibili: {list(translated_images.keys()) if translated_images else 'nessuna'}")
            
            elif struct_item['type'] == 'table':
                table_idx = struct_item.get('table_index', 0)
                if table_idx < len(self.original_data.get('tables', [])):
                    self._rebuild_table(doc, table_idx, paragraphs, para_idx)
                    para_idx += 1
    
    def _parse_markdown_formatting(self, text: str) -> List[tuple]:
        """
        Interpreta marcatori Markdown nel testo e restituisce lista di (testo, formattazione)
        Formattazione: dict con 'bold', 'italic', 'underline', 'code'
        """
        import re
        result = []
        i = 0
        
        while i < len(text):
            # Cerca marcatori Markdown
            # **bold** o __bold__
            bold_match = re.match(r'\*\*(.+?)\*\*|__(.+?)__', text[i:])
            # *italic* o _italic_
            italic_match = re.match(r'(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)', text[i:])
            # `code`
            code_match = re.match(r'`(.+?)`', text[i:])
            
            # Prendi il match più vicino
            matches = []
            if bold_match:
                matches.append((bold_match.start() + i, bold_match.end() + i, 'bold', bold_match.group(1) or bold_match.group(2)))
            if italic_match:
                matches.append((italic_match.start() + i, italic_match.end() + i, 'italic', italic_match.group(1)))
            if code_match:
                matches.append((code_match.start() + i, code_match.end() + i, 'code', code_match.group(1)))
            
            if matches:
                # Prendi il match più vicino
                match = min(matches, key=lambda x: x[0])
                start, end, fmt_type, content = match
                
                # Aggiungi testo prima del match
                if start > i:
                    result.append((text[i:start], {}))
                
                # Aggiungi testo formattato
                fmt = {}
                if fmt_type == 'bold':
                    fmt['bold'] = True
                elif fmt_type == 'italic':
                    fmt['italic'] = True
                elif fmt_type == 'code':
                    fmt['code'] = True
                
                result.append((content, fmt))
                i = end
            else:
                # Nessun match, aggiungi carattere normale
                result.append((text[i], {}))
                i += 1
        
        return result
    
    def _add_formatted_text(self, para, translated_text: str, runs_format: List[Dict]):
        """Aggiunge testo con formattazione preservata, interpretando anche marcatori Markdown"""
        # Prima prova a interpretare marcatori Markdown nel testo tradotto
        markdown_parts = self._parse_markdown_formatting(translated_text)
        
        # Verifica flusso: controlla se ci sono marcatori Markdown
        has_markdown_formatting = any(part[1] for part in markdown_parts)
        
        # Se ci sono marcatori Markdown, usali
        if has_markdown_formatting:
            print(f"[VERIFICA FLUSSO] Usando parser Markdown: {len([p for p in markdown_parts if p[1]])} parti formattate trovate")
            for text_part, fmt in markdown_parts:
                if not text_part:
                    continue
                run = para.add_run(text_part)
                if fmt.get('bold'):
                    run.bold = True
                if fmt.get('italic'):
                    run.italic = True
                if fmt.get('code'):
                    # Per codice, usa font monospazio
                    try:
                        run.font.name = 'Courier New'
                    except:
                        pass
            return
        
        # Altrimenti usa la formattazione estratta dai run originali
        if not runs_format:
            para.add_run(translated_text)
            return
        
        # Calcola lunghezza totale testo originale
        original_length = sum(len(run.get('text', '')) for run in runs_format)
        if original_length == 0:
            para.add_run(translated_text)
            return
        
        # Distribuisci testo tradotto proporzionalmente ai run originali
        translated_chars = list(translated_text)
        char_idx = 0
        
        for run_format in runs_format:
            original_run_text = run_format.get('text', '')
            if not original_run_text:
                continue
            
            # Calcola quanti caratteri del testo tradotto vanno in questo run
            run_ratio = len(original_run_text) / original_length
            run_length = max(1, int(len(translated_text) * run_ratio))
            
            # Estrai caratteri per questo run
            run_text = ''.join(translated_chars[char_idx:char_idx + run_length])
            char_idx += run_length
            
            if not run_text:
                continue
            
            # Crea run con formattazione
            run = para.add_run(run_text)
            
            # Applica formattazione
            if run_format.get('bold') is not None:
                run.bold = run_format['bold']
            if run_format.get('italic') is not None:
                run.italic = run_format['italic']
            if run_format.get('underline') is not None:
                run.underline = run_format['underline']
            if run_format.get('font_name'):
                try:
                    run.font.name = run_format['font_name']
                except:
                    pass
            if run_format.get('font_size'):
                try:
                    from docx.shared import Pt
                    run.font.size = Pt(run_format['font_size'])
                except:
                    pass
            if run_format.get('font_color'):
                try:
                    from docx.shared import RGBColor
                    # Converti stringa colore in RGBColor
                    color_str = run_format['font_color']
                    if color_str.startswith('RGB'):
                        # Estrai valori RGB
                        rgb_values = color_str.replace('RGB(', '').replace(')', '').split(',')
                        if len(rgb_values) == 3:
                            run.font.color.rgb = RGBColor(
                                int(rgb_values[0]),
                                int(rgb_values[1]),
                                int(rgb_values[2])
                            )
                except:
                    pass
        
        # Aggiungi caratteri rimanenti se ce ne sono
        if char_idx < len(translated_chars):
            remaining = ''.join(translated_chars[char_idx:])
            if remaining:
                new_run = para.add_run(remaining)
                # Applica formattazione dell'ultimo run originale se disponibile
                if runs_format:
                    last_run_format = runs_format[-1]
                    if last_run_format.get('bold'):
                        new_run.bold = True
                    if last_run_format.get('italic'):
                        new_run.italic = True
        
        # Verifica flusso: controlla che la formattazione sia stata applicata
        bold_runs = [r for r in para.runs if r.bold]
        italic_runs = [r for r in para.runs if r.italic]
        print(f"[VERIFICA FLUSSO] Formattazione estratta applicata: {len(bold_runs)} run in grassetto, {len(italic_runs)} run in corsivo, {len(para.runs)} run totali")
    
    def _rebuild_table(self, doc: Document, table_idx: int, paragraphs: List[str], para_idx: int):
        """Ricostruisce una tabella"""
        tables = self.original_data.get('tables', [])
        if table_idx >= len(tables):
            return
        
        table_data = tables[table_idx]
        rows = table_data.get('rows', 0)
        cols = table_data.get('cols', 0)
        
        if rows == 0 or cols == 0:
            return
        
        # Crea tabella
        table = doc.add_table(rows=rows, cols=cols)
        table.style = 'Light Grid Accent 1'
        
        # Estrai dati tradotti dal paragrafo
        if para_idx < len(paragraphs):
            table_text = paragraphs[para_idx]
            # Parse semplice: righe separate da \n, celle da |
            rows_text = table_text.split('\n')
            for row_idx, row in enumerate(table.rows):
                if row_idx < len(rows_text):
                    cells_text = rows_text[row_idx].split('|')
                    for col_idx, cell in enumerate(row.cells):
                        if col_idx < len(cells_text):
                            cell.text = cells_text[col_idx].strip()
    
    def _rebuild_simple(self, doc: Document):
        """Ricostruzione semplice: solo paragrafi dal testo tradotto con formattazione base"""
        # Divide il testo in paragrafi preservando struttura
        if '\n\n' in self.translated_text:
            paragraphs = self.translated_text.split('\n\n')
        elif '\n' in self.translated_text:
            # Se ci sono solo \n singoli, potrebbero essere righe di una lista o struttura
            lines = self.translated_text.split('\n')
            paragraphs = []
            current_para = []
            for line in lines:
                line = line.strip()
                if not line:
                    if current_para:
                        paragraphs.append('\n'.join(current_para))
                        current_para = []
                    continue
                
                # Se la linea è corta e sembra un heading, inizia nuovo paragrafo
                if len(line) < 100 and (line.endswith(':') or (line and line[0].isdigit() and '.' in line[:5])):
                    if current_para:
                        paragraphs.append('\n'.join(current_para))
                        current_para = []
                    paragraphs.append(line)
                else:
                    current_para.append(line)
            
            if current_para:
                paragraphs.append('\n'.join(current_para))
        else:
            # Dividi per frasi
            import re
            sentences = re.split(r'\.\s+', self.translated_text)
            # Raggruppa in paragrafi
            sentences_per_para = max(2, len(sentences) // 10)
            paragraphs = []
            for i in range(0, len(sentences), sentences_per_para):
                para = '. '.join(sentences[i:i+sentences_per_para])
                if para.strip():
                    paragraphs.append(para.strip() + '.')
        
        for para_text in paragraphs:
            para_text = para_text.strip()
            if not para_text:
                continue
            
            # Crea paragrafo preservando interruzioni di riga
            para = doc.add_paragraph()
            
            # Se ci sono \n nel paragrafo, preservali
            if '\n' in para_text:
                lines = para_text.split('\n')
                for i, line in enumerate(lines):
                    if line.strip():
                        if i > 0:
                            para.add_run().add_break()  # Interruzione di riga
                        para.add_run(line.strip())
            else:
                para.add_run(para_text)
            
            # Applica formattazione base
            para.paragraph_format.space_after = Pt(6)
            para.paragraph_format.line_spacing = 1.15
            para.alignment = 0  # LEFT
    
    def add_translated_image(self, doc: Document, image_data, width: Optional[float] = None):
        """Aggiunge immagine tradotta al documento (accetta bytes o PIL.Image)"""
        try:
            para = doc.add_paragraph()
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run()
            
            # Gestisci sia bytes che PIL.Image
            if isinstance(image_data, Image.Image):
                # Se è PIL.Image, salva in buffer temporaneo
                img_buffer = io.BytesIO()
                image_data.save(img_buffer, format='PNG')
                img_buffer.seek(0)
                img_stream = img_buffer
            elif isinstance(image_data, bytes):
                # Se è bytes, usa direttamente
                img_stream = io.BytesIO(image_data)
            else:
                print(f"[ERRORE] Tipo immagine non supportato: {type(image_data)}")
                return
            
            if width:
                run.add_picture(img_stream, width=Inches(width))
            else:
                run.add_picture(img_stream, width=Inches(4))
            print(f"[VERIFICA FLUSSO] Immagine aggiunta tramite add_translated_image (tipo: {type(image_data).__name__})")
        except Exception as e:
            print(f"[ERRORE] Errore aggiunta immagine: {e}")
            import traceback
            traceback.print_exc()
    
    def add_image_from_file(self, doc: Document, image_path: str, width: Optional[float] = None):
        """Aggiunge immagine da file al documento"""
        try:
            from pathlib import Path
            img_path = Path(image_path)
            if not img_path.exists():
                print(f"[ERRORE] Immagine non trovata: {image_path}")
                return
            
            
            # Crea nuovo paragrafo per l'immagine
            para = doc.add_paragraph()
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run()
            
            # Aggiungi immagine
            if width:
                run.add_picture(str(img_path), width=Inches(width))
            else:
                # Larghezza predefinita: 4 pollici
                run.add_picture(str(img_path), width=Inches(4))
            
        except Exception as e:
            print(f"[ERRORE] Errore aggiunta immagine da file {image_path}: {e}")
            import traceback
            traceback.print_exc()
    
    def add_pil_image(self, doc: Document, image: Image.Image, title: Optional[str] = None, width: Optional[float] = None):
        """Aggiunge immagine PIL al documento"""
        try:
            
            # Crea nuovo paragrafo per l'immagine
            para = doc.add_paragraph()
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Aggiungi titolo se presente
            if title:
                title_para = doc.add_paragraph()
                title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                title_run = title_para.add_run(title)
                title_run.bold = True
                title_run.font.size = Pt(11)
            
            run = para.add_run()
            
            # Salva immagine PIL in buffer
            img_buffer = io.BytesIO()
            image.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            
            # Aggiungi immagine
            if width:
                run.add_picture(img_buffer, width=Inches(width))
            else:
                # Larghezza predefinita: 4 pollici
                run.add_picture(img_buffer, width=Inches(4))
            
        except Exception as e:
            print(f"[ERRORE] Errore aggiunta immagine PIL: {e}")
            import traceback
            traceback.print_exc()
    
    def _rebuild_with_template(
        self,
        output_path: str,
        translated_chunks: Optional[List[str]] = None,
        remove_images: bool = False,
        translated_images: Optional[Dict] = None,
        generated_images: Optional[Dict] = None,
        questions_content: Optional[Dict] = None,
        insights_content: Optional[Dict] = None
    ):
        """Ricostruisce documento applicando template"""
        from ..template_manager import TemplateManager
        
        
        # Verifica che il template esista
        template = TemplateManager.get_template(self.template_name)
        if not template:
            print(f"[ERRORE] Template '{self.template_name}' non trovato!")
            # Fallback: ricostruzione normale
            self._rebuild_simple(Document())
            return
        
        
        # Prepara testo tradotto preservando struttura e paragrafi
        if translated_chunks:
            # Unisci chunk preservando separatori di paragrafo
            full_text_parts = []
            for i, chunk in enumerate(translated_chunks):
                chunk = chunk.strip()
                if not chunk:
                    continue
                
                # Se il chunk contiene \n\n, preservalo
                if '\n\n' in chunk:
                    full_text_parts.append(chunk)
                else:
                    # Se non è il primo chunk e l'ultimo non finiva con \n\n, 
                    # aggiungi spazio solo se necessario
                    if full_text_parts and not full_text_parts[-1].endswith('\n\n'):
                        # Controlla se c'è overlap tra chunk
                        prev_chunk_end = full_text_parts[-1][-100:] if len(full_text_parts[-1]) > 100 else full_text_parts[-1]
                        chunk_start = chunk[:100] if len(chunk) > 100 else chunk
                        
                        # Se c'è overlap significativo, non aggiungere spazio
                        if prev_chunk_end.lower() not in chunk_start.lower() and chunk_start.lower() not in prev_chunk_end.lower():
                            full_text_parts.append(chunk)
                        else:
                            # C'è overlap, unisci senza spazio
                            full_text_parts[-1] = full_text_parts[-1] + chunk
                    else:
                        full_text_parts.append(chunk)
            
            # Unisci preservando paragrafi
            full_text = '\n\n'.join(full_text_parts)
            
            # Pulisci doppie newline multiple
            import re
            full_text = re.sub(r'\n{3,}', '\n\n', full_text)
        else:
            full_text = self.translated_text
        
        
        # Crea documento con template
        structure = self.original_data.get('structure', [])
        
        doc = TemplateManager.create_document_from_template(
            self.template_name,
            full_text,
            structure
        )
        
        
        # Verifica margini applicati
        section = doc.sections[0]
        
        # Aggiungi immagini tradotte/migliorate nelle posizioni originali se possibile
        if not remove_images and translated_images:
            # Per ora aggiungiamo alla fine, ma potremmo migliorare mappando alle posizioni originali
            doc.add_paragraph()  # Separatore
            for img_key, img_data in translated_images.items():
                if isinstance(img_data, dict):
                    img_data = img_data.get('data', img_data.get('image'))
                if img_data:
                    if isinstance(img_data, Image.Image):
                        # Salva in buffer temporaneo
                        img_buffer = io.BytesIO()
                        img_data.save(img_buffer, format='PNG')
                        img_buffer.seek(0)
                        self.add_translated_image(doc, img_buffer.getvalue())
                    else:
                        self.add_translated_image(doc, img_data)
        
        # Inserisci immagini generate AI nelle posizioni corrette
        if generated_images:
            
            # Prepara immagini per inserimento
            images_to_insert = {}
            for key, img_data in generated_images.items():
                if isinstance(img_data, dict):
                    position = img_data.get('position', -1)
                    if position >= 0:
                        images_to_insert[position] = img_data
            
            # Ricostruisci documento inserendo immagini nelle posizioni corrette
            if images_to_insert:
                from docx import Document as NewDocument
                new_doc = NewDocument()
                
                # Copia margini
                new_section = new_doc.sections[0]
                old_section = doc.sections[0]
                new_section.top_margin = old_section.top_margin
                new_section.bottom_margin = old_section.bottom_margin
                new_section.left_margin = old_section.left_margin
                new_section.right_margin = old_section.right_margin
                
                # Copia paragrafi e inserisci immagini nelle posizioni corrette
                para_idx = 0
                for para in doc.paragraphs:
                    # Copia paragrafo preservando formattazione
                    new_para = new_doc.add_paragraph()
                    for run in para.runs:
                        new_run = new_para.add_run(run.text)
                        if run.bold is not None:
                            new_run.bold = run.bold
                        if run.italic is not None:
                            new_run.italic = run.italic
                        if run.font.size:
                            new_run.font.size = run.font.size
                        if run.font.name:
                            new_run.font.name = run.font.name
                    if para.alignment:
                        new_para.alignment = para.alignment
                    if para.style:
                        try:
                            new_para.style = para.style
                        except:
                            pass
                    
                    para_idx += 1
                    
                    # Inserisci immagine dopo questo paragrafo se necessario
                    if para_idx - 1 in images_to_insert:
                        img_data_insert = images_to_insert[para_idx - 1]
                        img_insert = img_data_insert.get('image')
                        title_insert = img_data_insert.get('title', f'Immagine')
                        if img_insert:
                            new_doc.add_paragraph()  # Spaziatura
                            if title_insert:
                                title_para = new_doc.add_paragraph()
                                title_run = title_para.add_run(title_insert)
                                title_run.bold = True
                                title_para.alignment = 1  # Centrato
                            if isinstance(img_insert, Image.Image):
                                self.add_pil_image(new_doc, img_insert, title_insert)
                            else:
                                self.add_image_from_file(new_doc, img_insert)
                            new_doc.add_paragraph()  # Spaziatura dopo
                
                # Inserisci eventuali immagini rimanenti alla fine
                remaining_images = {pos: img for pos, img in images_to_insert.items() if pos >= para_idx}
                if remaining_images:
                    sorted_remaining = sorted(remaining_images.items())
                    for position, img_data_rem in sorted_remaining:
                        img_rem = img_data_rem.get('image')
                        title_rem = img_data_rem.get('title', f'Immagine')
                        if img_rem:
                            new_doc.add_paragraph()
                            if title_rem:
                                title_para = new_doc.add_paragraph()
                                title_run = title_para.add_run(title_rem)
                                title_run.bold = True
                                title_para.alignment = 1
                            if isinstance(img_rem, Image.Image):
                                self.add_pil_image(new_doc, img_rem, title_rem)
                            else:
                                self.add_image_from_file(new_doc, img_rem)
                            new_doc.add_paragraph()
                
                # Sostituisci documento
                doc = new_doc
        
        # Prepara domande e approfondimenti per inserimento nelle posizioni corrette
        questions_to_insert = {}
        if questions_content:
            for key, content in questions_content.items():
                if isinstance(content, dict):
                    position = content.get('position', -1)
                    if position >= 0:
                        questions_to_insert[position] = content
        
        insights_to_insert = {}
        if insights_content:
            for key, content in insights_content.items():
                if isinstance(content, dict):
                    position = content.get('position', -1)
                    if position >= 0:
                        insights_to_insert[position] = content
        
        # Inserisci domande e approfondimenti nelle posizioni corrette
        if questions_to_insert or insights_to_insert:
            # Ricostruisci documento inserendo domande e approfondimenti nelle posizioni corrette
            from docx import Document as NewDocument
            new_doc = NewDocument()
            
            # Copia margini
            new_section = new_doc.sections[0]
            old_section = doc.sections[0]
            new_section.top_margin = old_section.top_margin
            new_section.bottom_margin = old_section.bottom_margin
            new_section.left_margin = old_section.left_margin
            new_section.right_margin = old_section.right_margin
            
            # Copia paragrafi e inserisci domande/approfondimenti nelle posizioni corrette
            para_idx = 0
            for para in doc.paragraphs:
                # Copia paragrafo preservando formattazione
                new_para = new_doc.add_paragraph()
                for run in para.runs:
                    new_run = new_para.add_run(run.text)
                    if run.bold is not None:
                        new_run.bold = run.bold
                    if run.italic is not None:
                        new_run.italic = run.italic
                    if run.font.size:
                        new_run.font.size = run.font.size
                    if run.font.name:
                        new_run.font.name = run.font.name
                if para.alignment:
                    new_para.alignment = para.alignment
                if para.style:
                    try:
                        new_para.style = para.style
                    except:
                        pass
                
                para_idx += 1
                
                # Inserisci domande dopo questo paragrafo se necessario
                if para_idx - 1 in questions_to_insert:
                    self._insert_questions_at_position(new_doc, questions_to_insert[para_idx - 1])
                
                # Inserisci approfondimenti dopo questo paragrafo se necessario
                if para_idx - 1 in insights_to_insert:
                    self._insert_insights_at_position(new_doc, insights_to_insert[para_idx - 1])
            
            # Inserisci eventuali domande e approfondimenti rimanenti alla fine
            remaining_questions = {pos: content for pos, content in questions_to_insert.items() if pos >= para_idx}
            remaining_insights = {pos: content for pos, content in insights_to_insert.items() if pos >= para_idx}
            
            if remaining_questions or remaining_insights:
                all_remaining = []
                for pos, content in remaining_questions.items():
                    all_remaining.append((pos, 'questions', content))
                for pos, content in remaining_insights.items():
                    all_remaining.append((pos, 'insights', content))
                
                sorted_remaining = sorted(all_remaining, key=lambda x: x[0])
                for position, content_type, content in sorted_remaining:
                    if content_type == 'questions':
                        self._insert_questions_at_position(new_doc, content)
                    else:
                        self._insert_insights_at_position(new_doc, content)
            
            doc = new_doc
        
        # Aggiungi domande e approfondimenti senza posizione specifica (alla fine)
        questions_without_position = {}
        if questions_content:
            for key, content in questions_content.items():
                if isinstance(content, dict):
                    if content.get('position', -1) < 0:
                        questions_without_position[key] = content
                else:
                    questions_without_position[key] = content
        
        insights_without_position = {}
        if insights_content:
            for key, content in insights_content.items():
                if isinstance(content, dict):
                    if content.get('position', -1) < 0:
                        insights_without_position[key] = content
                else:
                    insights_without_position[key] = content
        
        if questions_without_position or insights_without_position:
            self._add_additional_content(doc, questions_without_position, insights_without_position)
        
        # Salva
        doc.save(output_path)
    
    def _insert_questions_at_position(self, doc: Document, content: Dict):
        """Inserisci domande in una posizione specifica del documento"""
        from docx.shared import Pt
        
        if isinstance(content, dict):
            title = content.get('title', 'Domande di verifica')
            questions = content.get('questions', '')
        else:
            title = 'Domande di verifica'
            questions = content
        
        if questions:
            # Aggiungi separatore
            doc.add_paragraph()
            
            # Aggiungi titolo sezione
            title_para = doc.add_paragraph()
            title_run = title_para.add_run(f"❓ {title}")
            title_run.bold = True
            title_run.font.size = Pt(14)
            title_para.paragraph_format.space_before = Pt(12)
            title_para.paragraph_format.space_after = Pt(6)
            
            # Aggiungi domande
            for line in questions.split('\n'):
                line = line.strip()
                if line:
                    para = doc.add_paragraph(line)
                    para.paragraph_format.space_after = Pt(6)
                    para.paragraph_format.left_indent = Inches(0.25)
    
    def _insert_insights_at_position(self, doc: Document, content: Dict):
        """Inserisci approfondimenti in una posizione specifica del documento"""
        from docx.shared import Pt
        
        if isinstance(content, dict):
            title = content.get('title', 'Approfondimenti')
            insights = content.get('insights', '')
        else:
            title = 'Approfondimenti'
            insights = content
        
        if insights:
            # Aggiungi separatore
            doc.add_paragraph()
            
            # Aggiungi titolo sezione
            title_para = doc.add_paragraph()
            title_run = title_para.add_run(f"💡 {title}")
            title_run.bold = True
            title_run.font.size = Pt(14)
            title_para.paragraph_format.space_before = Pt(12)
            title_para.paragraph_format.space_after = Pt(6)
            
            # Aggiungi approfondimenti
            for line in insights.split('\n'):
                line = line.strip()
                if line:
                    para = doc.add_paragraph(line)
                    para.paragraph_format.space_after = Pt(6)
                    para.paragraph_format.left_indent = Inches(0.25)
    
    def _add_additional_content(
        self,
        doc: Document,
        questions_content: Optional[Dict] = None,
        insights_content: Optional[Dict] = None
    ):
        """Aggiunge domande e approfondimenti al documento (alla fine)"""
        from docx.shared import Pt
        
        # Aggiungi domande
        if questions_content:
            for key, content in questions_content.items():
                if isinstance(content, dict):
                    # Contenuto per capitolo
                    title = content.get('title', 'Domande di verifica')
                    questions = content.get('questions', '')
                    position = content.get('position', -1)
                else:
                    # Contenuto per documento completo
                    title = 'Domande di verifica'
                    questions = content
                    position = -1
                
                if questions:
                    # Aggiungi separatore
                    doc.add_paragraph()
                    
                    # Aggiungi titolo sezione
                    title_para = doc.add_paragraph()
                    title_run = title_para.add_run(f"❓ {title}")
                    title_run.bold = True
                    title_run.font.size = Pt(14)
                    title_para.paragraph_format.space_before = Pt(12)
                    title_para.paragraph_format.space_after = Pt(6)
                    
                    # Aggiungi domande
                    for line in questions.split('\n'):
                        line = line.strip()
                        if line:
                            para = doc.add_paragraph(line)
                            para.paragraph_format.space_after = Pt(6)
                            para.paragraph_format.left_indent = Inches(0.25)
        
        # Aggiungi approfondimenti
        if insights_content:
            for key, content in insights_content.items():
                if isinstance(content, dict):
                    # Contenuto per capitolo
                    title = content.get('title', 'Approfondimenti')
                    insights = content.get('insights', '')
                    position = content.get('position', -1)
                else:
                    # Contenuto per documento completo
                    title = 'Approfondimenti'
                    insights = content
                    position = -1
                
                if insights:
                    # Aggiungi separatore
                    doc.add_paragraph()
                    
                    # Aggiungi titolo sezione
                    title_para = doc.add_paragraph()
                    title_run = title_para.add_run(f"🔍 {title}")
                    title_run.bold = True
                    title_run.font.size = Pt(14)
                    title_para.paragraph_format.space_before = Pt(12)
                    title_para.paragraph_format.space_after = Pt(6)
                    
                    # Aggiungi approfondimenti
                    for line in insights.split('\n'):
                        line = line.strip()
                        if line:
                            para = doc.add_paragraph(line)
                            para.paragraph_format.space_after = Pt(6)
                            if line.startswith(('#', '##', '###', '*', '-', '•')):
                                # Probabilmente un titolo o elemento lista
                                para.paragraph_format.left_indent = Inches(0.25)

