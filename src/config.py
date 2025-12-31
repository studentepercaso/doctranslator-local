"""
Gestione configurazione persistente
"""
import json
import os
from pathlib import Path
from typing import Optional


class Config:
    """Gestisce configurazione persistente dell'app"""
    
    def __init__(self):
        # Cartella config nella directory utente
        self.config_dir = Path.home() / ".doctranslator"
        self.config_file = self.config_dir / "config.json"
        self.config_dir.mkdir(exist_ok=True)
        self._config = self._load()
    
    def _load(self) -> dict:
        """Carica configurazione da file"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}
    
    def _save(self):
        """Salva configurazione su file"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Errore salvataggio config: {e}")
    
    def get_api_key(self, provider: str = "openai") -> Optional[str]:
        """Ottiene chiave API salvata per il provider specificato"""
        if provider == "openai":
            return self._config.get('openai_api_key')
        elif provider == "deepseek":
            return self._config.get('deepseek_api_key')
        elif provider == "gemini":
            return self._config.get('gemini_api_key')
        return None
    
    def set_api_key(self, api_key: str, provider: str = "openai"):
        """Salva chiave API per il provider specificato"""
        if api_key and api_key.strip():
            if provider == "openai":
                self._config['openai_api_key'] = api_key.strip()
                os.environ['OPENAI_API_KEY'] = api_key.strip()
            elif provider == "deepseek":
                self._config['deepseek_api_key'] = api_key.strip()
                os.environ['DEEPSEEK_API_KEY'] = api_key.strip()
            elif provider == "gemini":
                self._config['gemini_api_key'] = api_key.strip()
                os.environ['GEMINI_API_KEY'] = api_key.strip()
            self._save()
    
    def clear_api_key(self, provider: str = "openai"):
        """Rimuove chiave API salvata per il provider specificato"""
        if provider == "openai" and 'openai_api_key' in self._config:
            del self._config['openai_api_key']
            if 'OPENAI_API_KEY' in os.environ:
                del os.environ['OPENAI_API_KEY']
        elif provider == "deepseek" and 'deepseek_api_key' in self._config:
            del self._config['deepseek_api_key']
            if 'DEEPSEEK_API_KEY' in os.environ:
                del os.environ['DEEPSEEK_API_KEY']
        elif provider == "gemini" and 'gemini_api_key' in self._config:
            del self._config['gemini_api_key']
            if 'GEMINI_API_KEY' in os.environ:
                del os.environ['GEMINI_API_KEY']
        self._save()
    
    def get_provider(self) -> str:
        """Ottiene provider preferito (default: openai)"""
        return self._config.get('provider', 'openai')
    
    def set_provider(self, provider: str):
        """Salva provider preferito"""
        if provider in ['openai', 'deepseek', 'gemini']:
            self._config['provider'] = provider
            self._save()
    
    def get_output_dir(self) -> Optional[str]:
        """Ottiene ultima cartella output usata"""
        return self._config.get('last_output_dir')
    
    def set_output_dir(self, output_dir: str):
        """Salva ultima cartella output"""
        if output_dir:
            self._config['last_output_dir'] = output_dir
            self._save()
    
    def get_preferences(self) -> dict:
        """Ottiene preferenze utente"""
        return self._config.get('preferences', {})
    
    def set_preference(self, key: str, value):
        """Salva una preferenza"""
        if 'preferences' not in self._config:
            self._config['preferences'] = {}
        self._config['preferences'][key] = value
        self._save()
    
    def get_pdf_renderer(self) -> str:
        """Ottiene renderer PDF preferito per Book Mode (default: playwright)"""
        return self._config.get('preferences', {}).get('pdf_renderer', 'playwright')
    
    def set_pdf_renderer(self, renderer: str):
        """Salva renderer PDF preferito per Book Mode"""
        if renderer in ['playwright', 'latex', 'reportlab']:
            self.set_preference('pdf_renderer', renderer)

