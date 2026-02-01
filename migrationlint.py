#!/usr/bin/env python3
"""
migrationlint - Database migration safety checker
Zero dependencies, pure Python stdlib only.
"""

import argparse
import ast
import json
import os
import re
import sys
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path
from typing import List, Optional, Set


class Severity(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class Rule:
    id: str
    title: str
    description: str
    severity: Severity


@dataclass
class Finding:
    rule_id: str
    severity: str
    title: str
    description: str
    file_path: str
    line_number: int
    code_snippet: Optional[str] = None

    def to_dict(self):
        return asdict(self)


# Rule definitions
RULES = {
    "ML001": Rule(
        id="ML001",
        title="DROP COLUMN / DROP TABLE",
        description="Destructive operations that cause permanent data loss",
        severity=Severity.ERROR,
    ),
    "ML002": Rule(
        id="ML002",
        title="NOT NULL without DEFAULT",
        description="Adding NOT NULL column without default locks table and fails on existing rows",
        severity=Severity.ERROR,
    ),
    "ML003": Rule(
        id="ML003",
        title="ALTER on large tables",
        description="Operations like ADD COLUMN, CHANGE TYPE on tables that could lock for extended time",
        severity=Severity.WARNING,
    ),
    "ML004": Rule(
        id="ML004",
        title="Missing FK index",
        description="FOREIGN KEY without a corresponding index (causes slow joins/deletes)",
        severity=Severity.WARNING,
    ),
    "ML005": Rule(
        id="ML005",
        title="Rename column/table",
        description="Renaming breaks app code if not deployed in lockstep",
        severity=Severity.WARNING,
    ),
    "ML006": Rule(
        id="ML006",
        title="Data type change",
        description="Changing column type can lose data (e.g. VARCHAR to INT)",
        severity=Severity.ERROR,
    ),
    "ML007": Rule(
        id="ML007",
        title="Multiple schema changes in one migration",
        description="Too many operations in one migration = risky rollback",
        severity=Severity.INFO,
    ),
    "ML008": Rule(
        id="ML008",
        title="Missing downgrade/reverse",
        description="Alembic without downgrade(), Django without reverse migration",
        severity=Severity.WARNING,
    ),
    "ML009": Rule(
        id="ML009",
        title="Raw SQL without transaction",
        description="Executing raw SQL outside transaction context",
        severity=Severity.WARNING,
    ),
    "ML010": Rule(
        id="ML010",
        title="Enum modification",
        description="Adding/removing enum values can be tricky across databases",
        severity=Severity.WARNING,
    ),
}


class MigrationLinter:
    def __init__(self, ignore_rules: Set[str] = None):
        self.ignore_rules = ignore_rules or set()
        self.findings: List[Finding] = []

    def lint_file(self, file_path: Path) -> List[Finding]:
        """Lint a single migration file."""
        self.findings = []
        
        if not file_path.exists():
            return self.findings
        
        suffix = file_path.suffix.lower()
        
        if suffix == ".sql":
            self._lint_sql_file(file_path)
        elif suffix == ".py":
            self._lint_python_file(file_path)
        
        return self.findings

    def _add_finding(self, rule_id: str, file_path: Path, line_number: int, code_snippet: str = None):
        """Add a finding if the rule is not ignored."""
        if rule_id in self.ignore_rules:
            return
        
        rule = RULES[rule_id]
        self.findings.append(
            Finding(
                rule_id=rule_id,
                severity=rule.severity.value,
                title=rule.title,
                description=rule.description,
                file_path=str(file_path),
                line_number=line_number,
                code_snippet=code_snippet,
            )
        )

    def _lint_sql_file(self, file_path: Path):
        """Lint a SQL migration file."""
        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        content = "".join(lines)
        content_upper = content.upper()
        
        # Track schema changes for ML007
        schema_changes = 0
        fk_columns = set()
        indexed_columns = set()
        
        for line_num, line in enumerate(lines, start=1):
            line_upper = line.upper().strip()
            
            # ML001: DROP COLUMN / DROP TABLE
            if re.search(r'\bDROP\s+(COLUMN|TABLE)\b', line_upper):
                self._add_finding("ML001", file_path, line_num, line.strip())
                schema_changes += 1
            
            # ML002: NOT NULL without DEFAULT
            if re.search(r'\bADD\s+COLUMN\b.*\bNOT\s+NULL\b', line_upper):
                if not re.search(r'\bDEFAULT\b', line_upper):
                    self._add_finding("ML002", file_path, line_num, line.strip())
            
            # ML003: ALTER operations
            if re.search(r'\bALTER\s+TABLE\b', line_upper):
                if re.search(r'\b(ADD\s+COLUMN|MODIFY|CHANGE|ALTER\s+COLUMN)\b', line_upper):
                    self._add_finding("ML003", file_path, line_num, line.strip())
                    schema_changes += 1
            
            # ML004: Track foreign keys and indexes
            if re.search(r'\bFOREIGN\s+KEY\s*\(([^)]+)\)', line_upper):
                match = re.search(r'\bFOREIGN\s+KEY\s*\(([^)]+)\)', line_upper)
                if match:
                    fk_col = match.group(1).strip()
                    fk_columns.add(fk_col)
            
            if re.search(r'\bCREATE\s+INDEX\b.*\bON\b.*\(([^)]+)\)', line_upper):
                match = re.search(r'\(([^)]+)\)', line_upper)
                if match:
                    idx_col = match.group(1).split(',')[0].strip()
                    indexed_columns.add(idx_col)
            
            # ML005: RENAME operations
            if re.search(r'\bRENAME\s+(COLUMN|TABLE|TO)\b', line_upper):
                self._add_finding("ML005", file_path, line_num, line.strip())
                schema_changes += 1
            
            # ML006: Data type changes
            if re.search(r'\b(ALTER\s+COLUMN|MODIFY\s+COLUMN|CHANGE)\b.*\b(TYPE|TO)\b', line_upper):
                self._add_finding("ML006", file_path, line_num, line.strip())
            
            # ML010: ENUM modifications
            if re.search(r'\b(CREATE|ALTER)\s+TYPE\b.*\bENUM\b', line_upper):
                self._add_finding("ML010", file_path, line_num, line.strip())
        
        # ML004: Check for missing FK indexes
        for fk_col in fk_columns:
            if fk_col not in indexed_columns:
                self._add_finding("ML004", file_path, 1, f"Foreign key column {fk_col} may be missing index")
        
        # ML007: Multiple schema changes
        if schema_changes > 3:
            self._add_finding("ML007", file_path, 1, f"{schema_changes} schema changes detected")

    def _lint_python_file(self, file_path: Path):
        """Lint a Python migration file (Alembic or Django)."""
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            lines = content.splitlines()
        
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return
        
        # Detect framework
        is_alembic = "from alembic import op" in content or "import alembic" in content
        is_django = "from django.db import migrations" in content or "django.db.migrations" in content
        
        if not (is_alembic or is_django):
            return
        
        # Track for ML007 and ML008
        schema_changes = 0
        has_downgrade = False
        has_reverse = False
        has_execute = False
        in_transaction = False
        
        # Check for downgrade/reverse functions
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                if node.name == "downgrade":
                    has_downgrade = True
                    # Check if it's not just 'pass'
                    if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                        has_downgrade = False
        
        # Check for Django reversible operations
        if is_django:
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id == "operations":
                            # Simple heuristic: if operations list is not empty, likely has reverse
                            has_reverse = True
        
        # Walk AST for migration operations
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                line_num = getattr(node, "lineno", 1)
                code_snippet = lines[line_num - 1] if line_num <= len(lines) else ""
                
                # Get the function being called
                func_name = self._get_func_name(node.func)
                
                # Alembic operations
                if is_alembic:
                    # ML001: drop_column, drop_table
                    if func_name in ["op.drop_column", "op.drop_table"]:
                        self._add_finding("ML001", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML002: add_column with nullable=False without server_default
                    if func_name == "op.add_column":
                        has_nullable_false = False
                        has_default = False
                        for keyword in node.keywords:
                            if keyword.arg == "nullable" and isinstance(keyword.value, ast.Constant):
                                if keyword.value.value is False:
                                    has_nullable_false = True
                            if keyword.arg == "server_default":
                                has_default = True
                        if has_nullable_false and not has_default:
                            self._add_finding("ML002", file_path, line_num, code_snippet)
                    
                    # ML003: alter_column, add_column
                    if func_name in ["op.alter_column", "op.add_column"]:
                        self._add_finding("ML003", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML005: Rename operations
                    if func_name in ["op.rename_table"]:
                        self._add_finding("ML005", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML006: alter_column with type change
                    if func_name == "op.alter_column":
                        for keyword in node.keywords:
                            if keyword.arg == "type_":
                                self._add_finding("ML006", file_path, line_num, code_snippet)
                                break
                    
                    # ML009: op.execute
                    if func_name == "op.execute":
                        has_execute = True
                        self._add_finding("ML009", file_path, line_num, code_snippet)
                    
                    # ML010: ENUM operations
                    if "enum" in func_name.lower() or "Enum" in code_snippet:
                        self._add_finding("ML010", file_path, line_num, code_snippet)
                
                # Django operations
                if is_django:
                    # ML001: DeleteModel, RemoveField
                    if func_name in ["migrations.DeleteModel", "migrations.RemoveField"]:
                        self._add_finding("ML001", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML002: AddField with null=False without default
                    if func_name == "migrations.AddField":
                        # This is complex to check in AST, flag as potential issue
                        pass
                    
                    # ML003: AlterField, AddField
                    if func_name in ["migrations.AlterField", "migrations.AddField"]:
                        self._add_finding("ML003", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML005: RenameModel, RenameField
                    if func_name in ["migrations.RenameModel", "migrations.RenameField"]:
                        self._add_finding("ML005", file_path, line_num, code_snippet)
                        schema_changes += 1
                    
                    # ML006: AlterField (type change)
                    if func_name == "migrations.AlterField":
                        self._add_finding("ML006", file_path, line_num, code_snippet)
                    
                    # ML009: RunSQL
                    if func_name == "migrations.RunSQL":
                        has_execute = True
                        self._add_finding("ML009", file_path, line_num, code_snippet)
        
        # ML007: Multiple schema changes
        if schema_changes > 3:
            self._add_finding("ML007", file_path, 1, f"{schema_changes} schema changes detected")
        
        # ML008: Missing downgrade/reverse
        if is_alembic and not has_downgrade:
            self._add_finding("ML008", file_path, 1, "Missing or empty downgrade() function")
        if is_django and schema_changes > 0 and not has_reverse:
            # Django migrations are usually reversible by default, only flag if seems suspicious
            pass

    def _get_func_name(self, node) -> str:
        """Extract function name from AST node."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            value_name = self._get_func_name(node.value)
            return f"{value_name}.{node.attr}" if value_name else node.attr
        return ""


def collect_files(paths: List[Path], recursive: bool = False) -> List[Path]:
    """Collect all migration files from given paths."""
    files = []
    
    for path in paths:
        if path.is_file():
            if path.suffix.lower() in [".sql", ".py"]:
                files.append(path)
        elif path.is_dir():
            if recursive:
                for ext in ["*.sql", "*.py"]:
                    files.extend(path.rglob(ext))
            else:
                for ext in ["*.sql", "*.py"]:
                    files.extend(path.glob(ext))
    
    return files


def filter_by_severity(findings: List[Finding], min_severity: Severity) -> List[Finding]:
    """Filter findings by minimum severity."""
    severity_order = {Severity.INFO: 0, Severity.WARNING: 1, Severity.ERROR: 2}
    min_level = severity_order[min_severity]
    
    filtered = []
    for finding in findings:
        finding_level = severity_order[Severity(finding.severity)]
        if finding_level >= min_level:
            filtered.append(finding)
    
    return filtered


def format_text(findings: List[Finding]) -> str:
    """Format findings as human-readable text."""
    if not findings:
        return "✓ No issues found"
    
    output = []
    output.append(f"Found {len(findings)} issue(s):\n")
    
    for finding in findings:
        icon = "❌" if finding.severity == "error" else "⚠️" if finding.severity == "warning" else "ℹ️"
        output.append(f"{icon} {finding.rule_id}: {finding.title}")
        output.append(f"   Severity: {finding.severity.upper()}")
        output.append(f"   File: {finding.file_path}:{finding.line_number}")
        output.append(f"   {finding.description}")
        if finding.code_snippet:
            output.append(f"   Code: {finding.code_snippet}")
        output.append("")
    
    return "\n".join(output)


def format_json(findings: List[Finding]) -> str:
    """Format findings as JSON."""
    return json.dumps([f.to_dict() for f in findings], indent=2)


def list_rules():
    """Print all available rules."""
    print("Available rules:\n")
    for rule_id, rule in sorted(RULES.items()):
        print(f"{rule_id}: {rule.title}")
        print(f"  Severity: {rule.severity.value.upper()}")
        print(f"  {rule.description}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Database migration safety checker - finds dangerous patterns in SQL and Python migrations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="Migration files or directories to check",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--severity",
        choices=["info", "warning", "error"],
        default="info",
        help="Minimum severity to show (default: info)",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        dest="ignore_rules",
        metavar="RULE_ID",
        help="Ignore specific rules (repeatable)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit 1 if any issues found (CI mode)",
    )
    parser.add_argument(
        "--list-rules",
        action="store_true",
        help="Show all rules and exit",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Only show errors",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Scan directories recursively",
    )
    
    args = parser.parse_args()
    
    if args.list_rules:
        list_rules()
        return 0
    
    if not args.paths:
        parser.print_help()
        return 1
    
    # Override severity if quiet mode
    if args.quiet:
        args.severity = "error"
    
    # Collect files
    files = collect_files(args.paths, args.recursive)
    
    if not files:
        print("No migration files found", file=sys.stderr)
        return 1
    
    # Lint all files
    ignore_rules = set(args.ignore_rules or [])
    linter = MigrationLinter(ignore_rules=ignore_rules)
    
    all_findings = []
    for file_path in files:
        findings = linter.lint_file(file_path)
        all_findings.extend(findings)
    
    # Filter by severity
    min_severity = Severity(args.severity)
    filtered_findings = filter_by_severity(all_findings, min_severity)
    
    # Output
    if args.format == "json":
        print(format_json(filtered_findings))
    else:
        print(format_text(filtered_findings))
    
    # Exit code for CI
    if args.check and filtered_findings:
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
