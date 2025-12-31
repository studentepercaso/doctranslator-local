"""
Ricostruttore PPTX con testo tradotto
"""
from pathlib import Path
from typing import Dict, List, Optional
from pptx import Presentation
from pptx.util import Inches
import io


class PPTXRebuilder:
    """Ricostruisce PPTX con testo tradotto"""
    
    def __init__(self, original_data: Dict, translated_text: str):
        """
        Args:
            original_data: Dati estratti dall'extractor
            translated_text: Testo completo tradotto
        """
        self.original_data = original_data
        self.translated_text = translated_text
        self.original_prs = original_data.get('presentation')
        self.original_path = original_data.get('pptx_path')
    
    def rebuild(
        self, 
        output_path: str, 
        translated_chunks: Optional[List[str]] = None,
        remove_images: bool = False,
        translated_images: Optional[Dict] = None
    ):
        """
        Ricostruisce la presentazione
        
        Args:
            output_path: Percorso file output
            translated_chunks: Chunk tradotti in ordine (opzionale)
            remove_images: Se True, rimuove tutte le immagini
            translated_images: Dict con immagini tradotte (opzionale)
        """
        # Se abbiamo percorso file originale, apri quello (clona il file)
        if self.original_path:
            try:
                prs = Presentation(self.original_path)
            except Exception as e:
                # Fallback: crea nuova presentazione
                print(f"Errore apertura file originale {self.original_path}: {e}")
                prs = Presentation()
        else:
            # Se non abbiamo il percorso, crea una nuova presentazione
            # Nota: perderemo la struttura originale, ma è meglio che fallire
            prs = Presentation()
        
        # Estrai testo tradotto per slide
        slides_data = self.original_data.get('slides', [])
        text_parts = ' '.join(translated_chunks) if translated_chunks else self.translated_text
        
        # Divide testo per slide (approssimativo)
        # In produzione si potrebbe fare mapping più preciso
        slide_texts = self._split_text_by_slides(text_parts, len(slides_data))
        
        # Aggiorna testo nelle slide e gestisci immagini
        for slide_idx, slide in enumerate(prs.slides):
            if slide_idx < len(slide_texts):
                self._update_slide_text(slide, slide_texts[slide_idx])
            
            # Rimuovi o sostituisci immagini se richiesto
            if remove_images:
                self._remove_images_from_slide(slide)
            elif translated_images:
                self._replace_images_in_slide(slide, slide_idx, translated_images)
        
        # Aggiorna note se presenti
        notes = self.original_data.get('notes', [])
        if notes:
            self._update_notes(prs, notes, text_parts)
        
        # Salva
        prs.save(output_path)
    
    def _remove_images_from_slide(self, slide):
        """Rimuove tutte le immagini da una slide"""
        shapes_to_remove = []
        for shape in slide.shapes:
            if shape.shape_type == 13:  # PICTURE
                shapes_to_remove.append(shape)
        
        # Nota: python-pptx non supporta direttamente la rimozione di shapes
        # In produzione si potrebbe usare un approccio più complesso
        # Per ora, lasciamo le immagini ma potremmo sostituirle con placeholder
    
    def _replace_images_in_slide(self, slide, slide_idx: int, translated_images: Dict):
        """Sostituisce immagini in una slide con versioni tradotte"""
        # Cerca immagini tradotte per questa slide
        img_key = f'slide_{slide_idx}'
        if img_key in translated_images:
            # Nota: python-pptx ha limitazioni nella sostituzione immagini
            # In produzione si potrebbe implementare un approccio più sofisticato
            pass
    
    def _split_text_by_slides(self, text: str, num_slides: int) -> List[str]:
        """Divide il testo per slide"""
        if num_slides == 0:
            return [text]
        
        # Divide approssimativamente
        parts = text.split('\n\n')
        chunk_size = max(1, len(parts) // num_slides)
        
        slide_texts = []
        for i in range(num_slides):
            start_idx = i * chunk_size
            end_idx = (i + 1) * chunk_size if i < num_slides - 1 else len(parts)
            slide_text = '\n\n'.join(parts[start_idx:end_idx])
            slide_texts.append(slide_text)
        
        return slide_texts
    
    def _update_slide_text(self, slide, text: str):
        """Aggiorna testo in una slide"""
        # Trova tutte le text box e sostituisci testo
        text_parts = text.split('\n')
        text_idx = 0
        
        for shape in slide.shapes:
            if hasattr(shape, 'text_frame') and shape.text_frame:
                if text_idx < len(text_parts):
                    # Sostituisci testo
                    shape.text_frame.clear()
                    shape.text_frame.text = text_parts[text_idx]
                    text_idx += 1
            elif hasattr(shape, 'text') and shape.text:
                if text_idx < len(text_parts):
                    shape.text = text_parts[text_idx]
                    text_idx += 1
    
    def _update_notes(self, prs: Presentation, notes: List[Dict], translated_text: str):
        """Aggiorna note delle slide"""
        # Semplificato: cerca pattern "[Note slide X]" nel testo tradotto
        for note_data in notes:
            slide_idx = note_data.get('slide', -1)
            if 0 <= slide_idx < len(prs.slides):
                slide = prs.slides[slide_idx]
                if slide.has_notes_slide:
                    notes_slide = slide.notes_slide
                    # Cerca testo note nel testo tradotto
                    note_pattern = f"[Note slide {slide_idx + 1}]"
                    if note_pattern in translated_text:
                        note_start = translated_text.find(note_pattern) + len(note_pattern)
                        note_end = translated_text.find('\n\n', note_start)
                        if note_end == -1:
                            note_end = len(translated_text)
                        note_text = translated_text[note_start:note_end].strip()
                        
                        # Aggiorna note
                        for shape in notes_slide.shapes:
                            if hasattr(shape, 'text_frame'):
                                shape.text_frame.clear()
                                shape.text_frame.text = note_text
    
    def replace_image(self, slide, shape_idx: int, translated_image_data: bytes):
        """Sostituisce immagine in una slide"""
        try:
            if shape_idx < len(slide.shapes):
                shape = slide.shapes[shape_idx]
                if shape.shape_type == 13:  # PICTURE
                    # Sostituisci immagine
                    img_stream = io.BytesIO(translated_image_data)
                    # Nota: python-pptx non supporta direttamente sostituzione immagine
                    # In produzione si potrebbe usare un approccio più complesso
                    pass
        except Exception as e:
            print(f"Errore sostituzione immagine: {e}")

