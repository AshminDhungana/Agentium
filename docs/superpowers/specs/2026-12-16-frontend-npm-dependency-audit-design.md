# Frontend NPM Dependency Vulnerability & Maintenance Audit

**Date**: 2026-12-16  
**Task**: 23.3.1 — Frontend NPM Dependency Vulnerability & Maintenance Audit  
**Status**: Design Approved  
**Approach**: Conservative (minimize breaking changes)

---

## Problem Statement

The `frontend/package.json` has **43 vulnerabilities** (7 critical, 17 high, 19 moderate) per `npm audit`. Additionally, several direct dependencies may be unmaintained or outdated. This task addresses both vulnerability remediation and maintenance audit as specified in TODO.md §23.3.

---

## Current State (from `npm audit`)

### Critical (7)
- `@storybook/addon-vitest` 10.0.0–10.6.1 — Code injection in Storybook preview
- `@vitest/browser` 2.1.0-beta.1–4.1.10 — Browser mode file-access bypass
- `@vitest/browser-playwright` ≤4.1.10 — Depends on vulnerable `@vitest/browser`
- `vitest` 2.1.0-beta.1–4.1.10 — Depends on vulnerable chain
- `@vitest/coverage-v8` 2.1.0-beta.1–4.1.10 — Depends on vulnerable chain
- `cross-spawn` 7.0.0–7.1.0 — Command injection on Windows
- `storybook` 10.0.0–10.6.1 — Code injection in dev server

### High (17)
- `axios` 1.0.0–1.19.0 — 9 prototype pollution / ReDoS / SSRF issues
- `dompurify` ≤3.4.18 — 18 XSS / prototype pollution bypasses
- `react-router` 6.0.0–7.18.2 — Open redirect / constructor injection / ReDoS
- `vite` 7.0.0–7.3.6 — 5 Windows command execution / path traversal issues
- `ws` 8.0.0–8.22.2 — Memory exhaustion via unbounded pongs
- `zod` <4.6.6 — Memory exhaustion on oversized collections
- `socket.io-parser` 4.0.0–4.2.6 — Zero-attachment memory exhaustion
- `source-map-js` 1.0.0–1.2.1 — Event-loop DoS via indexed offsets
- `follow-redirects` 1.16.0–1.16.1 — Credential header bypass
- `postcss` ≤8.5.22 — Path traversal via sourceMappingURL
- `js-yaml` 4.0.0–4.3.1 — Quadratic CPU in !!omap resolution
- `nanoid` ≤3.3.17 — Infinite loop on negative/zero size
- `react-router-dom` 6.0.0-alpha.0–7.17.0 — Depends on vulnerable `react-router`
- `engine.io-client` — Depends on vulnerable `ws`
- `monaco-editor` — Depends on vulnerable `dompurify`
- `eslint-plugin-react-compiler` — Depends on vulnerable `zod`
- `zod-validation-error` — Depends on vulnerable `zod`

### Moderate (19)
- Various transitive: `brace-expansion`, `browserslist`, `minimatch`, `semver`, `glob`, `fflate`, `postcss-selector-parser`, `baseline-browser-mapping`, `valibot`, `@humanfs/node`, `@vitest/mocker`

---

## Direct Dependencies Requiring Updates

| Package | Current | Target | Vulnerability Count |
|---------|---------|--------|---------------------|
| `axios` | ^1.6.5 | ^1.7.9 | 9 high |
| `dompurify` | ^3.1.6 | ^3.2.2 | 18 high |
| `react-router-dom` | ^6.21.1 | ^6.28.0 | 4 high (via react-router) |
| `vite` | ^7.3.1 | ^7.3.4 | 5 high |
| `@storybook/addon-vitest` | ^10.4.6 | ^10.6.2 | 1 critical |
| `@storybook/addon-a11y` | ^10.4.6 | ^10.6.2 | — |
| `@storybook/addon-docs` | ^10.4.6 | ^10.6.2 | — |
| `@storybook/addon-mcp` | ^0.6.0 | ^0.7.0 | — (valibot dep) |
| `@storybook/addon-vitest` | ^10.4.6 | ^10.6.2 | 1 critical |
| `@storybook/react-vite` | ^10.4.6 | ^10.6.2 | — |
| `storybook` | ^10.4.6 | ^10.6.2 | 1 critical |
| `@vitest/browser-playwright` | ^4.1.9 | ^4.1.11 | 1 critical (via vitest) |
| `vitest` | ^4.1.9 | ^4.1.11 | 1 critical |
| `@vitest/coverage-v8` | ^4.1.9 | ^4.1.11 | 1 critical |

---

## DevDependencies to Review for Maintenance Status

| Package | Current | Latest | Maintenance Status |
|---------|---------|--------|-------------------|
| `autoprefixer` | ^10.4.16 | ^10.4.20 | Active |
| `postcss` | ^8.4.32 | ^8.5.3 | Active |
| `tailwindcss` | ^3.4.0 | ^3.4.17 | Active (v4 exists but v3 LTS) |
| `@typescript-eslint/*` | ^8.54.0/^8.64.0 | ^8.24.0 | Active |
| `eslint` | ^9.39.2 | ^9.20.0 | Active |
| `babel-plugin-react-compiler` | "latest" | — | **Pin to specific version** |
| `eslint-plugin-react-compiler` | "latest" | — | **Pin to specific version** |
| `playwright` | ^1.61.1 | ^1.52.0 | Active |
| `@vitest/browser-playwright` | ^4.1.9 | ^4.1.11 | Active |

---

## Conservative Update Strategy

### Phase 1: Automated Non-Breaking Fixes
```bash
npm audit fix
```
- Applies only semver-compatible updates
- Captures baseline changes

### Phase 2: Direct Dependency Updates (Batched)

**Batch A — Security-Critical Direct Deps**
- `axios` → ^1.7.9
- `dompurify` → ^3.2.2
- `react-router-dom` → ^6.28.0

**Batch B — Build Tool Chain**
- `vite` → ^7.3.4
- `@vitejs/plugin-react` → ^4.3.4

**Batch C — Testing & Storybook**
- `@storybook/*` → ^10.6.2
- `vitest` → ^4.1.11
- `@vitest/browser-playwright` → ^4.1.11
- `@vitest/coverage-v8` → ^4.1.11

**Batch D — Dev Tooling**
- `@typescript-eslint/*` → latest 8.x
- `eslint` → latest 9.x
- Pin `babel-plugin-react-compiler` and `eslint-plugin-react-compiler` to specific versions

### Phase 3: Verification After Each Batch
```bash
npm run build          # TypeScript + Vite production build
npm run test:all       # Unit + a11y test suites
npm run test:a11y      # Browser a11y tests (Chromium)
```

### Phase 4: Unmaintained Package Audit
Check each direct dependency for:
- Last publish date > 18 months ago
- No commits to main branch in > 12 months
- Open issues/PRs with no maintainer response
- Explicit deprecation notice

Document any findings with migration path recommendations.

---

## Success Criteria

- [ ] `npm audit` reports **0 critical** and **0 high** vulnerabilities
- [ ] Moderate vulnerabilities only in transitive dependencies (acceptable)
- [ ] `npm run build` passes without errors
- [ ] `npm run test:all` passes (all unit + a11y tests)
- [ ] `npm run test:a11y` passes in real Chromium
- [ ] No unmaintained direct dependencies without documented migration path
- [ ] All `latest` tags pinned to specific versions in package.json

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Breaking API changes in axios 1.7.x | Test all API calls; axios 1.7 is semver-minor |
| dompurify 3.2 API changes | Review changelog; update sanitization calls if needed |
| react-router 6.28 changes | Check for deprecated APIs; 6.x is stable |
| Storybook 10.6 config changes | Verify `.storybook/main.ts` compatibility |
| Vitest 4.1.11 config changes | Check `vitest.config.ts` for breaking changes |
| ESLint 9.x flat config | Already on flat config; verify plugin compatibility |

---

## Rollback Plan

If any batch causes unrecoverable breakage:
1. `git checkout package.json package-lock.json`
2. `npm ci`
3. Document the specific failure for targeted fix
4. Escalate to aggressive approach for that specific package only

---

## Deliverables

1. Updated `frontend/package.json` and `package-lock.json`
2. Updated `frontend/package-lock.json` committed
3. Audit report: `docs/audits/2026-12-16-frontend-npm-audit.md` with:
   - Before/after vulnerability counts
   - Package update summary
   - Unmaintained package findings
   - Test results
4. Commit with message: `chore(frontend): fix npm vulnerabilities and audit dependencies (23.3.1)`