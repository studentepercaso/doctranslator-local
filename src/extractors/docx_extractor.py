"""
Estrattore contenuto da DOCX
"""
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from docx import Document
from docx.document import Document as DocumentType
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image
import io


class DOCXExtractor:
    """Estrae testo, tabelle e immagini da DOCX"""
    
    def __init__(self, docx_path: str):
        self.docx_path = Path(docx_path)
        self.doc: Optional[DocumentType] = None
    
    def extract(self) -> Dict:
        """
        Estrae contenuto dal DOCX
        
        Returns:
            Dict con 'text', 'tables', 'images', 'structure'
        """
        try:
            self.doc = Document(self.docx_path)
        except Exception as e:
            raise Exception(f"Errore apertura DOCX: {e}")
        
        # Estrai testo e struttura
        text_parts = []
        tables_data = []
        images_data = []
        structure = []  # Per ricostruzione: 'paragraph' o 'table'
        
        # Itera elementi in ordine
        for element in self.doc.element.body:
            if isinstance(element, CT_P):
                # Paragrafo
                para = Paragraph(element, self.doc)
                text = para.text.strip()
                if text:
                    text_parts.append(text)
                    # Estrai formattazione del paragrafo
                    para_format = {
                        'alignment': para.alignment,
                        'style': para.style.name if para.style else None,
                        'runs': []
                    }
                    # Estrai formattazione di ogni run
                    for run in para.runs:
                        run_format = {
                            'text': run.text,
                            'bold': run.bold,
                            'italic': run.italic,
                            'underline': run.underline,
                            'font_name': run.font.name if run.font.name else None,
                            'font_size': run.font.size.pt if run.font.size else None,
                            'font_color': str(run.font.color.rgb) if run.font.color and run.font.color.rgb else None
                        }
                        para_format['runs'].append(run_format)
                    
                    structure.append({
                        'type': 'paragraph', 
                        'text': text,
                        'formatting': para_format
                    })
                
                # Cerca immagini nel paragrafo
                for run in para.runs:
                    for drawing in run.element.iter():
                        if 'pic:pic' in str(drawing.tag):
                            img_data = self._extract_image_from_run(run)
                            if img_data:
                                images_data.append({
                                    'type': 'inline',
                                    'data': img_data,
                                    'position': len(structure) - 1
                                })
            
            elif isinstance(element, CT_Tbl):
                # Tabella
                table = Table(element, self.doc)
                table_text = self._extract_table_text(table)
                tables_data.append({
                    'rows': len(table.rows),
                    'cols': len(table.columns) if table.rows else 0,
                    'data': table_text
                })
                structure.append({
                    'type': 'table',
                    'table_index': len(tables_data) - 1
                })
                text_parts.append(table_text)
        
        # Estrai immagini embedded
        embedded_images = self._extract_embedded_images()
        images_data.extend(embedded_images)
        
        return {
            'text': '\n\n'.join(text_parts),
            'tables': tables_data,
            'images': images_data,
            'structure': structure,
            'document': self.doc  # Mantieni riferimento per rebuilders
        }
    
    def _extract_table_text(self, table: Table) -> str:
        """Estrae testo da tabella cella per cella"""
        rows_text = []
        for row in table.rows:
            cells_text = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                cells_text.append(cell_text)
            rows_text.append(' | '.join(cells_text))
        return '\n'.join(rows_text)
    
    def _extract_image_from_run(self, run) -> Optional[bytes]:
        """Estrae immagine da run (semplificato)"""
        try:
            # Cerca relazioni immagine
            for rel in run.part.rels.values():
                if "image" in rel.target_ref:
                    return rel.target_part.blob
        except Exception:
            pass
        return None
    
    def _extract_embedded_images(self) -> List[Dict]:
        """Estrae tutte le immagini embedded"""
        images = []
        try:
            # Itera tutte le relazioni del documento
            for rel in self.doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        img_data = rel.target_part.blob
                        images.append({
                            'type': 'embedded',
                            'data': img_data,
                            'position': -1  # Posizione sconosciuta
                        })
                    except Exception:
                        pass
        except Exception:
            pass
        return images

