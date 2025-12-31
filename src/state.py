"""
Gestione stato e checkpoint per traduzione
"""
import json
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime


class JobState:
    """Gestisce lo stato del job di traduzione"""
    
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.state_file = self.output_dir / "job_state.json"
        self.state: Dict[str, Any] = {}
    
    def load(self) -> Optional[Dict[str, Any]]:
        """Carica stato da file"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    self.state = json.load(f)
                return self.state
            except Exception:
                return None
        return None
    
    def save(self, state_data: Dict[str, Any]):
        """Salva stato su file"""
        self.state = state_data
        self.state['last_updated'] = datetime.now().isoformat()
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Errore salvataggio stato: {e}")
    
    def update_progress(self, step: str, progress: float, details: Optional[Dict] = None):
        """Aggiorna progresso"""
        if not self.state:
            self.state = {}
        
        self.state['current_step'] = step
        self.state['progress'] = progress
        if details:
            self.state.update(details)
        
        self.save(self.state)
    
    def save_chunk_result(self, chunk_id: int, translated_text: str):
        """Salva risultato traduzione di un chunk"""
        if 'chunks' not in self.state:
            self.state['chunks'] = {}
        
        self.state['chunks'][str(chunk_id)] = {
            'translated': translated_text,
            'timestamp': datetime.now().isoformat()
        }
        self.save(self.state)
    
    def get_translated_chunks(self) -> Dict[int, str]:
        """Ottiene tutti i chunk tradotti"""
        if 'chunks' not in self.state:
            return {}
        
        return {int(k): v['translated'] for k, v in self.state['chunks'].items()}
    
    def clear(self):
        """Cancella stato"""
        if self.state_file.exists():
            try:
                self.state_file.unlink()
            except Exception:
                pass
        self.state = {}
    
    def is_resumable(self) -> bool:
        """Verifica se il job può essere ripreso"""
        if not self.state_file.exists():
            return False
        
        state = self.load()
        if not state:
            return False
        
        # Verifica se ci sono chunk salvati
        return 'chunks' in state and len(state.get('chunks', {})) > 0

