"""
Formatter usando Pandoc e LaTeX per formattazione professionale
"""
import subprocess
import tempfile
import os
import re
from pathlib import Path
from typing import Dict, List, Optional
from PIL import Image
import io


class PandocFormatter:
    """Gestisce formattazione documenti usando Pandoc e LaTeX"""
    
    TEMPLATE_DIR = Path(__file__).parent.parent / "latex_templates"
    TEMPLATE_DIR.mkdir(exist_ok=True)
    
    # Template LaTeX disponibili
    LATEX_TEMPLATES = {
        "dispensa_formativa": {
            "name": "Dispensa Formativa",
            "documentclass": "article",
            "packages": [
                "\\usepackage[utf8]{inputenc}",
                "\\usepackage[T1]{fontenc}",
                "\\usepackage[italian]{babel}",
                "\\usepackage{geometry}",
                "\\geometry{a4paper, margin=2.5cm}",
                "\\usepackage{fontspec}",
                "\\setmainfont{Calibri}",
                "\\usepackage{titlesec}",
                "\\usepackage{setspace}",
                "\\onehalfspacing",
                "\\usepackage{graphicx}",
                "\\usepackage{float}",
            ],
            "title_format": "\\titleformat{\\section}\\Large\\bfseries{}{0em}{}",
            "spacing": {
                "section": "\\titlespacing*{\\section}{0pt}{16pt}{10pt}",
                "subsection": "\\titlespacing*{\\subsection}{0pt}{12pt}{8pt}",
            }
        },
        "libro_semplificato": {
            "name": "Libro Semplificato",
            "documentclass": "book",
            "packages": [
                "\\usepackage[utf8]{inputenc}",
                "\\usepackage[T1]{fontenc}",
                "\\usepackage[italian]{babel}",
                "\\usepackage{geometry}",
                "\\geometry{a5paper, margin=2.5cm}",
                "\\usepackage{fontspec}",
                "\\setmainfont{Calibri}",
                "\\usepackage{titlesec}",
                "\\usepackage{setspace}",
                "\\onehalfspacing",
                "\\usepackage{graphicx}",
            ],
            "title_format": "\\titleformat{\\chapter}\\huge\\bfseries{}{0em}{}",
            "spacing": {
                "chapter": "\\titlespacing*{\\chapter}{0pt}{20pt}{12pt}",
                "section": "\\titlespacing*{\\section}{0pt}{18pt}{10pt}",
            }
        },
        "manuale_tecnico": {
            "name": "Manuale Tecnico",
            "documentclass": "article",
            "packages": [
                "\\usepackage[utf8]{inputenc}",
                "\\usepackage[T1]{fontenc}",
                "\\usepackage[italian]{babel}",
                "\\usepackage{geometry}",
                "\\geometry{a4paper, margin=2.5cm}",
                "\\usepackage{fontspec}",
                "\\setmainfont{Calibri}",
                "\\usepackage{titlesec}",
                "\\usepackage{setspace}",
                "\\onehalfspacing",
                "\\usepackage{graphicx}",
                "\\usepackage{listings}",
            ],
            "title_format": "\\titleformat{\\section}\\large\\bfseries{}{0em}{}",
            "spacing": {
                "section": "\\titlespacing*{\\section}{0pt}{14pt}{8pt}",
            }
        }
    }
    
    @classmethod
    def check_pandoc_available(cls) -> bool:
        """Verifica se Pandoc è installato e disponibile"""
        try:
            result = subprocess.run(
                ["pandoc", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    @classmethod
    def format_with_pandoc(
        cls,
        input_file: Optional[str],
        output_file: str,
        input_format: str = "docx",
        output_format: str = "docx",
        template_name: Optional[str] = None,
        translated_text: Optional[str] = None,
        structure: Optional[List[Dict]] = None,
        working_dir: Optional[str] = None
    ) -> bool:
        """
        Formatta documento usando Pandoc e LaTeX
        
        Args:
            input_file: File di input (opzionale se si usa translated_text)
            output_file: File di output
            input_format: Formato input (docx, markdown, latex)
            output_format: Formato output (docx, pdf, latex)
            template_name: Nome template LaTeX da usare
            translated_text: Testo tradotto in Markdown (se None, usa input_file)
            structure: Struttura originale del documento
        
        Returns:
            True se successo, False altrimenti
        """
        if not cls.check_pandoc_available():
            raise RuntimeError("Pandoc non è installato. Installa Pandoc da https://pandoc.org/installing.html")
        
        tmp_files = []  # Lista file temporanei da pulire
        
        try:
            # Se abbiamo testo tradotto, crea un file Markdown temporaneo
            if translated_text:
                # Converti testo in Markdown con formattazione LaTeX
                markdown_content = cls._text_to_markdown(translated_text, structure, template_name)
                
                with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as tmp_md:
                    tmp_md.write(markdown_content)
                    tmp_md_path = tmp_md.name
                    tmp_files.append(tmp_md_path)
                
                input_file = tmp_md_path
                input_format = "markdown"
            else:
                if not input_file or not os.path.exists(input_file):
                    raise ValueError("input_file deve essere specificato se translated_text è None")
            
            # Prepara comando Pandoc
            cmd = ["pandoc", input_file, "-f", input_format, "-t", output_format]
            
            # Aggiungi template LaTeX se specificato e output è LaTeX/PDF
            if template_name and output_format in ["pdf", "latex"]:
                template_config = cls.LATEX_TEMPLATES.get(template_name)
                if template_config:
                    # Crea template LaTeX temporaneo
                    latex_template = cls._create_latex_template(template_config)
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.tex', delete=False, encoding='utf-8') as tmp_tex:
                        tmp_tex.write(latex_template)
                        tmp_tex_path = tmp_tex.name
                        tmp_files.append(tmp_tex_path)
                    
                    cmd.extend(["--template", tmp_tex_path])
            
            # Per PDF, usa xelatex (supporta font Unicode)
            if output_format == "pdf":
                cmd.extend(["--pdf-engine=xelatex"])
            
            # Aggiungi opzioni per preservare formattazione
            cmd.extend([
                "--standalone",
                "--wrap=none",
                "--extract-media=.",
            ])
            
            # Per DOCX, aggiungi opzioni per migliorare formattazione
            if output_format == "docx":
                cmd.extend([
                    "--reference-doc=",  # Potremmo aggiungere un documento di riferimento
                ])
            
            # Output file
            cmd.extend(["-o", output_file])
            
            # Esegui Pandoc con working directory corretta (CRITICO per risolvere path relativi assets/)
            # Se working_dir è specificato, usa quello; altrimenti usa la directory del file input
            if working_dir:
                cwd = Path(working_dir).resolve()
            elif input_file:
                cwd = Path(input_file).parent.resolve()
            else:
                cwd = None
            
            # VALIDAZIONE IMMAGINI: verifica che assets/ esista e contenga immagini referenziate nel Markdown
            if cwd and output_format == "pdf":
                assets_dir = cwd / "assets"
                if assets_dir.exists():
                    # Leggi Markdown per trovare riferimenti immagini
                    if input_file:
                        try:
                            md_content = Path(input_file).read_text(encoding='utf-8')
                            img_pattern = r'!\[([^\]]*)\]\(([^)]+)\)'
                            img_links = re.findall(img_pattern, md_content)
                            
                            missing_images = []
                            for alt_text, img_path in img_links:
                                if img_path.startswith(('http://', 'https://', 'data:')):
                                    continue
                                # Risolvi path relativo
                                if img_path.startswith('assets/'):
                                    full_path = cwd / img_path
                                else:
                                    full_path = (cwd / img_path).resolve()
                                
                                if not full_path.exists():
                                    missing_images.append((img_path, str(full_path)))
                            
                            if missing_images:
                                error_msg = f"ERRORE: {len(missing_images)} immagini referenziate nel Markdown non esistono:\n"
                                for img_path, full_path in missing_images[:5]:
                                    error_msg += f"  - {img_path} (cercato in: {full_path})\n"
                                print(f"[Pandoc] {error_msg}")
                                raise FileNotFoundError(error_msg)
                            
                            # Log immagini trovate
                            valid_images = [img for img in list(assets_dir.glob("fig_*.png"))[:5]]
                            if valid_images:
                                print(f"[Pandoc] Immagini validate: {len(valid_images)} trovate in assets/")
                                print(f"[Pandoc] Prime 3: {[f.name for f in valid_images[:3]]}")
                        except Exception as e:
                            print(f"[Pandoc] Warning validazione immagini: {e}")
                
                # Aggiungi resource-path per risolvere path relativi assets/
                if assets_dir.exists():
                    cmd.extend(["--resource-path", str(cwd)])
                    print(f"[Pandoc] Resource path aggiunto: {cwd}")
            
            # Log comando e cwd per debug
            if cwd:
                print(f"[Pandoc] Working directory: {cwd}")
                print(f"[Pandoc] Comando: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minuti timeout
                cwd=str(cwd) if cwd else None
            )
            
            # Pulisci file temporanei
            for tmp_file in tmp_files:
                if os.path.exists(tmp_file):
                    try:
                        os.unlink(tmp_file)
                    except:
                        pass
            
            if result.returncode != 0:
                error_msg = result.stderr or result.stdout
                raise RuntimeError(f"Errore Pandoc: {error_msg}")
            
            return True
            
        except subprocess.TimeoutExpired:
            # Pulisci file temporanei anche in caso di timeout
            for tmp_file in tmp_files:
                if os.path.exists(tmp_file):
                    try:
                        os.unlink(tmp_file)
                    except:
                        pass
            raise RuntimeError("Timeout durante conversione Pandoc (oltre 5 minuti)")
        except Exception as e:
            # Pulisci file temporanei anche in caso di errore
            for tmp_file in tmp_files:
                if os.path.exists(tmp_file):
                    try:
                        os.unlink(tmp_file)
                    except:
                        pass
            raise RuntimeError(f"Errore formattazione Pandoc: {e}")
    
    @classmethod
    def _text_to_markdown(cls, text: str, structure: Optional[List[Dict]] = None, template_name: Optional[str] = None) -> str:
        """Converte testo tradotto in Markdown con formattazione LaTeX professionale"""
        lines = []
        
        # Aggiungi front matter YAML se necessario
        if template_name:
            lines.append("---")
            lines.append(f"template: {template_name}")
            lines.append("---")
            lines.append("")
        
        # Se abbiamo struttura, usa quella per formattare
        if structure:
            para_idx = 0
            paragraphs = text.split('\n\n')
            
            for struct_item in structure:
                if struct_item.get('type') != 'paragraph':
                    continue
                
                if para_idx < len(paragraphs):
                    para_text = paragraphs[para_idx].strip()
                else:
                    para_text = struct_item.get('text', '').strip()
                
                if not para_text:
                    para_idx += 1
                    continue
                
                # Determina tipo di paragrafo dalla struttura
                formatting = struct_item.get('formatting', {})
                style_name = formatting.get('style', '').lower() if formatting.get('style') else ''
                text_content = struct_item.get('text', '').strip()
                
                # Analizza formattazione per determinare tipo
                runs = formatting.get('runs', [])
                all_bold = runs and all(run.get('bold', False) for run in runs if run.get('text'))
                font_sizes = [run.get('font_size') for run in runs if run.get('font_size')] if runs else []
                avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else None
                
                # Formatta in base al tipo con priorità
                if 'title' in style_name or (all_bold and len(para_text) < 60 and (avg_font_size is None or avg_font_size >= 16)):
                    lines.append(f"# {para_text}")
                elif 'heading 1' in style_name or (all_bold and len(para_text) < 120 and (avg_font_size is None or avg_font_size >= 14)):
                    lines.append(f"# {para_text}")
                elif 'heading 2' in style_name or (all_bold and len(para_text) < 150 and (avg_font_size is None or avg_font_size >= 12)):
                    lines.append(f"## {para_text}")
                elif 'heading 3' in style_name or (all_bold and len(para_text) < 200 and (avg_font_size is None or avg_font_size >= 11)):
                    lines.append(f"### {para_text}")
                elif text_content.startswith(('•', '-', '*', '◦', '▪')):
                    # Lista puntata
                    lines.append(f"- {para_text.lstrip('•-*◦▪').strip()}")
                elif text_content and text_content[0].isdigit() and '.' in text_content[:5]:
                    # Lista numerata
                    match = re.match(r'^(\d+[\.\)]\s+)', text_content)
                    if match:
                        lines.append(f"{match.group(1)}{para_text[len(match.group(1)):].strip()}")
                    else:
                        lines.append(para_text)
                elif para_text.endswith(':') and len(para_text) < 150:
                    # Heading che termina con :
                    lines.append(f"## {para_text}")
                else:
                    # Paragrafo normale
                    lines.append(para_text)
                
                lines.append("")
                para_idx += 1
        else:
            # Fallback: dividi in paragrafi e formatta con euristiche migliorate
            paragraphs = text.split('\n\n')
            for para in paragraphs:
                para = para.strip()
                if not para:
                    continue
                
                # Euristiche migliorate per identificare heading
                if len(para) < 60 and (para.isupper() or len(para.split()) <= 6):
                    lines.append(f"# {para}")
                elif len(para) < 120 and para.endswith(':') and not para.endswith('?:'):
                    lines.append(f"## {para}")
                elif re.match(r'^\d+\.\s+[A-Z]', para) and len(para) < 150:
                    lines.append(f"## {para}")
                elif para.startswith(('•', '-', '*', '◦', '▪')):
                    lines.append(f"- {para[1:].strip()}")
                elif re.match(r'^\d+[\.\)]\s+', para):
                    lines.append(para)  # Lista numerata
                else:
                    lines.append(para)
                lines.append("")
        
        return '\n'.join(lines)
    
    @classmethod
    def _create_latex_template(cls, template_config: Dict) -> str:
        """Crea template LaTeX completo da configurazione"""
        docclass = template_config.get("documentclass", "article")
        packages = template_config.get("packages", [])
        title_format = template_config.get("title_format", "")
        spacing = template_config.get("spacing", {})
        
        template = f"""\\documentclass[{docclass}]
{chr(10).join(packages)}

{title_format}
{chr(10).join(spacing.values())}

\\begin{{document}}

$body$

\\end{{document}}
"""
        return template
    
    @classmethod
    def format_document(
        cls,
        translated_text: str,
        output_path: str,
        output_format: str = "docx",
        template_name: Optional[str] = None,
        structure: Optional[List[Dict]] = None,
        images: Optional[Dict] = None
    ) -> bool:
        """
        Formatta documento tradotto usando Pandoc/LaTeX
        
        Args:
            translated_text: Testo tradotto completo
            output_path: Percorso file output
            output_format: Formato output (docx, pdf)
            template_name: Nome template LaTeX
            structure: Struttura originale
            images: Dizionario immagini da inserire
        
        Returns:
            True se successo
        """
        # Crea Markdown con formattazione
        markdown_content = cls._text_to_markdown(translated_text, structure, template_name)
        
        # Aggiungi immagini se presenti (inserite nelle posizioni corrette)
        if images:
            # Ordina immagini per posizione
            sorted_images = sorted(
                images.items(),
                key=lambda x: x[1].get('position', 999) if isinstance(x[1], dict) else 999
            )
            
            # Inserisci immagini nel Markdown
            # Per semplicità, le aggiungiamo alla fine per ora
            # In futuro potremmo inserirle nelle posizioni corrette basandoci sulla struttura
            for key, img_data in sorted_images:
                if isinstance(img_data, dict):
                    img = img_data.get('image')
                    title = img_data.get('title', '')
                else:
                    img = img_data
                    title = ''
                
                if img:
                    # Salva immagine temporaneamente
                    img_path = cls._save_temp_image(img, key)
                    # Aggiungi riferimento immagine in Markdown
                    if title:
                        markdown_content += f"\n\n![{title}]({img_path})\n\n"
                    else:
                        markdown_content += f"\n\n![]({img_path})\n\n"
        
        # Usa Pandoc per convertire
        return cls.format_with_pandoc(
            input_file=None,
            output_file=output_path,
            input_format="markdown",
            output_format=output_format,
            template_name=template_name,
            translated_text=markdown_content,
            structure=structure
        )
    
    @classmethod
    def _save_temp_image(cls, image: Image.Image, key: str) -> str:
        """Salva immagine temporaneamente e restituisce percorso"""
        temp_dir = Path(tempfile.gettempdir()) / "doctranslator_images"
        temp_dir.mkdir(exist_ok=True)
        
        img_path = temp_dir / f"{key}.png"
        image.save(img_path, "PNG")
        return str(img_path)

