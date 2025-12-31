"""
Estrattore contenuto da PDF
"""
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import PyPDF2
from pdf2image import convert_from_path
from PIL import Image
import io

# Import opzionale per fitz (PyMuPDF) - più potente per estrazione immagini
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False


class PDFExtractor:
    """Estrae testo e immagini da PDF"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        self.is_scanned = None
        self.text_content = ""
        self.images: List[Dict] = []  # Lista di dict con 'page', 'image', 'data', 'position'
    
    def extract(self, force_ocr: bool = False) -> Dict:
        """
        Estrae contenuto dal PDF
        
        Args:
            force_ocr: Se True, forza OCR anche se PDF sembra testuale
        
        Returns:
            Dict con 'text', 'is_scanned', 'images', 'num_pages'
        """
        # Prova estrazione testo
        text_content = self._extract_text()
        
        # Estrai immagini embedded
        self._extract_embedded_images()
        
        # Determina se è scansionato
        # Considera scansionato se estrae meno di 100 caratteri per pagina
        num_pages = self._get_num_pages()
        threshold = num_pages * 100
        
        if len(text_content.strip()) < threshold or force_ocr:
            self.is_scanned = True
            # Per ora, restituiamo il testo estratto (OCR sarà gestito altrove)
        else:
            self.is_scanned = False
        
        result = {
            'text': text_content,
            'is_scanned': self.is_scanned,
            'images': self.images,
            'num_pages': num_pages,
            'pages': []  # Per compatibilità con rebuilders
        }
        
        return result
    
    def _extract_embedded_images(self):
        """Estrae immagini embedded dal PDF"""
        self.images = []
        
        # Metodo 1: Usa PyMuPDF (fitz) se disponibile - più affidabile
        if PYMUPDF_AVAILABLE:
            try:
                self._extract_images_with_pymupdf()
                if self.images:
                    print(f"[PDFExtractor] Estratte {len(self.images)} immagini con PyMuPDF")
                    return
            except Exception as e:
                print(f"[PDFExtractor] Errore PyMuPDF: {e}, provo metodo alternativo")
        
        # Metodo 2: Usa PyPDF2 (meno affidabile ma sempre disponibile)
        try:
            self._extract_images_with_pypdf2()
            if self.images:
                print(f"[PDFExtractor] Estratte {len(self.images)} immagini con PyPDF2")
        except Exception as e:
            print(f"[PDFExtractor] Errore estrazione immagini: {e}")
    
    def _extract_images_with_pymupdf(self):
        """Estrae immagini usando PyMuPDF (fitz)"""
        doc = fitz.open(str(self.pdf_path))
        image_count = 0
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            image_list = page.get_images(full=True)
            
            for img_index, img in enumerate(image_list):
                try:
                    xref = img[0]
                    base_image = doc.extract_image(xref)
                    
                    if base_image:
                        image_bytes = base_image["image"]
                        image_ext = base_image.get("ext", "png")
                        
                        # Converti in PIL Image
                        pil_image = Image.open(io.BytesIO(image_bytes))
                        
                        # Filtra immagini troppo piccole (probabilmente icone o artefatti)
                        if pil_image.width >= 50 and pil_image.height >= 50:
                            self.images.append({
                                'page': page_num,
                                'index': img_index,
                                'image': pil_image,
                                'data': image_bytes,
                                'format': image_ext.upper(),
                                'position': 1000 + image_count,  # Posizione relativa
                                'width': pil_image.width,
                                'height': pil_image.height
                            })
                            image_count += 1
                except Exception as e:
                    print(f"[PDFExtractor] Errore immagine pagina {page_num}, indice {img_index}: {e}")
        
        doc.close()
    
    def _extract_images_with_pypdf2(self):
        """Estrae immagini usando PyPDF2 (fallback)"""
        with open(self.pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            image_count = 0
            
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    # PyPDF2 >= 3.0 usa page.images
                    if hasattr(page, 'images'):
                        for img_index, image in enumerate(page.images):
                            try:
                                # image.data contiene i bytes
                                image_bytes = image.data
                                pil_image = Image.open(io.BytesIO(image_bytes))
                                
                                # Filtra immagini troppo piccole
                                if pil_image.width >= 50 and pil_image.height >= 50:
                                    self.images.append({
                                        'page': page_num,
                                        'index': img_index,
                                        'image': pil_image,
                                        'data': image_bytes,
                                        'format': pil_image.format or 'PNG',
                                        'position': 1000 + image_count,
                                        'width': pil_image.width,
                                        'height': pil_image.height
                                    })
                                    image_count += 1
                            except Exception as e:
                                print(f"[PDFExtractor] Errore immagine {img_index} pagina {page_num}: {e}")
                    else:
                        # Metodo vecchio per PyPDF2 < 3.0
                        if '/XObject' in page.get('/Resources', {}):
                            x_objects = page['/Resources']['/XObject'].get_object()
                            for obj_name in x_objects:
                                obj = x_objects[obj_name]
                                if obj.get('/Subtype') == '/Image':
                                    try:
                                        # Estrai dati immagine
                                        if '/Filter' in obj:
                                            filter_type = obj['/Filter']
                                            if filter_type == '/DCTDecode':
                                                # JPEG
                                                image_bytes = obj._data
                                                pil_image = Image.open(io.BytesIO(image_bytes))
                                            elif filter_type == '/FlateDecode':
                                                # PNG/raw
                                                width = obj.get('/Width', 100)
                                                height = obj.get('/Height', 100)
                                                color_space = obj.get('/ColorSpace', '/DeviceRGB')
                                                
                                                image_bytes = obj._data
                                                mode = 'RGB' if color_space == '/DeviceRGB' else 'L'
                                                pil_image = Image.frombytes(mode, (width, height), image_bytes)
                                            else:
                                                continue
                                            
                                            if pil_image.width >= 50 and pil_image.height >= 50:
                                                self.images.append({
                                                    'page': page_num,
                                                    'index': image_count,
                                                    'image': pil_image,
                                                    'data': image_bytes,
                                                    'format': 'JPEG' if filter_type == '/DCTDecode' else 'PNG',
                                                    'position': 1000 + image_count,
                                                    'width': pil_image.width,
                                                    'height': pil_image.height
                                                })
                                                image_count += 1
                                    except Exception as e:
                                        pass  # Ignora errori di singole immagini
                except Exception as e:
                    print(f"[PDFExtractor] Errore pagina {page_num}: {e}")
    
    def _extract_text(self) -> str:
        """Estrae testo dal PDF"""
        text_parts = []
        
        try:
            with open(self.pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num, page in enumerate(pdf_reader.pages):
                    try:
                        text = page.extract_text()
                        if text:
                            text_parts.append(text)
                    except Exception as e:
                        print(f"Errore estrazione testo pagina {page_num}: {e}")
                        text_parts.append("")
        
        except Exception as e:
            print(f"Errore lettura PDF: {e}")
        
        return "\n\n".join(text_parts)
    
    def _get_num_pages(self) -> int:
        """Ottiene numero di pagine"""
        try:
            with open(self.pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                return len(pdf_reader.pages)
        except Exception:
            return 0
    
    def extract_images_from_pages(self) -> List[Image.Image]:
        """Estrae immagini dalle pagine PDF (converte pagine in immagini)"""
        try:
            images = convert_from_path(str(self.pdf_path), dpi=200)
            return images
        except Exception as e:
            print(f"Errore estrazione immagini PDF: {e}")
            return []
    
    def get_page_images(self) -> List[Tuple[int, Image.Image]]:
        """Ottiene immagini delle pagine (per OCR)"""
        images = self.extract_images_from_pages()
        return [(i, img) for i, img in enumerate(images)]

