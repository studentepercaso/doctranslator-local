"""
OCR tramite Tesseract
"""
import pytesseract
from PIL import Image
from typing import List, Dict, Tuple
import io


class TesseractOCR:
    """Wrapper per Tesseract OCR"""
    
    def __init__(self, lang: str = 'ita+eng'):
        """
        Args:
            lang: Lingue per OCR (formato Tesseract: 'ita+eng')
        """
        self.lang = lang
    
    def extract_text(self, image: Image.Image) -> str:
        """Estrae testo da immagine"""
        try:
            text = pytesseract.image_to_string(image, lang=self.lang)
            return text.strip()
        except Exception as e:
            print(f"Errore OCR: {e}")
            return ""
    
    def extract_with_boxes(self, image: Image.Image) -> List[Dict]:
        """
        Estrae testo con bounding boxes
        
        Returns:
            Lista di dict con 'text', 'left', 'top', 'width', 'height'
        """
        try:
            data = pytesseract.image_to_data(image, lang=self.lang, output_type=pytesseract.Output.DICT)
            
            boxes = []
            n_boxes = len(data['text'])
            
            for i in range(n_boxes):
                text = data['text'][i].strip()
                if text and int(data['conf'][i]) > 30:  # Filtra confidenza bassa
                    boxes.append({
                        'text': text,
                        'left': data['left'][i],
                        'top': data['top'][i],
                        'width': data['width'][i],
                        'height': data['height'][i],
                        'confidence': data['conf'][i]
                    })
            
            return boxes
        except Exception as e:
            print(f"Errore OCR con boxes: {e}")
            return []
    
    def get_lang_code(self, lang_name: str) -> str:
        """Converte nome lingua in codice Tesseract"""
        lang_map = {
            'IT': 'ita',
            'EN': 'eng',
            'FR': 'fra',
            'ES': 'spa',
            'DE': 'deu',
            'PT': 'por',
            'NL': 'nld',
            'PL': 'pol',
            'RO': 'ron',
            'TR': 'tur',
            'AR': 'ara'
        }
        return lang_map.get(lang_name.upper(), 'eng')

