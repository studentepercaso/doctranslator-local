"""
Gestione chunking del testo per traduzione
"""
from typing import List, Tuple
import re


class TextChunker:
    """Divide il testo in chunk sicuri per LLM"""
    
    def __init__(self, chunk_size: int = 5500, overlap: int = 250):
        """
        Args:
            chunk_size: Dimensione target chunk in caratteri (default 5500)
            overlap: Caratteri di overlap tra chunk (default 250)
        """
        self.chunk_size = chunk_size
        self.overlap = overlap
    
    def chunk_text(self, text: str) -> List[Tuple[int, str]]:
        """
        Divide il testo in chunk mantenendo ordine e ricostruibilità
        PRESERVA i paragrafi (doppie newline) per mantenere la struttura
        
        Returns:
            Lista di tuple (chunk_id, chunk_text)
        """
        if not text or len(text.strip()) == 0:
            return [(0, "")]
        
        # NON normalizzare completamente - preserva doppie newline (paragrafi)
        # Normalizza solo spazi multipli all'interno delle righe, ma mantieni \n\n
        lines = text.split('\n\n')
        normalized_lines = []
        for line in lines:
            # Normalizza spazi multipli nella riga, ma mantieni la struttura
            normalized_line = re.sub(r'[ \t]+', ' ', line.strip())
            if normalized_line:
                normalized_lines.append(normalized_line)
        
        # Ricostruisci testo preservando paragrafi
        text = '\n\n'.join(normalized_lines)
        
        chunks = []
        current_pos = 0
        chunk_id = 0
        
        while current_pos < len(text):
            # Calcola fine chunk
            end_pos = min(current_pos + self.chunk_size, len(text))
            
            # Se non siamo alla fine, cerca punto di rottura "safe"
            if end_pos < len(text):
                # Priorità: doppia newline (fine paragrafo), poi punti
                safe_breaks = ['\n\n', '. ', '.\n', '! ', '!\n', '? ', '?\n', '\n']
                best_break = -1
                best_priority = -1
                
                for priority, break_char in enumerate(safe_breaks):
                    # Cerca nell'ultimo 30% del chunk
                    search_start = max(current_pos, end_pos - int(self.chunk_size * 0.3))
                    break_pos = text.rfind(break_char, search_start, end_pos)
                    if break_pos > best_break:
                        best_break = break_pos + len(break_char)
                        best_priority = priority
                
                if best_break > current_pos:
                    end_pos = best_break
            
            # Estrai chunk
            chunk_text = text[current_pos:end_pos].strip()
            
            if chunk_text:
                chunks.append((chunk_id, chunk_text))
                chunk_id += 1
            
            # Avanza con overlap
            if end_pos >= len(text):
                break
            
            # Torna indietro per overlap, ma non prima dell'inizio
            # Se abbiamo trovato un paragrafo, non tornare indietro troppo
            if '\n\n' in text[max(current_pos, end_pos - self.overlap):end_pos]:
                # Se c'è un paragrafo nell'overlap, inizia dal paragrafo
                para_pos = text.rfind('\n\n', current_pos, end_pos)
                if para_pos > current_pos:
                    current_pos = para_pos + 2
                else:
                    current_pos = max(current_pos + 1, end_pos - self.overlap)
            else:
                current_pos = max(current_pos + 1, end_pos - self.overlap)
        
        return chunks if chunks else [(0, text)]
    
    def reconstruct_text(self, chunks: List[str]) -> str:
        """Ricostruisce il testo completo dai chunk preservando paragrafi"""
        if not chunks:
            return ""
        
        # Unisce i chunk preservando le doppie newline
        # Se un chunk finisce con \n\n e il successivo inizia normalmente, mantieni
        result = []
        for i, chunk in enumerate(chunks):
            chunk = chunk.strip()
            if not chunk:
                continue
            
            result.append(chunk)
            
            # Se il chunk non finisce con \n\n e non è l'ultimo, aggiungi spazio
            # (ma solo se il prossimo non inizia con \n)
            if i < len(chunks) - 1:
                next_chunk = chunks[i + 1].strip()
                if not chunk.endswith('\n\n') and next_chunk and not next_chunk.startswith('\n'):
                    # Controlla se c'è overlap significativo
                    if len(chunk) > 100 and len(next_chunk) > 100:
                        # Probabilmente c'è overlap, non aggiungere spazio
                        pass
                    else:
                        result.append(' ')
        
        return ''.join(result).strip()
    
    def estimate_chunks(self, text: str) -> int:
        """Stima il numero di chunk necessari"""
        if not text:
            return 0
        text_len = len(text)
        if text_len <= self.chunk_size:
            return 1
        # Stima approssimativa
        return max(1, (text_len // (self.chunk_size - self.overlap)) + 1)

