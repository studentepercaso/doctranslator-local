"""
Renderer PDF usando ReportLab (fallback)
"""
from pathlib import Path
from typing import Optional, Dict, List
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage, PageBreak
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage
import io


class ReportLabPDFRenderer:
    """Genera PDF usando ReportLab (fallback base)"""
    
    @staticmethod
    def check_available() -> bool:
        """ReportLab è sempre disponibile (dipendenza base)"""
        try:
            import reportlab
            return True
        except ImportError:
            return False
    
    @staticmethod
    def render(
        markdown_path: str,
        output_path: str = "output.pdf",
        page_size: str = "A4",
        margins: Optional[Dict[str, float]] = None
    ) -> bool:
        """
        Genera PDF da Markdown usando ReportLab
        
        Args:
            markdown_path: Percorso file Markdown
            output_path: Percorso file PDF output
            page_size: Dimensione pagina (A4, Letter)
            margins: Dict con margini in cm
        
        Returns:
            True se successo, False altrimenti
        """
        if not ReportLabPDFRenderer.check_available():
            raise RuntimeError("ReportLab non è disponibile")
        
        try:
            # Determina dimensione pagina
            pagesize = A4 if page_size.upper() == "A4" else letter
            
            # Margini di default
            if margins is None:
                margins = {"top": 2.5, "right": 2.5, "bottom": 2.5, "left": 2.5}
            
            # Crea documento
            doc = SimpleDocTemplate(
                output_path,
                pagesize=pagesize,
                rightMargin=margins["right"] * cm,
                leftMargin=margins["left"] * cm,
                topMargin=margins["top"] * cm,
                bottomMargin=margins["bottom"] * cm
            )
            
            # Stili
            styles = getSampleStyleSheet()
            normal_style = ParagraphStyle(
                'CustomNormal',
                parent=styles['Normal'],
                fontSize=11,
                leading=14,
                alignment=TA_LEFT,
                spaceAfter=12
            )
            
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                leading=22,
                alignment=TA_LEFT,
                spaceAfter=16,
                spaceBefore=12
            )
            
            heading1_style = ParagraphStyle(
                'CustomHeading1',
                parent=styles['Heading1'],
                fontSize=16,
                leading=20,
                alignment=TA_LEFT,
                spaceAfter=12,
                spaceBefore=12
            )
            
            heading2_style = ParagraphStyle(
                'CustomHeading2',
                parent=styles['Heading2'],
                fontSize=14,
                leading=18,
                alignment=TA_LEFT,
                spaceAfter=10,
                spaceBefore=10
            )
            
            # Leggi Markdown
            md_file = Path(markdown_path)
            if not md_file.exists():
                raise FileNotFoundError(f"File Markdown non trovato: {markdown_path}")
            
            markdown_content = md_file.read_text(encoding='utf-8')
            
            # Costruisci contenuto
            story = []
            
            # Parsing semplice Markdown
            lines = markdown_content.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    story.append(Spacer(1, 6))
                    continue
                
                # Heading
                if line.startswith('# '):
                    text = line[2:].strip()
                    story.append(Paragraph(text, title_style))
                elif line.startswith('## '):
                    text = line[3:].strip()
                    story.append(Paragraph(text, heading1_style))
                elif line.startswith('### '):
                    text = line[4:].strip()
                    story.append(Paragraph(text, heading2_style))
                elif line.startswith('- ') or line.startswith('* '):
                    # Lista
                    text = line[2:].strip()
                    story.append(Paragraph(f"• {text}", normal_style))
                else:
                    # Paragrafo normale
                    # Escape HTML per ReportLab
                    text = line.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    story.append(Paragraph(text, normal_style))
            
            # Genera PDF
            doc.build(story)
            return True
            
        except Exception as e:
            raise RuntimeError(f"Errore generazione PDF con ReportLab: {e}")


