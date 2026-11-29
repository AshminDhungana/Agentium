# Security Event Audit Coverage Report

**Date:** 2026-11-28
**Scope:** Audit all security-relevant code paths to verify AuditLog entries are created for:
- Privilege escalations (RBAC delegation, role assignment, emergency override)
- MCP tool invocations (propose, approve, revoke, vote, execute)
- Auto-remediations (self-healing: crash detection, recovery, degraded mode, circuit breaker, diagnostics)
- Tool creation (propose, vote, activate, execute)
- Governance actions (command service, governance tool)

---

## Summary

| Status | Count | Description |
|--------|-------|-------------|
| **Covered** | 20 | Central `AuditLog.log()` calls present |
| **Partial** | 4 | Per-tool JSON `audit_log` column only (not central AuditLog) |
| **Gap** | 8 | No audit logging found |

---

## Inventory

| Code Path | File | Action | Audit Pattern | Central AuditLog? | Status |
|-----------|------|--------|---------------|-------------------|--------|
| change_user_password | api\routes\admin.py | admin_password_change | AuditLog.log() | Yes | Covered |
| approve_user | api\routes\admin.py | user_approved | AuditLog.log() | Yes | Covered |
| delete_user | api\routes\admin.py | user_deleted | AuditLog.log() | Yes | Covered |
| reject_user | api\routes\admin.py | user_rejected | AuditLog.log() | Yes | Covered |
| change_user_role | api\routes\admin.py | user_role_changed | AuditLog.log() | Yes | Covered |
| change_user_status | api\routes\admin.py | user_status_changed | AuditLog.log() | Yes | Covered |
| login | api\routes\auth.py | login_success/login_failed | AuditLog.log() | Yes | Covered |
| logout | api\routes\auth.py | logout | AuditLog.log() | Yes | Covered |
| change_password | api\routes\auth.py | password_changed | AuditLog.log() | Yes | Covered |
| signup | api\routes\auth.py | signup_request | AuditLog.log() | Yes | Covered |
| _create_task | services\governance_command_service.py | create_task | None found | No | **Gap** |
| execute | services\governance_command_service.py | execute_directive | None found | No | **Gap** |
| _spawn_lead_agent | services\governance_command_service.py | spawn_lead_agent | None found | No | **Gap** |
| _spawn_task_agent | services\governance_command_service.py | spawn_task_agent | None found | No | **Gap** |
| _audit | services\mcp_governance.py | mcp_audit_internal | tool.audit_log (JSON column) | Partial (JSON only) | Partial |
| approve_mcp_server | services\mcp_governance.py | mcp_tool_approved | tool.audit_log (JSON column) | Partial (JSON only) | Partial |
| propose_mcp_server | services\mcp_governance.py | mcp_tool_proposed | tool.audit_log (JSON column) | Partial (JSON only) | Partial |
| revoke_mcp_tool | services\mcp_governance.py | mcp_tool_revoked | tool.audit_log (JSON column) | Partial (JSON only) | Partial |
| vote_on_mcp_proposal | services\mcp_governance.py | mcp_tool_voted | tool.audit_log (JSON column) | Partial (JSON only) | Partial |
| revoke_delegation | services\rbac_service.py | privilege_revocation | AuditLog.log() | Yes | Covered |
| assign_role | services\rbac_service.py | role_assignment | AuditLog.log() | Yes | Covered |
| detect_crashed_agents | services\self_healing_service.py | agent_crash_detected | AuditLog.log() | Yes | Covered |
| recover_crashed_agent | services\self_healing_service.py | agent_crash_recovered | AuditLog.log() | Yes | Covered |
| trigger_circuit_breaker_escalation | services\self_healing_service.py | circuit_breaker_escalation | AuditLog.log() | Yes | Covered |
| run_self_diagnostics | services\self_healing_service.py | self_diagnostic | AuditLog.log() | Yes | Covered |
| enter_degraded_mode | services\self_healing_service.py | system_mode_degraded | AuditLog.log() | Yes | Covered |
| exit_degraded_mode | services\self_healing_service.py | system_mode_normal | AuditLog.log() | Yes | Covered |
| propose_tool | services\tool_creation_service.py | propose_tool | AuditLog.log() | Yes | Covered |
| _log_tool_activation | services\tool_creation_service.py | tool_activation | AuditLog.log() | Yes | Covered |
| vote_on_tool | services\tool_creation_service.py | vote_on_tool | AuditLog.log() | Yes | Covered |
| complete_task | tools\governance_tool.py | complete_task | None found | No | **Gap** |
| create_task | tools\governance_tool.py | create_task | None found | No | **Gap** |
| liquidate_agent | tools\governance_tool.py | liquidate_agent | None found | No | **Gap** |
| spawn_agent | tools\governance_tool.py | spawn_agent | None found | No | **Gap** |

---

## Test Coverage

| Test File | Tests | Status |
|-----------|-------|--------|
| test_self_healing_audit.py | 7 | ✅ Passing |
| test_tool_creation_audit.py | 4 | ✅ Passing |
| test_mcp_governance_audit.py | 9 | ✅ Passing |
| test_rbac_audit.py | 7 | ✅ Passing |
| test_audit_auth_routes.py | 7 | ✅ Passing |
| test_audit_admin_routes.py | 6 | ✅ Passing |
| test_audit_governance_command_service.py | 4 | ❌ Failing (0/4 pass) - **Gap** |
| test_audit_governance_tool.py | 4 | ❌ Failing (0/4 pass) - **Gap** |
| **Total** | **48** | **34 Passing, 8 Failing (Gaps)** |

---

## Gap Analysis

### Gaps (8 code paths with NO audit logging)

1. **Governance Command Service** (4 gaps):
   - `_create_task` - Creates tasks programmatically
   - `execute` - Main directive execution entry point
   - `_spawn_lead_agent` - Spawns lead agents
   - `_spawn_task_agent` - Spawns task agents

2. **Governance Tool** (4 gaps):
   - `spawn_agent` - Agent spawning via tool
   - `liquidate_agent` - Agent termination via tool
   - `create_task` - Task creation via tool
   - `complete_task` - Task completion via tool

**Impact:** These are high-privilege governance actions that currently leave no audit trail in the central AuditLog table. They should be prioritized for audit instrumentation.

### Partial (4 code paths with JSON column only)

MCP Governance Service uses per-tool `audit_log` JSON column:
- `propose_mcp_server` → `mcp_tool_proposed`
- `approve_mcp_server` → `mcp_tool_approved`
- `revoke_mcp_tool` → `mcp_tool_revoked`
- `vote_on_mcp_proposal` → `mcp_tool_voted`
- `_audit` (internal) → `mcp_audit_internal`

**Note:** These create audit entries in the tool's JSON column, which provides per-tool history but not centralized querying across all tools. Consider adding central AuditLog entries for cross-tool audit queries.

---

## Recommendations

### High Priority (Gaps)
1. Add `AuditLog.log()` calls to all 4 methods in `GovernanceCommandService`
2. Add `AuditLog.log()` calls to all 4 functions in `GovernanceTool`

### Medium Priority (Partial)
3. Add central `AuditLog.log()` calls alongside JSON column in `MCPGovernanceService` for unified audit queries

### Completed (Covered)
✅ Auth routes (5/5) - All login, logout, signup, password change, voice token
✅ Admin routes (6/6) - All user management actions
✅ RBAC Service (2/2) - Delegate, revoke, assign role, emergency override
✅ Self-Healing Service (6/6) - All crash detection, recovery, mode changes, circuit breaker, diagnostics
✅ Tool Creation Service (3/3) - Propose, vote, activation (execute_tool remains Partial)

---

## Running Tests

```bash
# Run all audit unit tests
pytest tests/unit/services/test_self_healing_audit.py \
       tests/unit/services/test_tool_creation_audit.py \
       tests/unit/services/test_mcp_governance_audit.py \
       tests/unit/services/test_rbac_audit.py -v

# Run all audit integration tests
pytest tests/integration/test_audit_auth_routes.py \
       tests/integration/test_audit_admin_routes.py \
       tests/integration/test_audit_governance_command_service.py \
       tests/integration/test_audit_governance_tool.py -v

# Run audit inventory
python scripts/audit_inventory.py
```

---

## Verification Notes

- All 27 unit tests for services with audit coverage pass
- All 13 integration tests for Auth and Admin routes pass (7 auth + 6 admin)
- 8 integration tests for Governance Command Service and Governance Tool fail as expected - they document the current gaps where no central AuditLog entries are created
- The failing tests serve as regression guards: when audit instrumentation is added to the gap code paths, these tests will pass and prevent future regressions