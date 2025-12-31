"""
Renderer PDF usando LaTeX/Pandoc
"""
from pathlib import Path
from typing import Optional, Dict
from ..pandoc_formatter import PandocFormatter


class LaTeXPDFRenderer:
    """Genera PDF da Markdown/LaTeX usando Pandoc"""
    
    @staticmethod
    def check_available() -> bool:
        """Verifica se Pandoc è disponibile"""
        return PandocFormatter.check_pandoc_available()
    
    @staticmethod
    def render(
        markdown_path: str,
        output_path: str = "output.pdf",
        template_name: Optional[str] = None,
        structure: Optional[list] = None,
        working_dir: Optional[str] = None
    ) -> bool:
        """
        Genera PDF da Markdown usando Pandoc/LaTeX
        
        Args:
            markdown_path: Percorso file Markdown
            output_path: Percorso file PDF output
            template_name: Nome template LaTeX (opzionale)
            structure: Struttura documento (opzionale)
            working_dir: Directory di lavoro per Pandoc (CRITICO: deve essere output_dir per risolvere path relativi assets/)
        
        Returns:
            True se successo, False altrimenti
        
        Raises:
            RuntimeError: Se Pandoc non è disponibile
        """
        if not LaTeXPDFRenderer.check_available():
            raise RuntimeError(
                "Pandoc non è installato. Installa Pandoc da https://pandoc.org/installing.html"
            )
        
        try:
            # Leggi Markdown
            md_file = Path(markdown_path)
            if not md_file.exists():
                raise FileNotFoundError(f"File Markdown non trovato: {markdown_path}")
            
            # Usa working_dir se specificato (CRITICO per risolvere path relativi assets/)
            # Se non specificato, usa la directory del file Markdown
            if working_dir:
                cwd = Path(working_dir).resolve()
            else:
                cwd = md_file.parent.resolve()
            
            # Usa PandocFormatter per convertire con cwd corretta
            return PandocFormatter.format_with_pandoc(
                input_file=str(md_file.resolve()),
                output_file=output_path,
                input_format="markdown",
                output_format="pdf",
                template_name=template_name,
                structure=structure,
                working_dir=str(cwd)
            )
        except Exception as e:
            raise RuntimeError(f"Errore generazione PDF con LaTeX/Pandoc: {e}")


