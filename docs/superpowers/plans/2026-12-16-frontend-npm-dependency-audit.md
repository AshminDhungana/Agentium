# Frontend NPM Dependency Vulnerability & Maintenance Audit — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix all critical/high npm vulnerabilities in frontend/package.json and audit for unmaintained packages using a conservative approach that minimizes breaking changes.

**Architecture:** Conservative batch update strategy — run `npm audit fix` for non-breaking fixes, then update direct dependencies in 4 ordered batches (Security-Critical → Build Tools → Testing/Storybook → Dev Tooling), verifying build and tests after each batch. Audit direct dependencies for maintenance status.

**Tech Stack:** Node.js, npm, TypeScript, Vite, React 18, Vitest, Storybook, ESLint 9 (flat config)

---

## Global Constraints

- Target: **0 critical, 0 high** vulnerabilities after fixes (moderate in transitive deps acceptable)
- Must pass: `npm run build` (tsc + vite build), `npm run test:all` (unit + a11y), `npm run test:a11y` (Chromium)
- Pin all `latest` tags to specific versions in package.json
- Commit after each batch with conventional commit messages
- Work in `frontend/` directory for all npm commands
- Preserve existing functionality — no feature changes

---

## File Structure

Only these files will be modified:
- `frontend/package.json` — dependency versions
- `frontend/package-lock.json` — auto-updated by npm
- `docs/audits/2026-12-16-frontend-npm-audit.md` — audit report (created at end)

---

## Task 0: Baseline & Setup

### Files
- Read: `frontend/package.json`
- Read: `frontend/package-lock.json`
- Create: `docs/audits/2026-12-16-frontend-npm-audit.md` (initial)

### Interfaces
- Produces: Baseline vulnerability counts, current package versions

- [ ] **Step 1: Capture baseline vulnerability report**

```bash
cd frontend
npm audit --json > ../docs/audits/2026-12-16-frontend-npm-audit-baseline.json
```

- [ ] **Step 2: Record baseline counts in audit report**

```markdown
# Frontend NPM Audit Report — 2026-12-16

## Baseline (Before Fixes)
- **Critical:** 7
- **High:** 17
- **Moderate:** 19
- **Total:** 43

## Baseline Direct Dependency Versions
| Package | Version |
|---------|---------|
| axios | ^1.6.5 |
| dompurify | ^3.1.6 |
| react-router-dom | ^6.21.1 |
| vite | ^7.3.1 |
| @storybook/* | ^10.4.6 |
| vitest | ^4.1.9 |
| @vitest/browser-playwright | ^4.1.9 |
| @vitest/coverage-v8 | ^4.1.9 |
| eslint | ^9.39.2 |
| @typescript-eslint/* | ^8.54.0/^8.64.0 |
| autoprefixer | ^10.4.16 |
| postcss | ^8.4.32 |
| tailwindcss | ^3.4.0 |
| babel-plugin-react-compiler | "latest" |
| eslint-plugin-react-compiler | "latest" |
```

- [ ] **Step 3: Commit baseline audit report**

```bash
git add docs/audits/2026-12-16-frontend-npm-audit.md
git commit -m "docs: add baseline npm audit report for 23.3.1"
```

---

## Task 1: Run `npm audit fix` (Non-Breaking Automated Fixes)

### Files
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

### Interfaces
- Consumes: Baseline from Task 0
- Produces: Updated lockfile with semver-compatible fixes

- [ ] **Step 1: Run npm audit fix**

```bash
cd frontend
npm audit fix
```

- [ ] **Step 2: Capture post-fix vulnerability report**

```bash
npm audit --json > ../docs/audits/2026-12-16-frontend-npm-audit-post-fix.json
```

- [ ] **Step 3: Verify build passes**

```bash
npm run build
```
Expected: PASS (TypeScript compiles, Vite builds)

- [ ] **Step 4: Verify tests pass**

```bash
npm run test:all
```
Expected: PASS (all unit + a11y tests)

- [ ] **Step 5: Commit automated fixes**

```bash
git add frontend/package.json frontend/package-lock.json
git commit -m "chore(frontend): apply npm audit fix for non-breaking updates"
```

---

## Task 2: Batch A — Security-Critical Direct Dependencies

### Files
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

### Interfaces
- Consumes: Post-fix state from Task 1
- Produces: Updated axios, dompurify, react-router-dom

- [ ] **Step 1: Update axios to ^1.7.9**

```bash
cd frontend
npm install axios@^1.7.9
```

- [ ] **Step 2: Update dompurify to ^3.2.2**

```bash
npm install dompurify@^3.2.2
```

- [ ] **Step 3: Update react-router-dom to ^6.28.0**

```bash
npm install react-router-dom@^6.28.0
```

- [ ] **Step 4: Verify build passes**

```bash
npm run build
```
Expected: PASS

- [ ] **Step 5: Verify tests pass**

```bash
npm run test:all
```
Expected: PASS

- [ ] **Step 6: Run a11y browser tests**

```bash
npm run test:a11y
```
Expected: PASS (0 violations in Chromium)

- [ ] **Step 7: Commit Batch A**

```bash
git add frontend/package.json frontend/package-lock.json
git commit -m "chore(frontend): update security-critical deps (axios, dompurify, react-router-dom) for 23.3.1"
```

---

## Task 3: Batch B — Build Tool Chain

### Files
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

### Interfaces
- Consumes: Batch A state from Task 2
- Produces: Updated vite, @vitejs/plugin-react

- [ ] **Step 1: Update vite to ^7.3.4**

```bash
cd frontend
npm install vite@^7.3.4
```

- [ ] **Step 2: Update @vitejs/plugin-react to ^4.3.4**

```bash
npm install @vitejs/plugin-react@^4.3.4
```

- [ ] **Step 3: Verify build passes**

```bash
npm run build
```
Expected: PASS

- [ ] **Step 4: Verify tests pass**

```bash
npm run test:all
```
Expected: PASS

- [ ] **Step 5: Run a11y browser tests**

```bash
npm run test:a11y
```
Expected: PASS

- [ ] **Step 6: Commit Batch B**

```bash
git add frontend/package.json frontend/package-lock.json
git commit -m "chore(frontend): update build tool chain (vite, @vitejs/plugin-react) for 23.3.1"
```

---

## Task 4: Batch C — Testing & Storybook

### Files
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

### Interfaces
- Consumes: Batch B state from Task 3
- Produces: Updated @storybook/*, vitest, @vitest/*

- [ ] **Step 1: Update all @storybook packages to ^10.6.2**

```bash
cd frontend
npm install @storybook/addon-a11y@^10.6.2 @storybook/addon-docs@^10.6.2 @storybook/addon-mcp@^0.7.0 @storybook/addon-vitest@^10.6.2 @storybook/react-vite@^10.6.2 storybook@^10.6.2
```

- [ ] **Step 2: Update vitest to ^4.1.11**

```bash
npm install vitest@^4.1.11
```

- [ ] **Step 3: Update @vitest/browser-playwright to ^4.1.11**

```bash
npm install @vitest/browser-playwright@^4.1.11
```

- [ ] **Step 4: Update @vitest/coverage-v8 to ^4.1.11**

```bash
npm install @vitest/coverage-v8@^4.1.11
```

- [ ] **Step 5: Verify build passes**

```bash
npm run build
```
Expected: PASS

- [ ] **Step 6: Verify tests pass**

```bash
npm run test:all
```
Expected: PASS

- [ ] **Step 7: Run a11y browser tests**

```bash
npm run test:a11y
```
Expected: PASS

- [ ] **Step 8: Test Storybook builds**

```bash
npm run build-storybook
```
Expected: PASS

- [ ] **Step 9: Commit Batch C**

```bash
git add frontend/package.json frontend/package-lock.json
git commit -m "chore(frontend): update testing & storybook deps for 23.3.1"
```

---

## Task 5: Batch D — Dev Tooling & Pinning

### Files
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`

### Interfaces
- Consumes: Batch C state from Task 4
- Produces: Updated ESLint, TypeScript ESLint, pinned compiler plugins

- [ ] **Step 1: Check latest @typescript-eslint versions and update**

```bash
cd frontend
npm info @typescript-eslint/eslint-plugin version
npm info @typescript-eslint/parser version
npm info @typescript-eslint/utils version
npm info @typescript-eslint/type-utils version
npm info @typescript-eslint/typescript-estree version
```

- [ ] **Step 2: Update @typescript-eslint packages to latest 8.x**

```bash
npm install @typescript-eslint/eslint-plugin@latest-8 @typescript-eslint/parser@latest-8 @typescript-eslint/utils@latest-8 @typescript-eslint/type-utils@latest-8 @typescript-eslint/typescript-estree@latest-8
```

- [ ] **Step 3: Check latest eslint version and update**

```bash
npm info eslint version
npm install eslint@latest-9
```

- [ ] **Step 4: Pin babel-plugin-react-compiler to specific version**

```bash
npm info babel-plugin-react-compiler version
# Note the version, then:
npm install babel-plugin-react-compiler@<exact-version>
```

- [ ] **Step 5: Pin eslint-plugin-react-compiler to specific version**

```bash
npm info eslint-plugin-react-compiler version
npm install eslint-plugin-react-compiler@<exact-version>
```

- [ ] **Step 6: Verify build passes**

```bash
npm run build
```
Expected: PASS

- [ ] **Step 7: Verify tests pass**

```bash
npm run test:all
```
Expected: PASS

- [ ] **Step 8: Run a11y browser tests**

```bash
npm run test:a11y
```
Expected: PASS

- [ ] **Step 9: Run lint to ensure ESLint config works**

```bash
npm run lint
```
Expected: PASS (0 errors, 0 warnings)

- [ ] **Step 10: Commit Batch D**

```bash
git add frontend/package.json frontend/package-lock.json
git commit -m "chore(frontend): update dev tooling & pin compiler plugins for 23.3.1"
```

---

## Task 6: Final Verification & Vulnerability Audit

### Files
- Read: `frontend/package.json`
- Read: `frontend/package-lock.json`
- Modify: `docs/audits/2026-12-16-frontend-npm-audit.md` (final)

### Interfaces
- Consumes: All previous tasks
- Produces: Final audit report with before/after comparison

- [ ] **Step 1: Run final npm audit**

```bash
cd frontend
npm audit --json > ../docs/audits/2026-12-16-frontend-npm-audit-final.json
```

- [ ] **Step 2: Record final vulnerability counts**

```bash
npm audit
```
Expected output: **0 critical, 0 high**, moderate only in transitive deps

- [ ] **Step 3: Run full test suite one more time**

```bash
npm run build && npm run test:all && npm run test:a11y && npm run lint
```
Expected: ALL PASS

- [ ] **Step 4: Check for unmaintained direct dependencies**

For each direct dependency in package.json, check:
```bash
npm info <package> time.modified
npm info <package> repository.url
# Check GitHub for: last commit date, open issues, maintainer activity
```

Document findings in audit report.

- [ ] **Step 5: Write final audit report**

```markdown
# Frontend NPM Audit Report — 2026-12-16 (Final)

## Summary
- **Baseline:** 7 critical, 17 high, 19 moderate (43 total)
- **Final:** 0 critical, 0 high, X moderate (transitive only)
- **All tests passing:** ✅

## Final Direct Dependency Versions
| Package | Before | After |
|---------|--------|-------|
| axios | ^1.6.5 | ^1.7.9 |
| dompurify | ^3.1.6 | ^3.2.2 |
| react-router-dom | ^6.21.1 | ^6.28.0 |
| vite | ^7.3.1 | ^7.3.4 |
| @storybook/* | ^10.4.6 | ^10.6.2 |
| vitest | ^4.1.9 | ^4.1.11 |
| @vitest/browser-playwright | ^4.1.9 | ^4.1.11 |
| @vitest/coverage-v8 | ^4.1.9 | ^4.1.11 |
| eslint | ^9.39.2 | ^9.x.x |
| @typescript-eslint/* | ^8.54.0/^8.64.0 | ^8.x.x |
| babel-plugin-react-compiler | "latest" | ^x.x.x |
| eslint-plugin-react-compiler | "latest" | ^x.x.x |

## Unmaintained Package Audit
| Package | Last Publish | Last Commit | Status | Migration Path |
|---------|-------------|-------------|--------|----------------|
| (list any found) | | | | |

## Commands Run
- `npm audit fix`
- Batch updates per plan
- `npm run build` (×4)
- `npm run test:all` (×4)
- `npm run test:a11y` (×4)
- `npm run lint`
- `npm run build-storybook`
```

- [ ] **Step 6: Commit final audit report**

```bash
git add docs/audits/2026-12-16-frontend-npm-audit.md
git commit -m "docs: final npm audit report for 23.3.1"
```

---

## Task 7: Final Commit & Push

### Files
- All modified files staged

### Interfaces
- Consumes: All previous tasks complete

- [ ] **Step 1: Verify all changes**

```bash
git status
git diff --stat
```

- [ ] **Step 2: Push to remote**

```bash
git push origin main
```

- [ ] **Step 3: Mark TODO 23.3.1 complete**

Update `docs/documents/TODO.md`:
```markdown
- [x] **23.3.1 — Frontend NPM Dependency Vulnerability & Maintenance Audit**: Run `npm audit` and check `frontend/package.json` for unmaintained packages.
```

- [ ] **Step 4: Commit TODO update**

```bash
git add docs/documents/TODO.md
git commit -m "chore(todo): mark 23.3.1 complete"
git push origin main
```

---

## Self-Review Checklist

- [ ] **Spec coverage**: Every requirement from the spec has a corresponding task
  - `npm audit fix` → Task 1
  - Direct dependency updates (4 batches) → Tasks 2-5
  - Verification after each batch → Steps 4-6 in Tasks 2-5
  - Unmaintained package audit → Task 6 Step 4
  - Pin `latest` tags → Task 5 Steps 4-5
  - Final audit report → Task 6 Step 5
  - Success criteria verification → Task 6 Step 3

- [ ] **No placeholders**: All steps have exact commands, expected outputs, and version targets

- [ ] **Type consistency**: Package names and version constraints match across tasks

- [ ] **Task independence**: Each task produces a working, testable state

- [ ] **Rollback documented**: Task 0 baseline + git commits after each batch enable rollback

---

## Execution Options

**Plan complete and saved to `docs/superpowers/plans/2026-12-16-frontend-npm-dependency-audit.md`. Two execution options:**

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration  
**REQUIRED SUB-SKILL:** Use superpowers:subagent-driven-development

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints  
**REQUIRED SUB-SKILL:** Use superpowers:executing-plans

**Which approach?**