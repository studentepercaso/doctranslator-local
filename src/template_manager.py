"""
Gestore template per riformattazione documenti tradotti
"""
from pathlib import Path
from typing import Dict, Optional, List
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE


class TemplateManager:
    """Gestisce template per riformattazione documenti"""
    
    TEMPLATE_DIR = Path(__file__).parent.parent / "templates"
    
    # Template disponibili
    TEMPLATES = {
        "dispensa_formativa": {
            "name": "Dispensa Formativa",
            "description": "Formato per materiale didattico e dispense",
            "styles": {
                "title": {"font_size": 20, "bold": True, "alignment": "center", "spacing_before": 18, "spacing_after": 18, "font_name": "Calibri"},
                "heading1": {"font_size": 16, "bold": True, "spacing_before": 16, "spacing_after": 10, "font_name": "Calibri"},
                "heading2": {"font_size": 14, "bold": True, "spacing_before": 12, "spacing_after": 8, "font_name": "Calibri"},
                "heading3": {"font_size": 13, "bold": True, "spacing_before": 10, "spacing_after": 6, "font_name": "Calibri"},
                "normal": {"font_size": 11, "line_spacing": 1.5, "spacing_after": 8, "font_name": "Calibri"},
                "list": {"font_size": 11, "left_indent": 0.5, "spacing_after": 6, "line_spacing": 1.3, "font_name": "Calibri"},
            },
            "margins": {"top": 72, "bottom": 72, "left": 72, "right": 72},
            "page_size": "A4"
        },
        "libro_semplificato": {
            "name": "Libro Semplificato",
            "description": "Formato semplificato per libri e testi lunghi",
            "styles": {
                "title": {"font_size": 22, "bold": True, "alignment": "center", "spacing_before": 20, "spacing_after": 20, "font_name": "Calibri"},
                "heading1": {"font_size": 18, "bold": True, "spacing_before": 18, "spacing_after": 12, "font_name": "Calibri"},
                "heading2": {"font_size": 16, "bold": True, "spacing_before": 14, "spacing_after": 10, "font_name": "Calibri"},
                "heading3": {"font_size": 14, "bold": True, "spacing_before": 12, "spacing_after": 8, "font_name": "Calibri"},
                "normal": {"font_size": 12, "line_spacing": 1.6, "spacing_after": 10, "font_name": "Calibri"},
                "list": {"font_size": 12, "left_indent": 0.5, "spacing_after": 8, "line_spacing": 1.4, "font_name": "Calibri"},
            },
            "margins": {"top": 90, "bottom": 90, "left": 90, "right": 90},
            "page_size": "A5"
        },
        "manuale_tecnico": {
            "name": "Manuale Tecnico",
            "description": "Formato per manuali tecnici e documentazione",
            "styles": {
                "title": {"font_size": 18, "bold": True, "alignment": "center", "spacing_before": 16, "spacing_after": 16, "font_name": "Calibri"},
                "heading1": {"font_size": 15, "bold": True, "spacing_before": 14, "spacing_after": 8, "font_name": "Calibri"},
                "heading2": {"font_size": 13, "bold": True, "spacing_before": 12, "spacing_after": 6, "font_name": "Calibri"},
                "heading3": {"font_size": 12, "bold": True, "spacing_before": 10, "spacing_after": 5, "font_name": "Calibri"},
                "normal": {"font_size": 10, "line_spacing": 1.5, "spacing_after": 8, "font_name": "Calibri"},
                "list": {"font_size": 10, "left_indent": 0.5, "spacing_after": 6, "line_spacing": 1.3, "font_name": "Calibri"},
                "code": {"font_size": 9, "font_name": "Courier New", "spacing_after": 4, "line_spacing": 1.2},
            },
            "margins": {"top": 72, "bottom": 72, "left": 72, "right": 72},
            "page_size": "A4"
        }
    }
    
    @classmethod
    def get_available_templates(cls) -> Dict[str, Dict]:
        """Restituisce lista template disponibili"""
        return cls.TEMPLATES
    
    @classmethod
    def get_template(cls, template_name: str) -> Optional[Dict]:
        """Ottiene configurazione template"""
        return cls.TEMPLATES.get(template_name)
    
    @classmethod
    def apply_template_to_document(
        cls,
        doc: Document,
        template_name: str,
        translated_text: str,
        structure: Optional[List[Dict]] = None
    ) -> Document:
        """
        Applica template a un documento
        
        Args:
            doc: Documento da formattare
            template_name: Nome template da applicare
            translated_text: Testo tradotto
            structure: Struttura originale del documento (opzionale)
        """
        template = cls.get_template(template_name)
        if not template:
            return doc
        
        # Applica margini
        sections = doc.sections
        for section in sections:
            margins = template.get("margins", {})
            section.top_margin = Inches(margins.get("top", 72) / 72)
            section.bottom_margin = Inches(margins.get("bottom", 72) / 72)
            section.left_margin = Inches(margins.get("left", 72) / 72)
            section.right_margin = Inches(margins.get("right", 72) / 72)
        
        # Applica stili ai paragrafi esistenti
        styles_config = template.get("styles", {})
        
        for para in doc.paragraphs:
            # Determina tipo di paragrafo
            para_style = cls._detect_paragraph_style(para, structure)
            style_config = styles_config.get(para_style, styles_config.get("normal", {}))
            
            # Applica stile
            cls._apply_style_to_paragraph(para, style_config)
        
        return doc
    
    @classmethod
    def create_document_from_template(
        cls,
        template_name: str,
        translated_text: str,
        structure: Optional[List[Dict]] = None
    ) -> Document:
        """
        Crea nuovo documento applicando template
        
        Args:
            template_name: Nome template
            translated_text: Testo tradotto
            structure: Struttura originale (opzionale)
        """
        template = cls.get_template(template_name)
        if not template:
            # Fallback: documento normale
            doc = Document()
            for para_text in translated_text.split('\n\n'):
                if para_text.strip():
                    doc.add_paragraph(para_text.strip())
            return doc
        
        doc = Document()
        
        # Applica margini
        sections = doc.sections
        for section in sections:
            margins = template.get("margins", {})
            section.top_margin = Inches(margins.get("top", 72) / 72)
            section.bottom_margin = Inches(margins.get("bottom", 72) / 72)
            section.left_margin = Inches(margins.get("left", 72) / 72)
            section.right_margin = Inches(margins.get("right", 72) / 72)
        
        styles_config = template.get("styles", {})
        normal_style = styles_config.get("normal", {})
        
        # Usa struttura se disponibile per preservare meglio la formattazione
        if structure:
            # Mappa testo tradotto alla struttura originale preservando ordine e stili
            translated_paragraphs = cls._map_text_to_structure(translated_text, structure)
            
            
            para_idx = 0
            for struct_item in structure:
                if struct_item.get('type') != 'paragraph':
                    # Salta tabelle per ora (possono essere gestite separatamente)
                    continue
                
                # Ottieni testo tradotto per questo elemento
                if para_idx < len(translated_paragraphs):
                    para_text = translated_paragraphs[para_idx].strip()
                else:
                    para_text = struct_item.get('text', '').strip()
                
                if not para_text:
                    para_idx += 1
                    continue
                
                # Determina stile paragrafo dalla struttura originale
                para_style = cls._detect_paragraph_style_from_structure(struct_item)
                style_config = styles_config.get(para_style, normal_style)
                
                
                # Crea paragrafo
                para = doc.add_paragraph()
                
                # Se abbiamo formattazione nella struttura, preservala
                formatting = struct_item.get("formatting", {})
                runs_format = formatting.get("runs", [])
                
                if runs_format and len(runs_format) > 0:
                    # Usa formattazione originale dei run
                    translated_chars = list(para_text)
                    char_idx = 0
                    total_orig = sum(len(r.get("text", "")) for r in runs_format)
                    
                    for run_format in runs_format:
                        orig_text = run_format.get("text", "")
                        if not orig_text:
                            continue
                        
                        # Calcola lunghezza proporzionale
                        orig_length = len(orig_text)
                        if total_orig > 0:
                            ratio = orig_length / total_orig
                            translated_length = max(1, int(len(translated_chars) * ratio))
                        else:
                            translated_length = len(translated_chars) // len(runs_format) if runs_format else len(translated_chars)
                        
                        # Prendi caratteri dal testo tradotto
                        run_text = ''.join(translated_chars[char_idx:char_idx + translated_length])
                        char_idx += translated_length
                        
                        if not run_text:
                            continue
                        
                        # Crea run con formattazione
                        run = para.add_run(run_text)
                        
                        # Applica formattazione
                        if run_format.get("bold") is not None:
                            run.bold = run_format["bold"]
                        if run_format.get("italic") is not None:
                            run.italic = run_format["italic"]
                        if run_format.get("underline") is not None:
                            run.underline = run_format["underline"]
                        if run_format.get("font_name"):
                            run.font.name = run_format["font_name"]
                        if run_format.get("font_size"):
                            from docx.shared import Pt
                            run.font.size = Pt(run_format["font_size"])
                    
                    # Aggiungi caratteri rimanenti
                    if char_idx < len(translated_chars):
                        remaining = ''.join(translated_chars[char_idx:])
                        if remaining:
                            para.add_run(remaining)
                else:
                    # Fallback: aggiungi testo preservando interruzioni di riga
                    if '\n' in para_text:
                        # Se ci sono interruzioni di riga, preservale
                        lines = para_text.split('\n')
                        for i, line in enumerate(lines):
                            if line.strip():
                                if i > 0:
                                    para.add_run().add_break()  # Aggiungi interruzione di riga
                                para.add_run(line.strip())
                    else:
                        para.add_run(para_text)
                
                # Applica stile con tutte le proprietà
                cls._apply_style_to_paragraph(para, style_config)
                
                para_idx += 1
        else:
            # Fallback: dividi testo in paragrafi
            paragraphs = translated_text.split('\n\n')
            
            
            for i, para_text in enumerate(paragraphs):
                para_text = para_text.strip()
                if not para_text:
                    continue
                
                # Euristiche per determinare stile
                para_style = cls._detect_paragraph_style_from_text(para_text)
                style_config = styles_config.get(para_style, normal_style)
                
                
                # Crea paragrafo
                para = doc.add_paragraph()
                run = para.add_run(para_text)
                
                # Applica stile
                cls._apply_style_to_paragraph(para, style_config)
        
        # Verifica margini finali
        section = doc.sections[0]
        margins = template.get("margins", {})
        
        return doc
    
    @classmethod
    def _map_text_to_structure(cls, translated_text: str, structure: List[Dict]) -> List[str]:
        """
        Mappa testo tradotto alla struttura originale preservando l'ordine e i paragrafi
        
        Args:
            translated_text: Testo completo tradotto
            structure: Struttura originale del documento
        
        Returns:
            Lista di paragrafi tradotti mappati alla struttura
        """
        # Estrai solo paragrafi dalla struttura
        structure_paragraphs = [item for item in structure if item.get('type') == 'paragraph']
        para_count = len(structure_paragraphs)
        
        if para_count == 0:
            # Nessun paragrafo nella struttura, dividi preservando \n\n
            paragraphs = []
            if '\n\n' in translated_text:
                paragraphs = [p.strip() for p in translated_text.split('\n\n') if p.strip()]
            elif '\n' in translated_text:
                paragraphs = [p.strip() for p in translated_text.split('\n') if p.strip()]
            else:
                paragraphs = [translated_text.strip()] if translated_text.strip() else []
            return paragraphs
        
        # Dividi testo tradotto preservando struttura paragrafi
        # Priorità: \n\n (paragrafi), poi \n (righe), poi divisione proporzionale
        if '\n\n' in translated_text:
            # Usa doppie newline come separatori di paragrafo
            translated_paras = []
            parts = translated_text.split('\n\n')
            for part in parts:
                part = part.strip()
                if part:
                    # Preserva eventuali \n singoli all'interno del paragrafo
                    translated_paras.append(part)
        elif '\n' in translated_text:
            # Usa newline singole - potrebbe essere una lista o testo strutturato
            lines = [l.strip() for l in translated_text.split('\n') if l.strip()]
            # Raggruppa linee in paragrafi intelligenti
            translated_paras = []
            current_para = []
            for line in lines:
                # Se la linea è corta e termina con : o è numerata, potrebbe essere un heading
                if len(line) < 100 and (line.endswith(':') or (line and line[0].isdigit() and '.' in line[:5])):
                    if current_para:
                        translated_paras.append('\n'.join(current_para))
                        current_para = []
                    translated_paras.append(line)
                else:
                    current_para.append(line)
            if current_para:
                translated_paras.append('\n'.join(current_para))
        else:
            # Nessun separatore - dividi proporzionalmente basandosi sulla lunghezza originale
            # Calcola lunghezza media paragrafi originali
            original_lengths = [len(item.get('text', '')) for item in structure_paragraphs]
            total_original = sum(original_lengths) if original_lengths else len(translated_text)
            
            translated_paras = []
            current_pos = 0
            for i, orig_length in enumerate(original_lengths):
                if total_original > 0:
                    # Calcola proporzione
                    ratio = orig_length / total_original
                    chunk_size = int(len(translated_text) * ratio)
                else:
                    chunk_size = len(translated_text) // para_count
                
                end_pos = min(current_pos + chunk_size, len(translated_text))
                if i == para_count - 1:
                    end_pos = len(translated_text)  # Ultimo paragrafo prende tutto il resto
                
                para_text = translated_text[current_pos:end_pos].strip()
                if para_text:
                    translated_paras.append(para_text)
                current_pos = end_pos
        
        # Mappa paragrafi tradotti a struttura originale
        if len(translated_paras) == para_count:
            # Perfetto match - mappa direttamente
            return translated_paras
        elif len(translated_paras) < para_count:
            # Meno paragrafi tradotti - distribuisci o duplica
            mapped = []
            if translated_paras:
                # Distribuisci proporzionalmente
                ratio = len(translated_paras) / para_count
                for i in range(para_count):
                    source_idx = int(i * ratio)
                    if source_idx < len(translated_paras):
                        mapped.append(translated_paras[source_idx])
                    else:
                        mapped.append(translated_paras[-1] if translated_paras else "")
            else:
                mapped = [""] * para_count
            return mapped
        else:
            # Più paragrafi tradotti - unisci proporzionalmente
            mapped = []
            ratio = len(translated_paras) / para_count
            for i in range(para_count):
                start_idx = int(i * ratio)
                end_idx = int((i + 1) * ratio) if i < para_count - 1 else len(translated_paras)
                combined_parts = translated_paras[start_idx:end_idx]
                # Unisci preservando eventuali \n
                combined = '\n'.join(combined_parts) if combined_parts else ""
                mapped.append(combined)
            return mapped
    
    @classmethod
    def _detect_paragraph_style(cls, para, structure: Optional[List[Dict]] = None) -> str:
        """Rileva stile paragrafo"""
        # Controlla se è un titolo (primo paragrafo, tutto maiuscolo, corto)
        if para.text:
            text = para.text.strip()
            if len(text) < 100 and (text.isupper() or len(text.split()) < 10):
                return "title"
            
            # Controlla se è un heading (stile esistente)
            if para.style and para.style.name:
                style_name = para.style.name.lower()
                if "heading" in style_name or "title" in style_name:
                    if "1" in style_name:
                        return "heading1"
                    elif "2" in style_name:
                        return "heading2"
                    elif "3" in style_name:
                        return "heading3"
                    else:
                        return "heading1"
            
            # Controlla struttura se disponibile
            if structure:
                # Logica basata su struttura
                pass
        
        return "normal"
    
    @classmethod
    def _detect_paragraph_style_from_structure(cls, struct_item: Dict) -> str:
        """Rileva stile da struttura con analisi approfondita e rinforzo"""
        formatting = struct_item.get("formatting", {})
        style_name = formatting.get("style", "").lower() if formatting.get("style") else ""
        text = struct_item.get("text", "").strip()
        
        # Analizza stile Word - priorità alta
        if style_name:
            if "heading" in style_name or "title" in style_name:
                if "1" in style_name or "heading 1" in style_name or "title" in style_name or "titolo" in style_name:
                    return "title" if ("title" in style_name or "titolo" in style_name) else "heading1"
                elif "2" in style_name or "heading 2" in style_name:
                    return "heading2"
                elif "3" in style_name or "heading 3" in style_name:
                    return "heading3"
                else:
                    return "heading1"
            elif "list" in style_name or "bullet" in style_name or "elenco" in style_name:
                return "list"
            elif "quote" in style_name or "citation" in style_name:
                return "normal"
            elif "code" in style_name or "monospace" in style_name:
                return "normal"
        
        # Analizza formattazione dei run per capire se è un titolo/heading
        runs = formatting.get("runs", [])
        if runs:
            # Se tutti i run sono bold e il testo è corto, potrebbe essere heading
            all_bold = all(run.get("bold", False) for run in runs if run.get("text"))
            font_sizes = [run.get("font_size") for run in runs if run.get("font_size")]
            
            if all_bold and len(text) < 200:
                if font_sizes:
                    avg_size = sum(font_sizes) / len(font_sizes)
                    if avg_size >= 16:
                        return "title"
                    elif avg_size >= 14:
                        return "heading1"
                    elif avg_size >= 12:
                        return "heading2"
                    elif avg_size >= 11:
                        return "heading3"
                else:
                    # Bold e corto = probabile heading
                    if len(text) < 60:
                        return "title"
                    elif len(text) < 120:
                        return "heading1"
                    else:
                        return "heading2"
        
        # Analizza allineamento
        alignment = formatting.get("alignment")
        if alignment and text:
            # Se centrato e corto, potrebbe essere titolo
            if str(alignment) == "1" and len(text) < 120:  # CENTER
                return "title"
        
        # Analizza testo per pattern - rinforzato
        if text:
            # Lista numerata o puntata
            import re
            if text.startswith(('•', '-', '*', '◦', '▪', '○', '■', '→', '►')):
                return "list"
            if re.match(r'^\d+[\.\)]\s+', text) or re.match(r'^[a-zA-Z][\.\)]\s+', text):
                return "list"
            
            # Titolo: tutto maiuscolo e corto O molto corto con pattern speciali
            if text.isupper() and len(text) < 100:
                return "title"
            
            # Heading: termina con : e corto O inizia con numero seguito da testo corto
            if text.endswith(':') and len(text) < 180:
                # Ma non se è una domanda
                if not text.endswith('?:'):
                    return "heading1"
            
            # Pattern per heading: inizia con numero seguito da punto e spazio
            if re.match(r'^\d+\.\s+[A-Z]', text) and len(text) < 150:
                return "heading1"
            if re.match(r'^\d+\.\d+\s+[A-Z]', text) and len(text) < 150:
                return "heading2"
            if re.match(r'^\d+\.\d+\.\d+\s+[A-Z]', text) and len(text) < 150:
                return "heading3"
            
            # Testo molto corto senza punteggiatura = probabile heading
            if len(text) < 80 and len(text.split()) <= 8:
                if not text[-1] in ['.', '!', '?', ',']:
                    return "heading1"
        
        return "normal"
    
    @classmethod
    def _detect_paragraph_style_from_text(cls, text: str) -> str:
        """Rileva stile da testo con euristiche migliorate e rinforzate"""
        text = text.strip()
        
        if not text:
            return "normal"
        
        import re
        
        # Lista: inizia con bullet o numero - priorità alta
        if text.startswith(('•', '-', '*', '◦', '▪', '○', '■', '→', '►', '▸', '▹')):
            return "list"
        
        # Lista numerata: inizia con numero seguito da punto o parentesi
        if re.match(r'^\d+[\.\)]\s+', text) or re.match(r'^[a-zA-Z][\.\)]\s+', text):
            return "list"
        
        # Titolo: molto corto (meno di 60 caratteri) E (tutto maiuscolo O meno di 6 parole)
        if len(text) < 60:
            if text.isupper() or len(text.split()) <= 6:
                return "title"
        
        # Heading: analisi più approfondita e rinforzata
        if len(text) < 250:
            # Heading con numerazione gerarchica
            if text[0].isdigit():
                if re.match(r'^\d+\.\s+[A-Z]', text):  # 1. Titolo
                    return "heading1"
                elif re.match(r'^\d+\.\d+\s+[A-Z]', text):  # 1.1 Sottotitolo
                    return "heading2"
                elif re.match(r'^\d+\.\d+\.\d+\s+[A-Z]', text):  # 1.1.1 Sottosottotitolo
                    return "heading3"
                elif re.match(r'^\d+\.\s+', text):  # 1. 2. 3.
                    return "heading1"
                elif re.match(r'^\d+\.\d+\s+', text):  # 1.1 1.2
                    return "heading2"
                elif re.match(r'^\d+\.\d+\.\d+\s+', text):  # 1.1.1
                    return "heading3"
            
            # Heading che termina con : e corto
            elif text.endswith(':') and len(text.split()) < 25:
                # Ma non se è una domanda
                if not text.endswith('?:'):
                    if len(text) < 120:
                        return "heading1"
                    else:
                        return "heading2"
            
            # Testo corto senza punteggiatura finale = probabile heading
            elif len(text.split()) <= 12 and len(text) < 120:
                # Non heading se contiene punteggiatura finale (., !, ?)
                if not text[-1] in ['.', '!', '?']:
                    # Non heading se contiene molte virgole (probabilmente una frase)
                    if text.count(',') < 2:
                        return "heading1"
        
        # Citazione: inizia con virgolette o trattino
        if text.startswith(('"', "'", '«', '»', '„', '‚')):
            return "normal"
        
        # Default: paragrafo normale
        return "normal"
    
    @classmethod
    def _apply_style_to_paragraph(cls, para, style_config: Dict):
        """Applica configurazione stile a paragrafo con rinforzo visivo"""
        # Font size - applica anche se non ci sono run (crea un run)
        if not para.runs:
            para.add_run("")  # Crea un run vuoto se non esiste
        
        if "font_size" in style_config:
            for run in para.runs:
                run.font.size = Pt(style_config["font_size"])
        
        # Font name - usa font professionale di default
        default_font = "Calibri"  # Font moderno e leggibile
        if "font_name" in style_config:
            font_name = style_config["font_name"]
        else:
            font_name = default_font
        
        for run in para.runs:
            try:
                run.font.name = font_name
            except:
                pass  # Se il font non è disponibile, usa default
        
        # Bold - rinforza per titoli e heading
        if "bold" in style_config and style_config["bold"]:
            for run in para.runs:
                run.bold = True
        
        # Alignment
        if "alignment" in style_config:
            align = style_config["alignment"]
            if align == "center":
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif align == "right":
                para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif align == "justify":
                para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            else:
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        else:
            # Default: allineamento a sinistra
            para.alignment = WD_ALIGN_PARAGRAPH.LEFT
        
        # Spacing - aumenta per migliore leggibilità
        if "spacing_before" in style_config:
            para.paragraph_format.space_before = Pt(style_config["spacing_before"])
        if "spacing_after" in style_config:
            para.paragraph_format.space_after = Pt(style_config["spacing_after"])
        else:
            # Default spacing dopo se non specificato
            para.paragraph_format.space_after = Pt(6)
        
        # Line spacing - migliora leggibilità
        if "line_spacing" in style_config:
            para.paragraph_format.line_spacing = style_config["line_spacing"]
        else:
            # Default: 1.15 per migliore leggibilità
            para.paragraph_format.line_spacing = 1.15
        
        # Indent
        if "left_indent" in style_config:
            para.paragraph_format.left_indent = Inches(style_config["left_indent"])
        
        # Rinforzo visivo per titoli e heading
        # Aggiungi spazio extra prima per titoli e heading
        if "title" in str(style_config) or "heading" in str(style_config):
            if not para.paragraph_format.space_before:
                para.paragraph_format.space_before = Pt(12)

