"""Unit tests for UnifiedReportGenerator (Phase 21.5.2)."""

import os
import tempfile
import pytest
from backend.tests.load.orchestrator import LoadTestOrchestrator
from backend.tests.load.report import UnifiedReportGenerator


def test_unified_report_generator_quick_mode_pass():
    """Verify quick mode evaluates pass criteria when all thresholds are met."""
    generator = UnifiedReportGenerator(mode="quick")
    locust_stats = {
        "total_rps": 800.0,
        "p95_ms": 250.0,
        "error_rate": 0.002,
        "celery_tasks_per_hr": 1600.0,
        "ws_error_rate": 0.001,
        "ws_ping_p95_ms": 30.0,
    }
    sampler_summary = {
        "pool_peak_utilization_pct": 60.0,
        "memory_leak_detected": False,
        "growth_rate_mb_per_min": 5.0,
        "rss_peak_mb": 150.0,
    }

    report = generator.generate(locust_stats=locust_stats, sampler_summary=sampler_summary)

    assert report["overall_pass"] is True
    assert report["components"]["api"]["passed"] is True
    assert report["components"]["db_pool"]["passed"] is True
    assert report["components"]["celery"]["passed"] is True
    assert report["components"]["websocket"]["passed"] is True
    assert report["components"]["memory"]["passed"] is True


def test_unified_report_generator_full_mode_fail():
    """Verify full mode fails if API RPS falls below 2x target (1,000 RPS)."""
    generator = UnifiedReportGenerator(mode="full")
    locust_stats = {
        "total_rps": 850.0,  # Below 1,000 RPS target for full mode
        "p95_ms": 250.0,
        "error_rate": 0.0,
        "celery_tasks_per_hr": 2200.0,
        "ws_error_rate": 0.0,
        "ws_ping_p95_ms": 40.0,
    }
    sampler_summary = {
        "pool_peak_utilization_pct": 70.0,
        "memory_leak_detected": False,
        "growth_rate_mb_per_min": 10.0,
    }

    report = generator.generate(locust_stats=locust_stats, sampler_summary=sampler_summary)
    assert report["overall_pass"] is False
    assert report["components"]["api"]["passed"] is False
    assert report["components"]["celery"]["passed"] is True


def test_unified_report_html_and_json_rendering():
    """Verify HTML and JSON export works and creates readable files."""
    generator = UnifiedReportGenerator(mode="quick")
    report = generator.generate()

    with tempfile.TemporaryDirectory() as tmp_dir:
        html_path = os.path.join(tmp_dir, "report.html")
        json_path = os.path.join(tmp_dir, "report.json")

        generator.render_html(report, html_path)
        generator.save_json(report, json_path)

        assert os.path.exists(html_path)
        assert os.path.exists(json_path)

        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "Agentium 2× Peak Load & Stress Test Report" in content
            assert "metricsChart" in content


def test_orchestrator_scales_targets_for_user_override():
    """Verify --users override below mode default scales target_rps proportionally."""
    orch = LoadTestOrchestrator(mode="quick", users_override=150, duration_override=60)
    assert orch.cfg["users"] == 150
    assert orch.cfg["target_rps"] == 300.0
    assert orch.report_gen.min_api_rps == 300.0


def test_orchestrator_parse_locust_csv():
    """Verify _parse_locust_csv extracts aggregated API and WebSocket metrics."""
    csv_content = (
        "Type,Name,Request Count,Failure Count,Median Response Time,Average Response Time,"
        "Min Response Time,Max Response Time,Average Content Size,Requests/s,Failures/s,"
        "50%,66%,75%,80%,90%,95%,98%,99%,99.9%,99.99%,100%\n"
        "GET,/api/v1/agents,1000,5,10,12,2,50,100,100.0,0.5,10,12,15,18,22,30,40,45,50,50,50\n"
        "WebSocket,ws:heartbeat,200,2,8,9,2,30,20,20.0,0.2,8,9,10,12,15,22,25,28,30,30,30\n"
        ",Aggregated,1200,7,10,11,2,50,85,614.7,0.7,10,12,15,18,22,120,150,180,200,200,200\n"
    )
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path = os.path.join(tmp_dir, "locust_stats.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write(csv_content)

        parsed = LoadTestOrchestrator._parse_locust_csv(csv_path)
        assert parsed is not None
        assert parsed["total_rps"] == 614.7
        assert parsed["p95_ms"] == 120.0
        assert parsed["error_rate"] == round(7 / 1200, 4)
        assert parsed["ws_error_rate"] == round(2 / 200, 4)
        assert parsed["ws_ping_p95_ms"] == 22.0

