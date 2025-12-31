"""
Overlay testo tradotto su immagini
"""
from PIL import Image, ImageDraw, ImageFont
from typing import List, Dict, Optional
import io


class ImageOverlay:
    """Sovrappone testo tradotto su immagini"""
    
    def __init__(self):
        self.default_font_size = 20
    
    def overlay_text(
        self,
        image: Image.Image,
        text_boxes: List[Dict],
        translated_texts: List[str]
    ) -> Image.Image:
        """
        Sovrappone testo tradotto su immagine
        
        Args:
            image: Immagine originale
            text_boxes: Lista di bounding boxes originali
            translated_texts: Lista di testi tradotti (stesso ordine)
        
        Returns:
            Immagine modificata
        """
        # Crea copia immagine
        result_image = image.copy()
        draw = ImageDraw.Draw(result_image)
        
        # Prova a caricare font, fallback a default
        try:
            font = ImageFont.truetype("arial.ttf", self.default_font_size)
        except:
            try:
                font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", self.default_font_size)
            except:
                font = ImageFont.load_default()
        
        # Per ogni box, copri area e scrivi testo tradotto
        for box, translated in zip(text_boxes, translated_texts):
            if not translated or not translated.strip():
                continue
            
            left = box['left']
            top = box['top']
            width = box['width']
            height = box['height']
            
            # Estendi leggermente l'area per margine
            margin = 5
            rect_left = max(0, left - margin)
            rect_top = max(0, top - margin)
            rect_right = min(image.width, left + width + margin)
            rect_bottom = min(image.height, top + height + margin)
            
            # Disegna rettangolo chiaro per coprire testo originale
            draw.rectangle(
                [rect_left, rect_top, rect_right, rect_bottom],
                fill=(255, 255, 255, 230)  # Bianco semi-trasparente
            )
            
            # Calcola dimensione font adatta
            font_size = self._calculate_font_size(translated, width, height, font)
            try:
                overlay_font = ImageFont.truetype("arial.ttf", font_size)
            except:
                try:
                    overlay_font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", font_size)
                except:
                    overlay_font = ImageFont.load_default()
            
            # Scrivi testo tradotto
            # Wrappa testo se necessario
            wrapped_text = self._wrap_text(translated, width, overlay_font)
            
            # Calcola posizione verticale centrata
            text_bbox = draw.textbbox((0, 0), wrapped_text, font=overlay_font)
            text_height = text_bbox[3] - text_bbox[1]
            text_y = top + (height - text_height) // 2
            
            draw.text(
                (left, text_y),
                wrapped_text,
                fill=(0, 0, 0),  # Nero
                font=overlay_font
            )
        
        return result_image
    
    def _calculate_font_size(self, text: str, max_width: int, max_height: int, base_font) -> int:
        """Calcola dimensione font adatta"""
        # Prova dimensioni decrescenti
        for size in range(self.default_font_size, 8, -2):
            try:
                test_font = ImageFont.truetype("arial.ttf", size)
            except:
                try:
                    test_font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)
                except:
                    test_font = ImageFont.load_default()
            
            # Stima dimensione testo
            # Semplificato: assume che ogni carattere sia largo ~size/2
            estimated_width = len(text) * (size / 2)
            if estimated_width <= max_width * 0.9:
                return size
        
        return 10  # Minimo
    
    def _wrap_text(self, text: str, max_width: int, font) -> str:
        """Wrappa testo per adattarlo alla larghezza"""
        # Semplificato: wrappa su spazi
        words = text.split()
        lines = []
        current_line = []
        
        for word in words:
            test_line = ' '.join(current_line + [word])
            # Stima larghezza (approssimativa)
            estimated_width = len(test_line) * 10  # Approssimazione
            
            if estimated_width <= max_width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
        
        if current_line:
            lines.append(' '.join(current_line))
        
        return '\n'.join(lines) if lines else text

