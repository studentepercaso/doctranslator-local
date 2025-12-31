"""
Test per identificare errori di qualità del codice come:
- Import locali che shadowano import globali (UnboundLocalError)
- Variabili usate prima di essere definite localmente
- Conflitti di nomi tra variabili locali e globali
"""
import unittest
import ast
import sys
from pathlib import Path
from typing import List, Dict, Set, Tuple


class CodeQualityAnalyzer(ast.NodeVisitor):
    """Analizzatore AST per trovare problemi di qualità del codice"""
    
    def __init__(self, filename: str):
        self.filename = filename
        self.issues: List[Tuple[int, str, str]] = []  # (line, type, message)
        self.global_imports: Set[str] = set()
        self.local_imports: Dict[str, int] = {}  # name -> line
        self.local_assignments: Dict[str, int] = {}  # name -> line
        self.usage_before_def: List[Tuple[str, int, int]] = []  # (name, usage_line, def_line)
        self.current_function: str = None
        self.function_scope: Dict[str, Set[str]] = {}  # function -> set of local names
        
    def visit_Import(self, node):
        """Rileva import a livello di modulo"""
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name.split('.')[0]
            self.global_imports.add(name)
        self.generic_visit(node)
    
    def visit_ImportFrom(self, node):
        """Rileva import from a livello di modulo"""
        if node.module:
            for alias in node.names:
                name = alias.asname if alias.asname else alias.name
                self.global_imports.add(name)
        self.generic_visit(node)
    
    def visit_FunctionDef(self, node):
        """Analizza funzione per trovare problemi"""
        old_function = self.current_function
        self.current_function = node.name
        self.function_scope[node.name] = set()
        
        # Raccogli tutti i nomi usati nella funzione
        local_names = set()
        assignments = []
        imports = []
        usages = []
        
        # Prima passata: trova assegnazioni e import locali
        for child in ast.walk(node):
            if isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name):
                        local_names.add(target.id)
                        assignments.append((target.id, child.lineno))
            elif isinstance(child, ast.Import):
                for alias in child.names:
                    name = alias.asname if alias.asname else alias.name.split('.')[0]
                    local_names.add(name)
                    imports.append((name, child.lineno))
            elif isinstance(child, ast.ImportFrom):
                if child.module:
                    for alias in child.names:
                        name = alias.asname if alias.asname else alias.name
                        local_names.add(name)
                        imports.append((name, child.lineno))
            elif isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load):
                usages.append((child.id, child.lineno))
        
        # Verifica problemi
        for name, usage_line in usages:
            # Se il nome è usato e poi definito localmente, potrebbe essere un problema
            for assign_name, assign_line in assignments:
                if name == assign_name and usage_line < assign_line:
                    # Verifica se è un import globale
                    if name in self.global_imports:
                        self.issues.append((
                            usage_line,
                            "UnboundLocalError",
                            f"Variabile '{name}' (import globale) usata alla riga {usage_line} "
                            f"prima di essere ridefinita localmente alla riga {assign_line}. "
                            f"Questo causerà UnboundLocalError."
                        ))
            
            # Verifica se è un import locale che shadowa un import globale
            for import_name, import_line in imports:
                if name == import_name and name in self.global_imports:
                    if usage_line < import_line:
                        self.issues.append((
                            usage_line,
                            "ImportShadowing",
                            f"Import globale '{name}' usato alla riga {usage_line} "
                            f"prima di essere reimportato localmente alla riga {import_line}. "
                            f"Questo causerà UnboundLocalError."
                        ))
        
        # Verifica import locali che shadowano import globali
        for import_name, import_line in imports:
            if import_name in self.global_imports:
                # Cerca usi di questo nome prima dell'import locale
                for usage_name, usage_line in usages:
                    if usage_name == import_name and usage_line < import_line:
                        self.issues.append((
                            import_line,
                            "ImportShadowing",
                            f"Import locale '{import_name}' alla riga {import_line} shadowa "
                            f"import globale. Usato prima alla riga {usage_line}. "
                            f"Rimuovi l'import locale o rinomina la variabile."
                        ))
        
        self.generic_visit(node)
        self.current_function = old_function


def analyze_file(filepath: Path) -> List[Tuple[int, str, str]]:
    """Analizza un file Python per problemi di qualità"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        tree = ast.parse(content, filename=str(filepath))
        analyzer = CodeQualityAnalyzer(str(filepath))
        analyzer.visit(tree)
        
        return analyzer.issues
    except SyntaxError as e:
        return [(e.lineno or 0, "SyntaxError", str(e))]
    except Exception as e:
        return [(0, "Error", f"Errore durante analisi: {e}")]


class TestCodeQuality(unittest.TestCase):
    """Test per qualità del codice e pattern problematici"""
    
    def setUp(self):
        """Setup test"""
        self.root_path = Path(__file__).parent.parent
        self.src_path = self.root_path / "src"
    
    def test_no_import_shadowing(self):
        """Test che non ci siano import locali che shadowano import globali"""
        issues_found = []
        
        # Analizza tutti i file Python in src/
        for py_file in self.src_path.rglob("*.py"):
            if py_file.name == "__pycache__":
                continue
            
            issues = analyze_file(py_file)
            for line, issue_type, message in issues:
                if issue_type in ("UnboundLocalError", "ImportShadowing"):
                    issues_found.append((str(py_file.relative_to(self.root_path)), line, message))
        
        if issues_found:
            error_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            self.fail(
                f"Trovati {len(issues_found)} problemi di shadowing import:\n{error_msg}\n\n"
                f"Risolvi rimuovendo gli import locali o rinominando le variabili."
            )
    
    def test_specific_files(self):
        """Test file specifici che potrebbero avere problemi"""
        critical_files = [
            self.src_path / "gui.py",
            self.src_path / "pipeline.py",
            self.src_path / "book_pipeline.py",
        ]
        
        issues_found = []
        for filepath in critical_files:
            if not filepath.exists():
                continue
            
            issues = analyze_file(filepath)
            for line, issue_type, message in issues:
                if issue_type in ("UnboundLocalError", "ImportShadowing"):
                    issues_found.append((str(filepath.relative_to(self.root_path)), line, message))
        
        if issues_found:
            error_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            self.fail(
                f"Trovati problemi nei file critici:\n{error_msg}\n\n"
                f"Risolvi rimuovendo gli import locali o rinominando le variabili."
            )
    
    def test_gui_file_specifically(self):
        """Test specifico per gui.py (dove è stato trovato l'errore)"""
        gui_file = self.src_path / "gui.py"
        if not gui_file.exists():
            self.skipTest("gui.py non trovato")
        
        issues = analyze_file(gui_file)
        
        # Filtra solo problemi critici
        critical_issues = [
            (line, msg) for line, issue_type, msg in issues
            if issue_type in ("UnboundLocalError", "ImportShadowing")
        ]
        
        if critical_issues:
            error_msg = "\n".join([
                f"  Riga {line}: {msg}"
                for line, msg in critical_issues
            ])
            self.fail(
                f"Trovati {len(critical_issues)} problemi critici in gui.py:\n{error_msg}\n\n"
                f"Questi errori causeranno UnboundLocalError a runtime."
            )


if __name__ == '__main__':
    unittest.main()

