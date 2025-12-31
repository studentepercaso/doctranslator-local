"""
Estrattore contenuto da PPTX
"""
from pathlib import Path
from typing import Dict, List, Optional
from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.shapes.picture import Picture
from pptx.shapes.autoshape import Shape
from pptx.shapes.group import GroupShape
from PIL import Image
import io


class PPTXExtractor:
    """Estrae testo, note e immagini da PPTX"""
    
    def __init__(self, pptx_path: str):
        self.pptx_path = Path(pptx_path)
        self.prs: Optional[Presentation] = None
    
    def extract(self) -> Dict:
        """
        Estrae contenuto dal PPTX
        
        Returns:
            Dict con 'text', 'slides', 'images', 'notes'
        """
        try:
            self.prs = Presentation(self.pptx_path)
        except Exception as e:
            raise Exception(f"Errore apertura PPTX: {e}")
        
        slides_data = []
        all_text = []
        all_images = []
        notes_text = []
        
        for slide_idx, slide in enumerate(self.prs.slides):
            slide_text_parts = []
            slide_images = []
            
            # Estrai testo da shapes
            for shape in slide.shapes:
                shape_data = self._extract_shape(shape, slide_idx)
                
                if shape_data['text']:
                    slide_text_parts.append(shape_data['text'])
                    all_text.append(shape_data['text'])
                
                if shape_data['image']:
                    slide_images.append(shape_data['image'])
                    all_images.append({
                        'slide': slide_idx,
                        'data': shape_data['image']
                    })
            
            # Estrai note
            if slide.has_notes_slide:
                notes_slide = slide.notes_slide
                notes_text_part = []
                for shape in notes_slide.shapes:
                    if hasattr(shape, 'text') and shape.text:
                        notes_text_part.append(shape.text)
                
                if notes_text_part:
                    notes_text.append({
                        'slide': slide_idx,
                        'text': '\n'.join(notes_text_part)
                    })
                    all_text.append(f"[Note slide {slide_idx + 1}]\n" + '\n'.join(notes_text_part))
            
            slides_data.append({
                'index': slide_idx,
                'text': '\n'.join(slide_text_parts),
                'shapes_count': len(slide.shapes)
            })
        
        return {
            'text': '\n\n'.join(all_text),
            'slides': slides_data,
            'images': all_images,
            'notes': notes_text,
            'presentation': self.prs,  # Mantieni riferimento per rebuilders
            'pptx_path': str(self.pptx_path)  # Salva percorso per clonare
        }
    
    def _extract_shape(self, shape: BaseShape, slide_idx: int) -> Dict:
        """Estrae contenuto da una shape"""
        result = {
            'text': '',
            'image': None
        }
        
        # Shape con testo
        if hasattr(shape, 'text') and shape.text:
            result['text'] = shape.text.strip()
        
        # Tabella
        if hasattr(shape, 'table') and shape.table:
            try:
                table = shape.table
                table_text = []
                for row in table.rows:
                    cells_text = []
                    for cell in row.cells:
                        if hasattr(cell, 'text') and cell.text:
                            cells_text.append(cell.text.strip())
                    if cells_text:
                        table_text.append(' | '.join(cells_text))
                if table_text:
                    result['text'] = '\n'.join(table_text)
            except Exception:
                pass
        
        # Immagine
        if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE
            try:
                image = shape.image
                result['image'] = image.blob
            except Exception:
                pass
        
        # Group shape (ricorsivo)
        if hasattr(shape, 'shapes'):
            group_texts = []
            for sub_shape in shape.shapes:
                sub_data = self._extract_shape(sub_shape, slide_idx)
                if sub_data['text']:
                    group_texts.append(sub_data['text'])
                if sub_data['image']:
                    result['image'] = sub_data['image']
            if group_texts:
                result['text'] = '\n'.join(group_texts)
        
        return result

