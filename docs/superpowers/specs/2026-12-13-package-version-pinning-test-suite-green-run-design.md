# Package Version Pinning & Test Suite Green Run (23.1.2)

**Date**: 2026-12-13
**Status**: Approved for Implementation
**Related**: TODO.md §23.1.2, Vulnerability Audit (23.1.1)

---

## 1. Problem Statement

The vulnerability audit (task 23.1.1) identified **199 vulnerabilities** across 19 production packages + 1 dev package in `backend/requirements.txt` and `backend/requirements-dev.txt`. Severity breakdown: 2 Critical, 32 High, 22 Medium, 143 Low.

This task addresses the **Critical/High + Medium** severity vulnerabilities (57 instances across ~15 unique packages) by updating to secure pinned versions and verifying the full test suite passes.

---

## 2. Scope

### In Scope
- `backend/requirements.txt` — 19 production packages with vulnerabilities
- `backend/requirements-dev.txt` — 1 dev package (pytest)
- Target: All Critical, High, and Medium severity vulnerabilities

### Out of Scope (Separate Tasks)
- Low severity (143 items) — routine maintenance (23.1.2 follow-up)
- No-fix-available packages — documented as known risks
- Frontend npm dependencies — §23.3
- Docker base images — §23.4

---

## 3. Version Selection Strategy

For packages with multiple fix versions across severity levels, **use the highest fixed version** (includes all prior fixes):

| Package | Current | Target | Severity Addressed | Notes |
|---------|---------|--------|-------------------|-------|
| **pillow** | 12.2.0 | **13.0.0** | Critical, High, Medium, Low | Major version; fixes RCE, heap overflows, DoS |
| **black** | 24.10.0 | **26.10.1** | High, Low | Major version; GitHub Action RCE fix |
| **cryptography** | 45.0.7 | **50.0.0** | High, Low | Major version; bundled OpenSSL + Bleichenbacher + more |
| **gitpython** | 3.1.50 | **3.2.1** | High, Medium, Low | Multiple command injection CVEs |
| **mcp** | 1.28.1 | **1.30.0** | Critical, Medium | OAuth credential forwarding fix |
| **pypdf** | 6.13.3 | **6.21.4** | High, Medium, Low | DoS, infinite loops, memory issues |
| **opentelemetry-api** | 1.29.0 | **1.45.2** | Medium | ReDoS in trace parsing |
| **pylint** | 4.0.5 | **4.0.9** | Low | Pickle cache RCE (stat cache → JSON) |
| **aiohttp** | 3.14.1 | **3.14.4** | Low | 17 CVEs: request smuggling, cookie issues, DoS |
| **aiosmtplib** | 3.0.2 | **5.1.2** | Low | Major version; SMTP injection + STARTTLS buffer |
| **pytest** | 8.4.0 | **9.0.3** | Low | Major version; in both prod + dev |
| **starlette** | 0.52.1 | **1.3.1** | Low | Major version; transitive via FastAPI |
| **transformers** | 4.53.0 | **5.10.0** | Low | Major version; multiple CVEs fixed |
| **urllib3** | 2.0.7 | **2.8.0** | Low | Latest 2.x with multiple fixes |

### Known Risks (No Fix Available — Accept for This Cycle)
| Package | CVEs | Reason |
|---------|------|--------|
| chromadb | 4 (PYSEC-2026-311, 3814, 3815, 3813) | No upstream fix; auth bypass + code injection |
| ecdsa | 1 (PYSEC-2026-1325) | Timing attack; project considers out of scope |
| orjson | 3 (PYSEC-2026-4405, 4403, 4406) | Memory safety; no fix released |
| python-jose | 1 (PYSEC-2026-4298) | No fix available |
| transformers | 8 (partial) | Some CVEs have no fix in 5.x |

---

## 4. Implementation Approach

### Step 1: Update Requirements Files
- Edit `backend/requirements.txt` with pinned secure versions above
- Edit `backend/requirements-dev.txt` with pytest 9.0.3

### Step 2: Provision Test Infrastructure
```bash
docker compose -f docker-compose.test.yml up -d
```
Services: PostgreSQL (5432), Redis (6379), ChromaDB (8001)

### Step 3: Apply Database Migrations
```bash
cd backend && alembic upgrade head
```
Run against test database (`agentium_test`).

### Step 4: Execute Full Test Suite
```bash
cd backend && pytest tests -v
```
Target: All 2,936 tests pass (including integration tests requiring services).

### Step 5: Fix Breaking Changes
Address any API changes from major version upgrades:
- **black 24→26**: Config format changes, cache behavior
- **pytest 8→9**: Fixture/API changes, async handling
- **starlette 0.52→1.3**: Via FastAPI; may require FastAPI upgrade
- **transformers 4→5**: Model loading API changes
- **cryptography 45→50**: Deprecated APIs removed
- **aiosmtplib 3→5**: Complete API redesign

### Step 6: Re-run Vulnerability Audit
```bash
python -m scripts.vuln_audit.audit --requirements backend/requirements.txt --requirements-dev backend/requirements-dev.txt
```
Confirm 0 Critical/High/Medium vulnerabilities remain.

### Step 7: Commit Changes
Commit updated `requirements.txt` and `requirements-dev.txt`.

---

## 5. Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Breaking API in major upgrades | High | High | Run full suite; fix incrementally; check changelogs |
| Transitive dep conflicts (starlette/FastAPI) | Medium | High | Pin direct deps only; upgrade FastAPI if needed |
| Test infra unavailable | Low | Medium | docker-compose.test.yml matches CI exactly |
| DB migration failures | Low | Medium | Fresh test DB + `alembic upgrade head` |
| ChromaDB version drift | Low | Low | Test compose uses 1.5.1 (matches requirements) |

---

## 6. Success Criteria

1. ✅ **Zero Critical/High/Medium vulnerabilities** in re-audit
2. ✅ **All 2,936 backend tests pass** (`pytest backend/tests`)
3. ✅ **No new vulnerabilities introduced** by updates
4. ✅ **Updated requirements files committed** to git

---

## 7. Rollback Plan

If test failures are blocking and cannot be resolved in reasonable time:
1. `git checkout backend/requirements.txt backend/requirements-dev.txt`
2. `pip install -r backend/requirements.txt`
3. Document unresolved breaking changes for future targeted effort

---

## 8. References

- Vulnerability Audit Report: `vuln-audit-output/vuln-summary.md`
- Update Plan: `vuln-audit-output/update-plan.md`
- Runbook: `docs/superpowers/runbooks/2026-12-12-vulnerability-audit-runbook.md`
- TODO.md §23.1.2