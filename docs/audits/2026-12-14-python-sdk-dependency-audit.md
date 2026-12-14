# Python SDK Dependency Vulnerability & Deprecation Audit (23.2.1)

**Date:** 2026-12-14  
**Scope:** `sdk/python/pyproject.toml` (build, runtime, and `[dev]` optional dependencies)  
**Environment:** Python 3.13.12 (isolated `.tmp-sdk-audit-venv`), `pip-audit 2.10.1`

---

## 1. Executive Summary

- **`pip-audit` on latest resolved packages:** **0 known vulnerabilities** across all 15 resolved packages (`agentium-sdk` skipped as local editable package not on PyPI).
- **Lower-bound specifier risks:** `sdk/python/pyproject.toml` currently declares permissive lower bounds (`setuptools>=68.0`, unpinned `wheel`, `httpx>=0.25.0`, `pydantic>=2.0.0`, `pytest>=7.0`, `pytest-asyncio>=0.21`, `respx>=0.21`) that permit installation of older, CVE-affected or incompatible versions (`setuptools < 78.1.1`, `pytest < 9.0.3`, `httpx < 0.28.0` with `respx`).
- **Build & test deprecation warnings:**
  1. `setuptools` `BuildBackendWarning`: `project.license` as a TOML table (`{text = "AGPL-3.0"}`) is deprecated (unsupported after 2027-02-18); use SPDX string `"AGPL-3.0-only"` (requires `setuptools>=77.0.0`).
  2. `setuptools` `BuildBackendWarning`: `License :: OSI Approved :: GNU Affero General Public License v3` classifier is deprecated in favor of SPDX `project.license`.
  3. `pytest-asyncio` `PytestDeprecationWarning`: `asyncio_default_fixture_loop_scope` is unset in `[tool.pytest.ini_options]`.
  4. *(Code-level note, outside `pyproject.toml`)* `sdk/python/agentium_sdk/models.py` emits 8 `PydanticDeprecatedSince20` warnings for class-based `class Config:` instead of `model_config = ConfigDict(...)`.

---

## 2. Resolved Dependency Inventory & Audit

| Package | Category | Previous Specifier | Resolved Version | `pip-audit` Status | Recommended Floor |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `setuptools` | Build | `>=68.0` | build-env latest | Clean (latest) | `>=78.1.1` (fixes CVE-2025-47273 & supports PEP 639) |
| `wheel` | Build | *(unpinned)* | build-env latest | Clean (latest) | `>=0.45.1` |
| `httpx` | Runtime | `>=0.25.0` | `0.29.0` | Clean | `>=0.28.0` |
| `pydantic` | Runtime | `>=2.0.0` | `2.14.4` | Clean | `>=2.10.0` |
| `pytest` | Dev | `>=7.0` | `9.2.0` | Clean | `>=9.0.3` (aligned with 23.1.2) |
| `pytest-asyncio` | Dev | `>=0.21` | `1.5.0` | Clean | `>=0.24.0` |
| `respx` | Dev | `>=0.21` | `0.23.1` | Clean | `>=0.22.0` |
| `httpcore` | Transitive (`httpx`) | — | `1.0.9` | Clean | — |
| `h11` | Transitive (`httpcore`) | — | `0.16.0` | Clean | — |
| `anyio` | Transitive (`httpx`) | — | `4.16.0` | Clean | — |
| `pydantic-core` | Transitive (`pydantic`) | — | `2.50.5` | Clean | — |
| `annotated-types` | Transitive (`pydantic`) | — | `0.8.0` | Clean | — |
| `typing-extensions` | Transitive (`pydantic`) | — | `4.16.0` | Clean | — |
| `typing-inspection` | Transitive (`pydantic`) | — | `0.4.5` | Clean | — |
| `pluggy` | Transitive (`pytest`) | — | `1.7.0` | Clean | — |
| `iniconfig` | Transitive (`pytest`) | — | `2.3.1` | Clean | — |

---

## 3. Remediation Applied

Updated `sdk/python/pyproject.toml`:
1. Bumped `[build-system].requires` to `["setuptools>=78.1.1", "wheel>=0.45.1"]`.
2. Replaced deprecated `license = {text = "AGPL-3.0"}` and license classifier with SPDX `license = "AGPL-3.0-only"`.
3. Added `"Programming Language :: Python :: 3.13"` to `classifiers`.
4. Bumped runtime floors to `httpx>=0.28.0` and `pydantic>=2.10.0`.
5. Bumped `[project.optional-dependencies].dev` floors to `pytest>=9.0.3`, `pytest-asyncio>=0.24.0`, and `respx>=0.22.0`.
6. Added `asyncio_default_fixture_loop_scope = "function"` to `[tool.pytest.ini_options]`.
