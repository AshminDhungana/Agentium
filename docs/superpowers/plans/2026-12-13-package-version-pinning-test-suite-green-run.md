# Package Version Pinning & Test Suite Green Run (23.1.2) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Update all flagged backend dependencies to secure pinned versions (Critical/High/Medium severity) and verify the full test suite passes.

**Architecture:** Direct requirements file updates followed by full integration test execution against ephemeral Docker test infrastructure (PostgreSQL, Redis, ChromaDB). Major version upgrades require incremental fix-and-test cycles.

**Tech Stack:** Python 3.13, pip, pytest, docker-compose, alembic, PostgreSQL 15 (pgvector), Redis 7.2, ChromaDB 1.5.1

## Global Constraints

- **Target versions** (from spec): pillow=13.0.0, black=26.10.1, cryptography=50.0.0, gitpython=3.2.1, mcp=1.30.0, pypdf=6.21.4, opentelemetry-api=1.45.2, pylint=4.0.9, aiohttp=3.14.4, aiosmtplib=5.1.2, pytest=9.0.3, starlette=1.3.1, transformers=5.10.0, urllib3=2.8.0
- **Test infra**: `docker-compose.test.yml` — PostgreSQL:5432, Redis:6379, ChromaDB:8001
- **Test DB**: `agentium_test` (ephemeral, no volumes)
- **Test count**: 2,936 tests must pass
- **Vulnerability threshold**: 0 Critical/High/Medium after re-audit
- **Known risks accepted**: chromadb, ecdsa, orjson, python-jose, transformers (partial) — no fix available

---

### Task 1: Update backend/requirements.txt with Secure Versions

**Files:**
- Modify: `backend/requirements.txt` (all package lines)

**Interfaces:**
- Produces: Updated requirements.txt with 14 packages pinned to secure versions

- [ ] **Step 1: Backup current requirements.txt**
```bash
cp backend/requirements.txt backend/requirements.txt.bak
```

- [ ] **Step 2: Write updated requirements.txt**

Replace the following lines in `backend/requirements.txt`:

```text
# Line 14: pillow
pillow==13.0.0

# Line 22: fastapi (keep 0.129.0 - starlette is transitive)
fastapi==0.129.0

# Line 28: python-jose (keep 3.5.0 - no fix available)
python-jose==3.5.0

# Line 59: numpy (keep 1.26.4)
numpy==1.26.4

# Line 61: chromadb (keep 1.5.1 - no fix available)
chromadb==1.5.1

# Line 92: openai (keep 2.24.0)
openai==2.24.0

# Line 93: anthropic (keep 0.84.0)
anthropic==0.84.0

# Line 94: google-generativeai (keep 0.8.6)
google-generativeai==0.8.6

# Line 96: transformers
transformers==5.10.0

# Line 101: playwright (keep 1.49.1)
playwright==1.49.1

# Line 113: speechbrain (keep 1.1.0)
speechbrain==1.1.0

# Line 119: cryptography
cryptography>=43.0.0,<51.0.0

# Line 125: loguru (keep 0.7.3)
loguru==0.7.3

# Line 127: pandas (keep 2.2.3)
pandas==2.2.3

# Line 128: tenacity (keep 9.0.0)
tenacity==9.0.0

# Line 130: orjson (keep 3.11.6 - no fix available)
orjson==3.11.6

# Line 131: pylint
pylint==4.0.9

# Line 132: bandit (keep 1.9.4)
bandit==1.9.4

# Line 133: pyarrow (keep 23.0.1)
pyarrow==23.0.1

# Line 134: aiohttp
aiohttp==3.14.4

# Line 135: GitPython
GitPython==3.2.1

# Line 141: pytest
pytest==9.0.3

# Line 142: pytest-asyncio (keep 0.25.0)
pytest-asyncio==0.25.0

# Line 143: pytest-cov (keep 6.0.0)
pytest-cov==6.0.0

# Line 144: factory-boy (keep 3.3.1)
factory-boy==3.3.1

# Line 145: faker (keep 33.3.0)
faker==33.3.0

# Line 146: pytest-env (keep 1.1.5)
pytest-env==1.1.5

# Line 147: pytest-timeout (keep 2.4.0)
pytest-timeout==2.4.0

# Line 152: black
black==26.10.1

# Line 153: isort (keep 5.13.2)
isort==5.13.2

# Line 154: flake8 (keep 7.1.1)
flake8==7.1.1

# Line 155: mypy (keep 1.14.1)
mypy==1.14.1

# Line 156: pre-commit (keep 4.0.1)
pre-commit==4.0.1

# Line 161: prometheus-client (keep 0.24.1)
prometheus-client==0.24.1

# Line 162: opentelemetry-api
opentelemetry-api==1.45.2

# Line 163: opentelemetry-sdk (keep 1.29.0)
opentelemetry-sdk==1.29.0

# Line 164: opentelemetry-instrumentation-fastapi (keep 0.50b0)
opentelemetry-instrumentation-fastapi==0.50b0
```

Also update these additional packages (find and replace):
- `mcp==1.28.1` → `mcp==1.30.0` (line 3)
- `pypdf==6.13.3` → `pypdf==6.21.4` (line 14)
- `gitpython==3.1.50` → `GitPython==3.2.1` (line 135, note case change)
- `aiosmtplib==3.0.2` → `aiosmtplib==5.1.2` (line 44)
- `urllib3>=1.26.0,<2.1` → `urllib3==2.8.0` (line 49)
- `starlette` is transitive via fastapi — do not pin directly

- [ ] **Step 3: Verify file syntax**
```bash
pip install --dry-run -r backend/requirements.txt 2>&1 | head -20
```
Expected: No version conflicts, all packages resolvable

- [ ] **Step 4: Commit**
```bash
git add backend/requirements.txt
git commit -m "chore: pin backend deps to secure versions (23.1.2)"
```

---

### Task 2: Update backend/requirements-dev.txt with Secure Versions

**Files:**
- Modify: `backend/requirements-dev.txt`

**Interfaces:**
- Consumes: Task 1 (pytest version must match)
- Produces: Updated dev requirements with pytest 9.0.3

- [ ] **Step 1: Write updated requirements-dev.txt**

Replace in `backend/requirements-dev.txt`:
```text
# Line 3: pytest
pytest==9.0.3

# Line 4: pytest-asyncio (keep 0.25.0)
pytest-asyncio==0.25.0

# Line 5: pytest-cov (keep 6.0.0)
pytest-cov==6.0.0

# Line 6: pytest-env (keep 1.1.5)
pytest-env==1.1.5

# Line 7: factory-boy (keep 3.3.1)
factory-boy==3.3.1

# Line 8: faker (keep 33.3.0)
faker==33.3.0

# Line 11: locust (keep >=2.29)
locust>=2.29

# Line 12: pytest-benchmark (keep >=4.0)
pytest-benchmark>=4.0

# Line 13: py-cpuinfo (keep >=9.0)
py-cpuinfo>=9.0

# Line 14: jinja2 (keep >=3.1.2)
jinja2>=3.1.2

# Line 15: psutil (keep >=5.9.0)
psutil>=5.9.0

# Line 16: websockets (keep >=12.0)
websockets>=12.0

# Line 22: fakeredis[lua] (keep >=2.26)
fakeredis[lua]>=2.26

# Line 27: interrogate (keep >=1.7.0)
interrogate>=1.7.0

# Line 32: detect-secrets (keep >=1.5.0)
detect-secrets>=1.5.0

# Line 35: vulture (keep 2.14)
vulture==2.14
```

- [ ] **Step 2: Verify file syntax**
```bash
pip install --dry-run -r backend/requirements-dev.txt 2>&1 | head -20
```

- [ ] **Step 3: Commit**
```bash
git add backend/requirements-dev.txt
git commit -m "chore: pin dev deps to secure versions (23.1.2)"
```

---

### Task 3: Start Test Infrastructure

**Files:**
- None (operational)

**Interfaces:**
- Requires: Docker Desktop running
- Produces: Running PostgreSQL, Redis, ChromaDB containers

- [ ] **Step 1: Start test services**
```bash
docker compose -f docker-compose.test.yml up -d
```

- [ ] **Step 2: Wait for healthchecks**
```bash
# Wait for all 3 services to report healthy
timeout 120 bash -c 'until docker compose -f docker-compose.test.yml ps --format json | jq -e "all(.Health == \"healthy\")"; do sleep 2; done'
```
Expected: All 3 containers (postgres, redis, chromadb) show "healthy"

- [ ] **Step 3: Verify connectivity**
```bash
# PostgreSQL
docker exec agentium-test-postgres pg_isready -U agentium -d agentium_test
# Redis
docker exec agentium-test-redis redis-cli ping
# ChromaDB
curl -sf http://localhost:8001/api/v2/heartbeat
```
Expected: All three succeed

---

### Task 4: Apply Database Migrations to Test DB

**Files:**
- None (operational)

**Interfaces:**
- Consumes: Task 3 (running PostgreSQL)
- Produces: Test DB at alembic head

- [ ] **Step 1: Set DATABASE_URL for test DB**
```bash
export DATABASE_URL=postgresql://agentium:agentium@localhost:5432/agentium_test
```

- [ ] **Step 2: Run alembic upgrade**
```bash
cd backend && alembic upgrade head
```
Expected: All migrations applied successfully, no errors

- [ ] **Step 3: Verify tables created**
```bash
cd backend && python -c "from models.database import init_db; from sqlalchemy import inspect; eng = init_db(); print([t for t in inspect(eng).get_table_names() if not t.startswith('alembic')])"
```
Expected: List of 40+ entity tables (no alembic_version only)

---

### Task 5: Install Updated Dependencies & Run Full Test Suite

**Files:**
- None (operational)

**Interfaces:**
- Consumes: Task 1, 2 (updated requirements), Task 4 (migrated DB)
- Produces: Test results (pass/fail)

- [ ] **Step 1: Install production dependencies**
```bash
cd backend && pip install -r requirements.txt
```
Expected: All packages install without conflicts

- [ ] **Step 2: Install dev dependencies**
```bash
cd backend && pip install -r requirements-dev.txt
```
Expected: All packages install without conflicts

- [ ] **Step 3: Run full test suite**
```bash
cd backend && pytest tests -v --tb=short 2>&1 | tee test-results.log
```
Expected: **All 2,936 tests pass** (0 failures, 0 errors)

- [ ] **Step 4: If failures occur — categorize and fix**

For each failure, determine root cause:
| Category | Action |
|----------|--------|
| ImportError / ModuleNotFoundError | Check if package renamed (e.g., `gitpython` → `GitPython`) |
| API changed (function signature, removed method) | Update calling code to match new API |
| Deprecation warnings promoted to errors | Fix usage or pin to version before breaking change |
| Test fixture / async issues (pytest 9.x) | Update test code to pytest 9.x patterns |
| FastAPI/Starlette integration | May need FastAPI upgrade if starlette transitive dep conflicts |

**Fix cycle per failure:**
1. Identify failing test and error message
2. Check changelog for upgraded package
3. Apply minimal fix to source code (not test)
4. Re-run failing test: `pytest tests/path/to/test.py::test_name -v`
5. Commit fix: `git commit -m "fix: adjust for <package> <version> API change"`

Repeat until all tests pass.

---

### Task 6: Re-run Vulnerability Audit

**Files:**
- None (operational)

**Interfaces:**
- Consumes: Task 1, 2 (updated requirements), Task 5 (passing tests)
- Produces: Audit report confirming 0 Critical/High/Medium

- [ ] **Step 1: Run vulnerability audit**
```bash
cd "E:\Ongoing Projects\Agentium"
python -m scripts.vuln_audit.audit \
  --requirements backend/requirements.txt \
  --requirements-dev backend/requirements-dev.txt \
  --output vuln-audit-output/post-fix-report.json
```

- [ ] **Step 2: Verify results**
```bash
python -c "
import json
with open('vuln-audit-output/post-fix-report.json') as f:
    data = json.load(f)
critical = sum(1 for v in data['vulnerabilities'] if v.get('severity') == 'CRITICAL')
high = sum(1 for v in data['vulnerabilities'] if v.get('severity') == 'HIGH')
medium = sum(1 for v in data['vulnerabilities'] if v.get('severity') == 'MEDIUM')
print(f'Critical: {critical}, High: {high}, Medium: {medium}')
assert critical == 0 and high == 0 and medium == 0, 'Vulnerabilities remain!'
print('SUCCESS: Zero Critical/High/Medium vulnerabilities')
"
```
Expected: `Critical: 0, High: 0, Medium: 0`

- [ ] **Step 3: Generate updated summary**
```bash
python -m scripts.vuln_audit.report \
  --input vuln-audit-output/post-fix-report.json \
  --output vuln-audit-output/post-fix-summary.md
```

---

### Task 7: Clean Up Test Infrastructure & Final Commit

**Files:**
- None (operational)

**Interfaces:**
- Consumes: All previous tasks
- Produces: Clean state, committed changes

- [ ] **Step 1: Stop test infrastructure**
```bash
docker compose -f docker-compose.test.yml down -v
```

- [ ] **Step 2: Remove backup file**
```bash
rm backend/requirements.txt.bak
```

- [ ] **Step 3: Final verification commit**
```bash
git add backend/requirements.txt backend/requirements-dev.txt
git commit -m "chore: 23.1.2 complete - secure deps pinned, test suite green"
```

- [ ] **Step 4: Push to remote (optional)**
```bash
git push origin main
```

---

## Self-Review Checklist

- [x] **Spec coverage**: All 7 spec steps mapped to tasks (requirements update → test infra → migrations → install → test → audit → cleanup)
- [x] **Placeholder scan**: No TBD/TODO; all commands executable; all versions concrete
- [x] **Type consistency**: Package names match PyPI (GitPython case, not gitpython); pytest version consistent across prod/dev
- [x] **Breaking change handling**: Task 5 explicitly categorizes failure types and fix cycle
- [x] **Rollback**: Backup file created in Task 1, removable in Task 7
- [x] **Known risks documented**: chromadb, ecdsa, orjson, python-jose, transformers accepted as no-fix

---

## Execution Options

**Plan complete and saved to `docs/superpowers/plans/2026-12-13-package-version-pinning-test-suite-green-run.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**