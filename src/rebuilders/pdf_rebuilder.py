"""
Ricostruttore PDF con testo tradotto
"""
from pathlib import Path
from typing import Dict, List, Optional
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.pdfgen import canvas
from reportlab.lib.enums import TA_LEFT
from PIL import Image
import io


class PDFRebuilder:
    """Ricostruisce PDF con testo tradotto"""
    
    def __init__(self, original_data: Dict, translated_text: str):
        """
        Args:
            original_data: Dati estratti dall'extractor
            translated_text: Testo completo tradotto
        """
        self.original_data = original_data
        self.translated_text = translated_text
    
    def rebuild(self, output_path: str, translated_images: Optional[List] = None, remove_images: bool = False):
        """
        Ricostruisce il PDF
        
        Args:
            output_path: Percorso file output
            translated_images: Lista di immagini tradotte (opzionale)
            remove_images: Se True, non aggiunge immagini
        """
        # Crea PDF con reportlab
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )
        
        # Stili
        styles = getSampleStyleSheet()
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontSize=11,
            leading=14,
            alignment=TA_LEFT
        )
        
        # Costruisci contenuto
        story = []
        
        # Divide testo in paragrafi
        paragraphs = self.translated_text.split('\n\n')
        
        for para_text in paragraphs:
            para_text = para_text.strip()
            if para_text:
                # Escape HTML per reportlab
                para_text = para_text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                story.append(Paragraph(para_text, normal_style))
                story.append(Spacer(1, 12))
        
        # Se ci sono immagini tradotte e non devono essere rimosse, aggiungile
        if translated_images and not remove_images:
            for img_data in translated_images:
                try:
                    img = Image.open(io.BytesIO(img_data))
                    # Converti in formato compatibile reportlab
                    img_buffer = io.BytesIO()
                    img.save(img_buffer, format='PNG')
                    img_buffer.seek(0)
                    
                    from reportlab.platypus import Image as RLImage
                    story.append(RLImage(img_buffer, width=5*inch, height=3.75*inch))
                    story.append(Spacer(1, 12))
                except Exception as e:
                    print(f"Errore aggiunta immagine PDF: {e}")
        
        # Genera PDF
        doc.build(story)
    
    def rebuild_from_images(self, output_path: str, translated_page_images: List[Image.Image]):
        """
        Ricostruisce PDF da immagini di pagine tradotte
        
        Args:
            output_path: Percorso file output
            translated_page_images: Lista di immagini PIL delle pagine tradotte
        """
        from reportlab.pdfgen import canvas
        from reportlab.lib.utils import ImageReader
        
        c = canvas.Canvas(output_path, pagesize=A4)
        page_width, page_height = A4
        
        for img in translated_page_images:
            # Adatta immagine alla pagina
            img_width, img_height = img.size
            scale_w = page_width / img_width
            scale_h = page_height / img_height
            scale = min(scale_w, scale_h)
            
            new_width = img_width * scale
            new_height = img_height * scale
            
            x = (page_width - new_width) / 2
            y = (page_height - new_height) / 2
            
            # Aggiungi immagine
            img_buffer = io.BytesIO()
            img.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            
            c.drawImage(ImageReader(img_buffer), x, y, width=new_width, height=new_height)
            c.showPage()
        
        c.save()

