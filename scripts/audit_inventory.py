#!/usr/bin/env python3
"""
Scan backend/ for audit logging patterns.
Outputs markdown table for audit report.
"""
import re
import os
from pathlib import Path
from dataclasses import dataclass
from typing import List

@dataclass
class AuditFinding:
    code_path: str
    file: str
    action: str
    audit_pattern: str
    central_auditlog: str  # "Yes", "Partial (JSON only)", "No"
    status: str  # "Covered", "Partial", "Gap"

PATTERNS = {
    "central": [
        r"AuditLog\.log\(",
        r"\.security_log\(",
        r"\.system_log\(",
    ],
    "json_column": [
        r"\.audit_log\s*=",
        r"\.audit_log\.append\(",
        r"_audit\(",
    ],
}

SECURITY_ACTIONS = {
    # Privilege escalations
    "delegate_capability": ("rbac_service.py", "privilege_escalation", "central"),
    "revoke_delegation": ("rbac_service.py", "privilege_revocation", "central"),
    "assign_role": ("rbac_service.py", "role_assignment", "central"),
    "change_user_role": ("admin.py", "user_role_changed", "central"),
    "change_user_status": ("admin.py", "user_status_changed", "central"),
    "change_user_password": ("admin.py", "admin_password_change", "central"),
    "delete_user": ("admin.py", "user_deleted", "central"),
    "approve_user": ("admin.py", "user_approved", "central"),
    "reject_user": ("admin.py", "user_rejected", "central"),
    # MCP tools (mcp_governance.py)
    "propose_mcp_server": ("mcp_governance.py", "mcp_tool_proposed", "json"),
    "vote_on_mcp_proposal": ("mcp_governance.py", "mcp_tool_voted", "json"),
    "approve_mcp_server": ("mcp_governance.py", "mcp_tool_approved", "json"),
    "revoke_mcp_tool": ("mcp_governance.py", "mcp_tool_revoked", "json"),
    "_audit": ("mcp_governance.py", "mcp_audit_internal", "json"),
    # Self-healing (self_healing_service.py)
    "detect_crashed_agents": ("self_healing_service.py", "agent_crash_detected", "central"),
    "recover_crashed_agent": ("self_healing_service.py", "agent_crash_recovered", "central"),
    "enter_degraded_mode": ("self_healing_service.py", "system_mode_degraded", "central"),
    "exit_degraded_mode": ("self_healing_service.py", "system_mode_normal", "central"),
    "trigger_circuit_breaker_escalation": ("self_healing_service.py", "circuit_breaker_escalation", "central"),
    "run_self_diagnostics": ("self_healing_service.py", "self_diagnostic", "central"),
    # Tool creation
    "propose_tool": ("tool_creation_service.py", "propose_tool", "?"),
    "vote_on_tool": ("tool_creation_service.py", "vote_on_tool", "?"),
    "_log_tool_activation": ("tool_creation_service.py", "tool_activation", "central"),
    "_execute_tool_creation": ("tool_creation_service.py", "execute_tool_creation", "?"),
    # Governance command service
    "_spawn_task_agent": ("governance_command_service.py", "spawn_task_agent", "no"),
    "_spawn_lead_agent": ("governance_command_service.py", "spawn_lead_agent", "no"),
    "_create_task": ("governance_command_service.py", "create_task", "no"),
    "execute": ("governance_command_service.py", "execute_directive", "no"),
    # Governance tool (actual functions in file)
    "spawn_agent": ("governance_tool.py", "spawn_agent", "no"),
    "liquidate_agent": ("governance_tool.py", "liquidate_agent", "no"),
    "create_task": ("governance_tool.py", "create_task", "no"),
    "complete_task": ("governance_tool.py", "complete_task", "no"),
    # Auth
    "signup": ("auth.py", "signup_request", "central"),
    "login": ("auth.py", "login_success/login_failed", "central"),
    "change_password": ("auth.py", "password_changed", "central"),
    "logout": ("auth.py", "logout", "central"),
    "voice_token": ("auth.py", "voice_token_issued", "central"),
}

def extract_function_body(content: str, func_name: str) -> str:
    """Extract the body of a function by name."""
    # Find the function definition
    pattern = rf"^(\s*)def {re.escape(func_name)}\s*\("
    match = re.search(pattern, content, re.MULTILINE)
    if not match:
        return ""

    indent = match.group(1).lstrip('\r')  # Remove any leading \r from mixed line endings
    start = match.start()

    # Find the end of the function (next function at same or less indent, or end of file)
    lines = content[start:].split('\n')
    body_lines = [lines[0]]

    for line in lines[1:]:
        if line.strip() == "":
            body_lines.append(line)
            continue
        # Check if this line starts a new function at same or less indent
        if re.match(rf"^{re.escape(indent)}def ", line):
            break
        body_lines.append(line)

    return '\n'.join(body_lines)

def scan_file(filepath: Path, findings: List[AuditFinding]):
    try:
        content = filepath.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        content = filepath.read_text(encoding='utf-8', errors='ignore')
    rel_path = filepath.relative_to(Path("backend"))

    # Skip test files
    if "tests" in str(rel_path):
        return

    for action, (expected_file, expected_action, expected_pattern) in SECURITY_ACTIONS.items():
        if expected_file in str(rel_path):
            # Extract function body for precise checking
            func_body = extract_function_body(content, action)
            if not func_body and f"def {action}" not in content:
                # Function not found in this file
                continue

            # Check patterns in function body (or whole file if function body extraction failed)
            check_content = func_body if func_body else content

            central = any(re.search(p, check_content) for p in PATTERNS["central"])
            json_col = any(re.search(p, check_content) for p in PATTERNS["json_column"])

            if central and json_col:
                pattern = "Both (central + JSON)"
                status = "Covered"
            elif central:
                pattern = "AuditLog.log()"
                status = "Covered"
            elif json_col:
                pattern = "tool.audit_log (JSON column)"
                status = "Partial"
            else:
                pattern = "None found"
                status = "Gap"

            findings.append(AuditFinding(
                code_path=f"{action}",
                file=str(rel_path),
                action=expected_action,
                audit_pattern=pattern,
                central_auditlog="Yes" if central else ("Partial (JSON only)" if json_col else "No"),
                status=status,
            ))

def main():
    backend = Path("backend")
    findings = []

    for py_file in backend.rglob("*.py"):
        scan_file(py_file, findings)

    # Sort by file, then action
    findings.sort(key=lambda f: (f.file, f.action))

    # Print markdown table
    print("| Code Path | File | Action | Audit Pattern | Central AuditLog? | Status |")
    print("|-----------|------|--------|---------------|-------------------|--------|")
    for f in findings:
        print(f"| {f.code_path} | {f.file} | {f.action} | {f.audit_pattern} | {f.central_auditlog} | {f.status} |")

if __name__ == "__main__":
    main()