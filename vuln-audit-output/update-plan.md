# Vulnerability Update Plan

**Generated:** 2026-12-13T14:15:26.759586+00:00

## Priority Guidelines

1. **Critical/High (prod)** — Update immediately, run full test suite
2. **Critical/High (dev)** — Update before next CI run
3. **Medium (prod)** — Schedule within sprint, test thoroughly
4. **Medium (dev)** — Update at convenience
5. **Low** — Update during routine maintenance

## ⚪ Routine Maintenance (Low Severity)

- **chromadb** 1.5.1 → **No fix available** (PYSEC-2026-311) [prod]
- **chromadb** 1.5.1 → **No fix available** (PYSEC-2026-3814) [prod]
- **chromadb** 1.5.1 → **No fix available** (PYSEC-2026-3815) [prod]
- **chromadb** 1.5.1 → **No fix available** (PYSEC-2026-3813) [prod]
- **ecdsa** 0.19.2 → **No fix available** (PYSEC-2026-1325) [prod]
- **orjson** 3.11.6 → **No fix available** (PYSEC-2026-4405) [prod]
- **orjson** 3.11.6 → **No fix available** (PYSEC-2026-4403) [prod]
- **orjson** 3.11.6 → **No fix available** (PYSEC-2026-4406) [prod]
- **python-jose** 3.5.0 → **No fix available** (PYSEC-2026-4298) [prod]
- **starlette** 0.52.1 → **1.0.1** (PYSEC-2026-161) [prod]
- **starlette** 0.52.1 → **1.3.1** (PYSEC-2026-249) [prod]
- **starlette** 0.52.1 → **1.3.0** (PYSEC-2026-248) [prod]
- **starlette** 0.52.1 → **1.1.0** (PYSEC-2026-2281) [prod]
- **starlette** 0.52.1 → **1.1.0** (PYSEC-2026-2280) [prod]

---

## Next Steps

1. Review each package update for breaking changes (check changelogs)
2. Update `requirements.txt` or `requirements-dev.txt` with pinned secure versions
3. Run `pip install -r backend/requirements.txt` and `pip install -r backend/requirements-dev.txt`
4. Execute full test suite: `pytest backend/tests`
5. Re-run vulnerability audit to confirm fixes
6. Commit updated requirements files