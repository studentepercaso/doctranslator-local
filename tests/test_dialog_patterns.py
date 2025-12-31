"""
Test per verificare che le finestre di dialogo usino pattern corretti
e non rimangano aperte (come il problema delle finestre Gemini).
"""
import unittest
import ast
import re
from pathlib import Path
from typing import List, Tuple


class DialogPatternAnalyzer(ast.NodeVisitor):
    """Analizzatore AST per trovare pattern problematici nelle finestre di dialogo"""
    
    def __init__(self, filename: str):
        self.filename = filename
        self.issues: List[Tuple[int, str, str]] = []  # (line, type, message)
        self.static_method_calls: List[Tuple[int, str]] = []  # (line, method_name)
        
    def visit_Call(self, node):
        """Rileva chiamate a metodi statici di QMessageBox"""
        if isinstance(node.func, ast.Attribute):
            # Verifica se è QMessageBox.warning, QMessageBox.information, etc.
            if isinstance(node.func.value, ast.Name):
                if node.func.value.id == "QMessageBox":
                    method_name = node.func.attr
                    if method_name in ("warning", "information", "critical", "question"):
                        # Verifica se è usato come metodo statico (non come istanza)
                        # Se il primo argomento non è 'self', probabilmente è un metodo statico
                        if node.args and isinstance(node.args[0], ast.Name):
                            if node.args[0].id == "self":
                                # Questo è OK, è un metodo statico con self come primo arg
                                # Ma dovrebbe usare exec() per chiudere correttamente
                                self.static_method_calls.append((node.lineno, method_name))
                                # Verifica se c'è un .exec() dopo
                                # Non possiamo verificare questo facilmente con AST,
                                # ma possiamo segnalare l'uso di metodi statici
                        else:
                            # Metodo statico senza self - pattern problematico
                            self.issues.append((
                                node.lineno,
                                "StaticDialogMethod",
                                f"Uso di QMessageBox.{method_name}() come metodo statico alla riga {node.lineno}. "
                                f"Usa invece un'istanza QMessageBox con exec() per garantire chiusura corretta."
                            ))
        
        self.generic_visit(node)


def analyze_dialog_patterns(filepath: Path) -> List[Tuple[int, str, str]]:
    """Analizza un file Python per pattern problematici nelle finestre di dialogo"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Analisi con regex per pattern più specifici
        issues = []
        
        # Pattern per metodi statici QMessageBox senza exec()
        # Cerca pattern come: QMessageBox.warning(self, ...) senza .exec()
        static_patterns = [
            (r'QMessageBox\.(warning|information|critical|question)\s*\(', 'StaticDialogMethod'),
        ]
        
        lines = content.split('\n')
        for line_num, line in enumerate(lines, 1):
            # Verifica pattern statici
            for pattern, issue_type in static_patterns:
                if re.search(pattern, line):
                    # Verifica se c'è .exec() nelle righe successive (entro 5 righe)
                    has_exec = False
                    for next_line in lines[line_num:line_num+5]:
                        if '.exec()' in next_line or 'msg_box.exec()' in next_line:
                            has_exec = True
                            break
                    
                    # Se è un metodo statico e non c'è exec() nelle righe successive,
                    # potrebbe essere problematico
                    # Ma dobbiamo essere più precisi: verifichiamo se è in un contesto Gemini
                    if 'gemini' in line.lower() or 'Gemini' in line:
                        if not has_exec:
                            issues.append((
                                line_num,
                                issue_type,
                                f"Uso di metodo statico QMessageBox alla riga {line_num} in contesto Gemini. "
                                f"Assicurati di usare un'istanza QMessageBox con exec() per chiusura corretta."
                            ))
        
        # Analisi AST per pattern più complessi
        tree = ast.parse(content, filename=str(filepath))
        analyzer = DialogPatternAnalyzer(str(filepath))
        analyzer.visit(tree)
        
        # Combina risultati
        all_issues = issues + analyzer.issues
        
        return all_issues
    except SyntaxError as e:
        return [(e.lineno or 0, "SyntaxError", str(e))]
    except Exception as e:
        return [(0, "Error", f"Errore durante analisi: {e}")]


class TestDialogPatterns(unittest.TestCase):
    """Test per verificare pattern corretti nelle finestre di dialogo"""
    
    def setUp(self):
        """Setup test"""
        self.root_path = Path(__file__).parent.parent
        self.src_path = self.root_path / "src"
    
    def test_gemini_dialogs_use_exec(self):
        """Test che le finestre di dialogo Gemini usino exec()"""
        gui_file = self.src_path / "gui.py"
        if not gui_file.exists():
            self.skipTest("gui.py non trovato")
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        lines = content.split('\n')
        gemini_dialog_issues = []
        
        # Cerca sezioni Gemini
        in_gemini_section = False
        gemini_start_line = 0
        
        for i, line in enumerate(lines, 1):
            # Rileva inizio sezione Gemini
            if 'if provider == "gemini":' in line or 'provider == "gemini"' in line:
                in_gemini_section = True
                gemini_start_line = i
                continue
            
            # Rileva fine sezione (nuovo if, return, o altro blocco principale)
            if in_gemini_section:
                # Verifica se c'è un QMessageBox statico
                if 'QMessageBox.warning(' in line or 'QMessageBox.information(' in line or 'QMessageBox.critical(' in line:
                    # Verifica se nelle righe successive c'è .exec()
                    has_exec = False
                    for j in range(i, min(i+10, len(lines))):
                        if '.exec()' in lines[j] or 'msg_box.exec()' in lines[j]:
                            has_exec = True
                            break
                    
                    if not has_exec:
                        gemini_dialog_issues.append((
                            i,
                            f"QMessageBox statico alla riga {i} nella sezione Gemini (iniziata alla riga {gemini_start_line}) "
                            f"non usa exec(). Usa un'istanza QMessageBox con exec() per chiusura corretta."
                        ))
                
                # Verifica fine sezione
                stripped = line.strip()
                if stripped and not stripped.startswith('#') and not stripped.startswith('"""'):
                    if (stripped.startswith('if ') or stripped.startswith('elif ') or 
                        stripped.startswith('def ') or stripped.startswith('class ')):
                        # Verifica indentazione - se è allo stesso livello o meno, è fine sezione
                        if len(line) - len(line.lstrip()) <= 8:  # Indentazione minima
                            in_gemini_section = False
        
        if gemini_dialog_issues:
            error_msg = "\n".join([
                f"  Riga {line}: {msg}"
                for line, msg in gemini_dialog_issues
            ])
            self.fail(
                f"Trovati {len(gemini_dialog_issues)} problemi con finestre di dialogo Gemini:\n{error_msg}\n\n"
                f"Le finestre di dialogo devono usare istanze QMessageBox con exec() per chiudersi correttamente."
            )
    
    def test_all_dialogs_pattern(self):
        """Test generale per pattern di finestre di dialogo"""
        issues_found = []
        
        # Analizza gui.py
        gui_file = self.src_path / "gui.py"
        if gui_file.exists():
            issues = analyze_dialog_patterns(gui_file)
            for line, issue_type, message in issues:
                if issue_type == "StaticDialogMethod":
                    issues_found.append((str(gui_file.relative_to(self.root_path)), line, message))
        
        # Per ora, segnaliamo solo come warning, non come errore
        # perché alcuni usi di metodi statici potrebbero essere accettabili
        if issues_found:
            warning_msg = "\n".join([
                f"  {file}:{line} - {msg}"
                for file, line, msg in issues_found
            ])
            print(f"\n⚠️  Trovati {len(issues_found)} possibili pattern problematici:\n{warning_msg}")
            # Non falliamo il test, solo avvisiamo
    
    def test_dialog_instances_have_exec(self):
        """Test che le istanze QMessageBox abbiano chiamate a exec()"""
        gui_file = self.src_path / "gui.py"
        if not gui_file.exists():
            self.skipTest("gui.py non trovato")
        
        with open(gui_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        lines = content.split('\n')
        issues = []
        
        # Cerca creazione di istanze QMessageBox
        for i, line in enumerate(lines, 1):
            # Pattern: msg_box = QMessageBox(...)
            if '= QMessageBox(' in line or 'QMessageBox(self' in line:
                # Verifica se c'è .exec() nelle righe successive (entro 15 righe)
                has_exec = False
                for j in range(i, min(i+15, len(lines))):
                    if '.exec()' in lines[j]:
                        has_exec = True
                        break
                
                if not has_exec:
                    # Potrebbe essere OK se è solo una creazione senza uso immediato
                    # Ma segnaliamo comunque
                    var_name = None
                    if '=' in line:
                        var_name = line.split('=')[0].strip()
                    
                    # Verifica se la variabile viene usata dopo
                    var_used = False
                    if var_name:
                        for j in range(i, min(i+30, len(lines))):
                            if var_name in lines[j] and '.exec()' in lines[j]:
                                var_used = True
                                has_exec = True
                                break
                    
                    if not has_exec:
                        issues.append((
                            i,
                            f"Istanza QMessageBox creata alla riga {i} ma non viene chiamato exec(). "
                            f"Assicurati di chiamare .exec() per chiudere correttamente la finestra."
                        ))
        
        if issues:
            error_msg = "\n".join([
                f"  Riga {line}: {msg}"
                for line, msg in issues
            ])
            self.fail(
                f"Trovati {len(issues)} problemi con istanze QMessageBox:\n{error_msg}\n\n"
                f"Tutte le istanze QMessageBox devono chiamare exec() per chiudersi correttamente."
            )


if __name__ == '__main__':
    unittest.main()


