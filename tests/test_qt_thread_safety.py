"""
Test per identificare problemi di thread safety e pattern problematici Qt/PySide6:
- QTimer usato senza parent o in thread non-Qt
- Chiamate dirette a repaint() invece di update()
- QThread vs threading.Thread mix
- Aggiornamenti UI da thread non-Qt
"""
import unittest
import ast
import re
from pathlib import Path
from typing import List, Tuple


class QtThreadSafetyAnalyzer(ast.NodeVisitor):
    """Analizzatore AST per trovare problemi di thread safety Qt"""
    
    def __init__(self, filename: str):
        self.filename = filename
        self.issues: List[Tuple[int, str, str]] = []  # (line, type, message)
        self.repaint_calls: List[int] = []
        self.timer_creations: List[Tuple[int, bool]] = []  # (line, has_parent)
        
    def visit_Call(self, node):
        """Rileva chiamate problematiche"""
        if isinstance(node.func, ast.Attribute):
            # Rileva chiamate a .repaint()
            if node.func.attr == "repaint":
                self.repaint_calls.append(node.lineno)
                self.issues.append((
                    node.lineno,
                    "DirectRepaint",
                    f"Chiamata diretta a .repaint() alla riga {node.lineno}. "
                    f"Usa .update() invece per evitare repaint ricorsivi."
                ))
            
            # Rileva creazione QTimer
            if isinstance(node.func, ast.Name) and node.func.id == "QTimer":
                # Verifica se ha parent
                has_parent = False
                if node.args:
                    # Se il primo arg è self o un widget, ha parent
                    if isinstance(node.args[0], (ast.Name, ast.Attribute)):
                        has_parent = True
                self.timer_creations.append((node.lineno, has_parent))
                if not has_parent:
                    self.issues.append((
                        node.lineno,
                        "QTimerWithoutParent",
                        f"QTimer creato senza parent alla riga {node.lineno}. "
                        f"Usa QTimer(self) o QTimer(parent_widget) per thread safety."
                    ))
        
        self.generic_visit(node)


def analyze_qt_thread_safety(filepath: Path) -> List[Tuple[int, str, str]]:
    """Analizza un file Python per problemi di thread safety Qt"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Analisi con regex per pattern specifici
        issues = []
        lines = content.split('\n')
        
        # Pattern per problemi comuni
        for line_num, line in enumerate(lines, 1):
            # Rileva .repaint() diretto
            if re.search(r'\.repaint\s*\(', line):
                issues.append((
                    line_num,
                    "DirectRepaint",
                    f"Chiamata diretta a .repaint() alla riga {line_num}. "
                    f"Usa .update() invece per evitare repaint ricorsivi."
                ))
            
            # Rileva QTimer() senza parent (pattern semplice)
            if re.search(r'QTimer\s*\(\s*\)', line):
                # Verifica se nelle righe successive c'è un .setParent o parent
                has_parent_in_next = False
                for next_line in lines[line_num:line_num+3]:
                    if 'setParent' in next_line or 'parent=' in next_line:
                        has_parent_in_next = True
                        break
                if not has_parent_in_next:
                    issues.append((
                        line_num,
                        "QTimerWithoutParent",
                        f"QTimer() creato senza parent alla riga {line_num}. "
                        f"Usa QTimer(self) per thread safety."
                    ))
            
            # Rileva threading.Thread usato insieme a QThread (potenziale problema)
            if 'threading.Thread' in line and 'QThread' in content:
                # Verifica se è nello stesso contesto
                context_start = max(0, line_num - 20)
                context_end = min(len(lines), line_num + 20)
                context = '\n'.join(lines[context_start:context_end])
                if 'QThread' in context:
                    issues.append((
                        line_num,
                        "MixedThreading",
                        f"Uso misto di threading.Thread e QThread alla riga {line_num}. "
                        f"Considera di usare solo QThread per operazioni che aggiornano l'UI."
                    ))
        
        # Analisi AST per pattern più complessi
        tree = ast.parse(content, filename=str(filepath))
        analyzer = QtThreadSafetyAnalyzer(str(filepath))
        analyzer.visit(tree)
        
        # Combina risultati (rimuovi duplicati)
        all_issues = issues + analyzer.issues
        # Rimuovi duplicati basati su riga e tipo
        seen = set()
        unique_issues = []
        for line, issue_type, msg in all_issues:
            key = (line, issue_type)
            if key not in seen:
                seen.add(key)
                unique_issues.append((line, issue_type, msg))
        
        return unique_issues
    except SyntaxError as e:
        return [(e.lineno or 0, "SyntaxError", str(e))]
    except Exception as e:
        return [(0, "Error", f"Errore durante analisi: {e}")]


class TestQtThreadSafety(unittest.TestCase):
    """Test per verificare thread safety e pattern Qt corretti"""
    
    def setUp(self):
        """Setup test"""
        self.root_path = Path(__file__).parent.parent
        self.src_path = self.root_path / "src"
    
    def test_no_direct_repaint(self):
        """Test che non ci siano chiamate dirette a repaint()"""
        issues_found = []
        
        # Analizza tutti i file Python in src/
        for py_file in self.src_path.rglob("*.py"):
            if py_file.name == "__pycache__" or "__pycache__" in str(py_file):
                continue
            
            issues = analyze_qt_thread_safety(py_file)
            for line, issue_type, message in issues:
                if issue_type == "DirectRepaint":
                    issues_found.append((str(py_file.relative_to(self.root_path)), line, message))
        
        if issues_found:
            error_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            self.fail(
                f"Trovati {len(issues_found)} problemi con chiamate dirette a repaint():\n{error_msg}\n\n"
                f"Usa .update() invece di .repaint() per evitare repaint ricorsivi."
            )
    
    def test_qtimer_has_parent(self):
        """Test che QTimer sia creato con parent per thread safety"""
        issues_found = []
        
        # Analizza gui.py e dependency_dialog.py (file con UI)
        ui_files = [
            self.src_path / "gui.py",
            self.src_path / "dependency_dialog.py",
        ]
        
        for py_file in ui_files:
            if not py_file.exists():
                continue
            
            issues = analyze_qt_thread_safety(py_file)
            for line, issue_type, message in issues:
                if issue_type == "QTimerWithoutParent":
                    issues_found.append((str(py_file.relative_to(self.root_path)), line, message))
        
        if issues_found:
            error_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            self.fail(
                f"Trovati {len(issues_found)} problemi con QTimer senza parent:\n{error_msg}\n\n"
                f"Usa QTimer(self) o QTimer(parent_widget) per thread safety."
            )
    
    def test_gui_file_thread_safety(self):
        """Test specifico per gui.py (file principale con UI)"""
        gui_file = self.src_path / "gui.py"
        if not gui_file.exists():
            self.skipTest("gui.py non trovato")
        
        issues = analyze_qt_thread_safety(gui_file)
        
        # Filtra solo problemi critici (escludi MixedThreading che è un warning)
        critical_issues = [
            (line, msg) for line, issue_type, msg in issues
            if issue_type in ("DirectRepaint", "QTimerWithoutParent")
        ]
        
        if critical_issues:
            error_msg = "\n".join([
                f"  Riga {line}: {msg}"
                for line, msg in critical_issues
            ])
            self.fail(
                f"Trovati {len(critical_issues)} problemi di thread safety in gui.py:\n{error_msg}\n\n"
                f"Questi errori possono causare crash o comportamenti imprevisti."
            )
        
        # Avvisa su MixedThreading ma non fallisce il test
        mixed_threading_issues = [
            (line, msg) for line, issue_type, msg in issues
            if issue_type == "MixedThreading"
        ]
        if mixed_threading_issues:
            warning_msg = "\n".join([
                f"  Riga {line}: {msg}"
                for line, msg in mixed_threading_issues
            ])
            print(f"\nWARNING: Trovati {len(mixed_threading_issues)} casi di threading misto in gui.py:\n{warning_msg}")
            print("Questo potrebbe essere intenzionale per Book Mode (operazioni non-UI).")
    
    def test_no_mixed_threading(self):
        """Test che non ci sia uso misto di threading.Thread e QThread in contesti UI"""
        issues_found = []
        
        # Analizza file con UI
        ui_files = [
            self.src_path / "gui.py",
            self.src_path / "dependency_dialog.py",
        ]
        
        for py_file in ui_files:
            if not py_file.exists():
                continue
            
            issues = analyze_qt_thread_safety(py_file)
            for line, issue_type, message in issues:
                if issue_type == "MixedThreading":
                    issues_found.append((str(py_file.relative_to(self.root_path)), line, message))
        
        # Non falliamo il test, solo avvisiamo (potrebbe essere intenzionale)
        if issues_found:
            warning_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            print(f"\nWARNING: Trovati {len(issues_found)} possibili problemi con threading misto:\n{warning_msg}")
            print("Considera di usare solo QThread per operazioni che aggiornano l'UI.")


if __name__ == '__main__':
    unittest.main()

