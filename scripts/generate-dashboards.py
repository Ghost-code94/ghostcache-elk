#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "templates"
GRAFANA_DIR = ROOT / "grafana" / "dashboards"
KIBANA_FILE = ROOT / "kibana" / "ghostcache-dashboards.ndjson"
PROM_RULES_FILE = ROOT / "prometheus-rules.yml"

PROM_DS = {"type": "prometheus", "uid": "prometheus"}


def base_dashboard(title, uid, tags=None):
    return {
        "annotations": {"list": [{"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"}, "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)", "name": "Annotations & Alerts", "type": "dashboard"}]},
        "editable": True,
        "fiscalYearStartMonth": 0,
        "graphTooltip": 1,
        "id": None,
        "links": [],
        "liveNow": False,
        "panels": [],
        "refresh": "10s",
        "schemaVersion": 39,
        "tags": tags or ["ghostcache", "elk", "observability"],
        "templating": {"list": []},
        "time": {"from": "now-1h", "to": "now"},
        "timepicker": {},
        "timezone": "browser",
        "title": title,
        "uid": uid,
        "version": 1,
        "weekStart": "",
    }


def grid(x, y, w, h):
    return {"x": x, "y": y, "w": w, "h": h}


def thresholds(steps):
    return {"mode": "absolute", "steps": steps}


def prom_target(expr, ref="A", legend=None, instant=False, fmt="time_series"):
    target = {"datasource": PROM_DS, "editorMode": "code", "expr": expr, "instant": instant, "range": not instant, "refId": ref}
    if legend:
        target["legendFormat"] = legend
    if fmt:
        target["format"] = fmt
    return target


def stat_panel(pid, title, expr, pos, unit="short", decimals=2, color_mode="background", thresholds_steps=None, description=None):
    return {
        "id": pid,
        "title": title,
        "type": "stat",
        "datasource": PROM_DS,
        "description": description or "",
        "gridPos": pos,
        "fieldConfig": {"defaults": {"unit": unit, "decimals": decimals, "thresholds": thresholds(thresholds_steps or [{"color": "green", "value": None}])}, "overrides": []},
        "options": {"colorMode": color_mode, "graphMode": "area", "justifyMode": "auto", "orientation": "auto", "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "textMode": "auto", "wideLayout": True},
        "targets": [prom_target(expr)],
    }


def timeseries_panel(pid, title, exprs, pos, unit="short", legend_mode="list", description=None):
    if isinstance(exprs, str):
        exprs = [(exprs, None)]
    targets = []
    for i, item in enumerate(exprs):
        expr, legend = item if isinstance(item, tuple) else (item, None)
        targets.append(prom_target(expr, chr(ord("A") + i), legend))
    return {
        "id": pid,
        "title": title,
        "type": "timeseries",
        "datasource": PROM_DS,
        "description": description or "",
        "gridPos": pos,
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
        "options": {"legend": {"displayMode": legend_mode, "placement": "bottom", "showLegend": True}, "tooltip": {"mode": "multi", "sort": "desc"}},
        "targets": targets,
    }


def table_panel(pid, title, expr, pos, description=None):
    return {
        "id": pid,
        "title": title,
        "type": "table",
        "datasource": PROM_DS,
        "description": description or "",
        "gridPos": pos,
        "fieldConfig": {"defaults": {"unit": "short"}, "overrides": []},
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False, "reducer": ["sum"], "countRows": False}},
        "targets": [prom_target(expr, instant=True, fmt="table")],
    }


def write_dashboard(name, dashboard):
    GRAFANA_DIR.mkdir(parents=True, exist_ok=True)
    (GRAFANA_DIR / name).write_text(json.dumps(dashboard, indent=2) + "\n")


def build_grafana_dashboards():
    req_count = 'ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}'
    req_sum = 'ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}'
    req_bucket = 'ktor_http_server_requests_seconds_bucket{job="ghostcache-api",route!="/metrics"}'
    err_ratio = f'sum(rate(ktor_http_server_requests_seconds_count{{job="ghostcache-api",status=~"5.."}}[5m])) / clamp_min(sum(rate({req_count}[5m])), 1)'

    d = base_dashboard("Ghostcache API Golden Signals", "ghostcache-api-golden-signals")
    d["panels"] = [
        stat_panel(1, "API Up", 'up{job="ghostcache-api"}', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(2, "Request Rate", f"sum(rate({req_count}[1m]))", grid(4, 0, 5, 4), unit="reqps"),
        stat_panel(3, "5xx Error Ratio", err_ratio, grid(9, 0, 5, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.01}, {"color": "red", "value": 0.05}]),
        stat_panel(4, "Average Latency", f"sum(rate({req_sum}[5m])) / clamp_min(sum(rate({req_count}[5m])), 0.000001)", grid(14, 0, 5, 4), unit="s"),
        stat_panel(5, "Uptime", 'process_uptime_seconds{job="ghostcache-api"}', grid(19, 0, 5, 4), unit="s"),
        timeseries_panel(6, "Request Rate by Status", 'sum by (status) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(7, "Latency", [(f"sum(rate({req_sum}[5m])) / clamp_min(sum(rate({req_count}[5m])), 0.000001)", "avg"), (f"histogram_quantile(0.95, sum by (le) (rate({req_bucket}[5m])))", "p95"), (f"histogram_quantile(0.99, sum by (le) (rate({req_bucket}[5m])))", "p99")], grid(12, 4, 12, 8), unit="s", description="p95/p99 require Ktor histogram buckets; avg works with default timer count/sum."),
        timeseries_panel(8, "Route Request Rate", 'topk(12, sum by (route, method) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1m])))', grid(0, 12, 12, 8), unit="reqps"),
        timeseries_panel(9, "Route Average Latency", 'topk(12, sum by (route, method) (rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[5m])) / clamp_min(sum by (route, method) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 0.000001))', grid(12, 12, 12, 8), unit="s"),
    ]
    write_dashboard("ghostcache-api-golden-signals.json", d)

    d = base_dashboard("Ghostcache Route Performance", "ghostcache-route-performance")
    d["panels"] = [
        table_panel(1, "Busiest Routes", 'topk(20, sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])))', grid(0, 0, 12, 8)),
        table_panel(2, "Slowest Routes by Average Latency", 'topk(20, sum by (method, route) (rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[5m])) / clamp_min(sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 0.000001))', grid(12, 0, 12, 8)),
        timeseries_panel(3, "4xx by Route", 'topk(12, sum by (route, status) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"4.."}[5m])))', grid(0, 8, 12, 8), unit="reqps"),
        timeseries_panel(4, "5xx by Route", 'topk(12, sum by (route, status) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])))', grid(12, 8, 12, 8), unit="reqps"),
        table_panel(5, "Route Error Ratio", 'topk(20, sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])) / clamp_min(sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 1))', grid(0, 16, 12, 8)),
        table_panel(6, "Status Codes by Route", 'topk(40, sum by (method, route, status) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])))', grid(12, 16, 12, 8)),
    ]
    write_dashboard("ghostcache-route-performance.json", d)

    d = base_dashboard("Ghostcache JVM Runtime", "ghostcache-jvm-runtime")
    d["panels"] = [
        stat_panel(1, "Heap Used", 'sum(jvm_memory_used_bytes{job="ghostcache-api",area="heap"}) / clamp_min(sum(jvm_memory_max_bytes{job="ghostcache-api",area="heap"}), 1)', grid(0, 0, 6, 4), unit="percentunit", thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.75}, {"color": "red", "value": 0.9}]),
        stat_panel(2, "Live Threads", 'jvm_threads_live_threads{job="ghostcache-api"}', grid(6, 0, 6, 4), unit="short", decimals=0),
        stat_panel(3, "Process CPU", 'process_cpu_usage{job="ghostcache-api"}', grid(12, 0, 6, 4), unit="percentunit"),
        stat_panel(4, "System CPU", 'system_cpu_usage{job="ghostcache-api"}', grid(18, 0, 6, 4), unit="percentunit"),
        timeseries_panel(5, "Memory Pools", 'jvm_memory_used_bytes{job="ghostcache-api"}', grid(0, 4, 12, 8), unit="bytes"),
        timeseries_panel(6, "GC Pause Time", 'sum by (action, cause) (rate(jvm_gc_pause_seconds_sum{job="ghostcache-api"}[5m]))', grid(12, 4, 12, 8), unit="s"),
        timeseries_panel(7, "Threads", [('jvm_threads_live_threads{job="ghostcache-api"}', "live"), ('jvm_threads_daemon_threads{job="ghostcache-api"}', "daemon"), ('jvm_threads_peak_threads{job="ghostcache-api"}', "peak")], grid(0, 12, 12, 8)),
        timeseries_panel(8, "Class Loading", [('jvm_classes_loaded_classes{job="ghostcache-api"}', "loaded"), ('rate(jvm_classes_unloaded_classes_total{job="ghostcache-api"}[5m])', "unloaded/s")], grid(12, 12, 12, 8)),
    ]
    write_dashboard("ghostcache-jvm-runtime.json", d)

    d = base_dashboard("Ghostcache SLO and Error Budget", "ghostcache-slo-error-budget")
    avail5 = '1 - (sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 1))'
    avail1h = '1 - (sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[1h])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1h])), 1))'
    burn5 = '(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 1)) / 0.001'
    burn1h = '(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[1h])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1h])), 1)) / 0.001'
    d["panels"] = [
        stat_panel(1, "Availability 5m", avail5, grid(0, 0, 6, 4), unit="percentunit", thresholds_steps=[{"color": "red", "value": None}, {"color": "yellow", "value": 0.99}, {"color": "green", "value": 0.999}]),
        stat_panel(2, "Availability 1h", avail1h, grid(6, 0, 6, 4), unit="percentunit"),
        stat_panel(3, "99.9% Burn Rate 5m", burn5, grid(12, 0, 6, 4), unit="short", thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 2}, {"color": "red", "value": 14}]),
        stat_panel(4, "Latency Target Miss", 'sum(rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[5m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 0.000001) > bool 1', grid(18, 0, 6, 4), unit="none", decimals=0, thresholds_steps=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
        timeseries_panel(5, "Error Budget Burn", [(burn5, "5m"), (burn1h, "1h")], grid(0, 4, 12, 8)),
        timeseries_panel(6, "Availability", [(avail5, "5m"), (avail1h, "1h")], grid(12, 4, 12, 8), unit="percentunit"),
        table_panel(7, "Routes Consuming Error Budget", 'topk(20, sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])) / clamp_min(sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 1))', grid(0, 12, 24, 8)),
    ]
    write_dashboard("ghostcache-slo-error-budget.json", d)

    frontend_job = 'job="ghostcache-frontend"'
    frontend_count = f'frontend_http_requests_total{{{frontend_job}}}'
    frontend_error_ratio = f'sum(rate(frontend_http_requests_total{{{frontend_job},outcome="error"}}[5m])) / clamp_min(sum(rate({frontend_count}[5m])), 1)'
    frontend_latency = f'sum(rate(frontend_http_request_duration_seconds_sum{{{frontend_job}}}[5m])) / clamp_min(sum(rate(frontend_http_request_duration_seconds_count{{{frontend_job}}}[5m])), 0.000001)'
    d = base_dashboard("Ghostcache Frontend Browser Signals", "ghostcache-frontend-browser-signals", tags=["ghostcache", "elk", "frontend", "browser"])
    d["panels"] = [
        stat_panel(1, "Frontend Telemetry Up", 'up{job="ghostcache-frontend"}', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(2, "Page Views", 'sum(rate(frontend_page_views_total{job="ghostcache-frontend"}[5m]))', grid(4, 0, 5, 4), unit="ops"),
        stat_panel(3, "Fetch Error Ratio", frontend_error_ratio, grid(9, 0, 5, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.02}, {"color": "red", "value": 0.05}]),
        stat_panel(4, "Average Fetch Latency", frontend_latency, grid(14, 0, 5, 4), unit="s"),
        stat_panel(5, "Browser Errors", 'sum(rate(frontend_browser_errors_total{job="ghostcache-frontend"}[5m]))', grid(19, 0, 5, 4), unit="eps", thresholds_steps=[{"color": "green", "value": None}, {"color": "red", "value": 0.1}]),
        timeseries_panel(6, "Fetch Requests by Status Class", 'sum by (status_class) (rate(frontend_http_requests_total{job="ghostcache-frontend"}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(7, "Fetch Latency", [(frontend_latency, "avg"), ('histogram_quantile(0.95, sum by (le) (rate(frontend_http_request_duration_seconds_bucket{job="ghostcache-frontend"}[5m])))', "p95")], grid(12, 4, 12, 8), unit="s"),
        timeseries_panel(8, "Page Views by Path", 'topk(15, sum by (path) (rate(frontend_page_views_total{job="ghostcache-frontend"}[5m])))', grid(0, 12, 12, 8), unit="ops"),
        timeseries_panel(9, "Web Vitals Latest Values", 'frontend_web_vital_value{job="ghostcache-frontend"}', grid(12, 12, 12, 8), unit="short"),
        timeseries_panel(10, "Browser Errors and Console Events", [('sum(rate(frontend_browser_errors_total{job="ghostcache-frontend"}[5m]))', "errors"), ('sum by (level) (rate(frontend_console_events_total{job="ghostcache-frontend"}[5m]))', "console {{level}}")], grid(0, 20, 12, 8), unit="eps"),
        table_panel(11, "Top Fetch Paths", 'topk(20, sum by (method, path, status_class, outcome) (rate(frontend_http_requests_total{job="ghostcache-frontend"}[5m])))', grid(12, 20, 12, 8)),
        table_panel(12, "Web Vital Snapshot", 'frontend_web_vital_value{job="ghostcache-frontend"}', grid(0, 28, 24, 8)),
    ]
    write_dashboard("ghostcache-frontend-browser-signals.json", d)

    media_jobs = 'job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"'
    media_count = f'media_service_http_requests_total{{{media_jobs}}}'
    media_duration_sum = f'media_service_http_request_duration_seconds_sum{{{media_jobs}}}'
    media_duration_count = f'media_service_http_request_duration_seconds_count{{{media_jobs}}}'
    media_error_ratio = f'sum(rate(media_service_http_requests_total{{{media_jobs},outcome="error"}}[5m])) / clamp_min(sum(rate({media_count}[5m])), 1)'
    media_latency = f'sum(rate({media_duration_sum}[5m])) / clamp_min(sum(rate({media_duration_count}[5m])), 0.000001)'
    media_processing_latency = f'sum(rate(media_service_processing_duration_seconds_sum{{{media_jobs}}}[5m])) / clamp_min(sum(rate(media_service_processing_duration_seconds_count{{{media_jobs}}}[5m])), 0.000001)'
    d = base_dashboard("Ghostcache Media Services Signals", "ghostcache-media-services-signals", tags=["ghostcache", "elk", "media", "processors", "transcoders"])
    d["panels"] = [
        stat_panel(1, "Media Services Up", f'sum(up{{{media_jobs}}})', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "yellow", "value": 3}, {"color": "green", "value": 4}]),
        stat_panel(2, "HTTP Request Rate", f'sum(rate({media_count}[1m]))', grid(4, 0, 5, 4), unit="reqps"),
        stat_panel(3, "5xx Error Ratio", media_error_ratio, grid(9, 0, 5, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.01}, {"color": "red", "value": 0.05}]),
        stat_panel(4, "Average HTTP Latency", media_latency, grid(14, 0, 5, 4), unit="s"),
        stat_panel(5, "Average Processing Time", media_processing_latency, grid(19, 0, 5, 4), unit="s"),
        timeseries_panel(6, "Request Rate by Service", f'sum by (job) (rate({media_count}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(7, "Request Rate by Status Class", f'sum by (job, status_class) (rate({media_count}[1m]))', grid(12, 4, 12, 8), unit="reqps"),
        timeseries_panel(8, "HTTP Latency by Service", f'sum by (job) (rate({media_duration_sum}[5m])) / clamp_min(sum by (job) (rate({media_duration_count}[5m])), 0.000001)', grid(0, 12, 12, 8), unit="s"),
        timeseries_panel(9, "HTTP p95 Latency by Service", f'histogram_quantile(0.95, sum by (job, le) (rate(media_service_http_request_duration_seconds_bucket{{{media_jobs}}}[5m])))', grid(12, 12, 12, 8), unit="s"),
        timeseries_panel(10, "Processing Duration by Operation", f'sum by (job, operation) (rate(media_service_processing_duration_seconds_sum{{{media_jobs}}}[5m])) / clamp_min(sum by (job, operation) (rate(media_service_processing_duration_seconds_count{{{media_jobs}}}[5m])), 0.000001)', grid(0, 20, 12, 8), unit="s"),
        timeseries_panel(11, "Processing Errors", f'sum by (job, operation) (rate(media_service_processing_requests_total{{{media_jobs},outcome="error"}}[5m]))', grid(12, 20, 12, 8), unit="ops"),
        table_panel(12, "Top Media HTTP Routes", f'topk(30, sum by (job, method, path, status, outcome) (rate({media_count}[5m])))', grid(0, 28, 12, 8)),
        table_panel(13, "Processing Operations", f'topk(30, sum by (job, operation, outcome) (rate(media_service_processing_requests_total{{{media_jobs}}}[5m])))', grid(12, 28, 12, 8)),
        timeseries_panel(14, "Response Body Bytes", f'sum by (job, path) (rate(media_service_http_response_body_bytes_sum{{{media_jobs}}}[5m]))', grid(0, 36, 12, 8), unit="Bps"),
        timeseries_panel(15, "Process Uptime", f'media_service_process_uptime_seconds{{{media_jobs}}}', grid(12, 36, 12, 8), unit="s"),
    ]
    write_dashboard("ghostcache-media-services-signals.json", d)


    codex_job = 'job="ghostcache-openai-codex"'
    codex_count = f'codex_gateway_http_requests_total{{{codex_job},path!="/metrics"}}'
    codex_sum = f'codex_gateway_http_request_duration_seconds_sum{{{codex_job},path!="/metrics"}}'
    codex_duration_count = f'codex_gateway_http_request_duration_seconds_count{{{codex_job},path!="/metrics"}}'
    codex_error_ratio = f'sum(rate(codex_gateway_http_requests_total{{{codex_job},outcome="error",path!="/metrics"}}[5m])) / clamp_min(sum(rate({codex_count}[5m])), 1)'
    d = base_dashboard("Ghostcache Codex Signals", "ghostcache-codex-signals", tags=["ghostcache", "elk", "codex", "ai", "aac"])
    d["panels"] = [
        stat_panel(1, "OpenAI Codex Up", f'up{{{codex_job}}}', grid(0, 0, 6, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(2, "Codex HTTP Rate", f'sum(rate({codex_count}[1m]))', grid(6, 0, 6, 4), unit="reqps"),
        stat_panel(3, "Codex Error Ratio", codex_error_ratio, grid(12, 0, 6, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.02}, {"color": "red", "value": 0.05}]),
        stat_panel(4, "Active Sessions", f'codex_gateway_active_sessions{{{codex_job}}}', grid(18, 0, 6, 4), unit="short", decimals=0),
        timeseries_panel(5, "Codex HTTP Request Rate", f'sum by (path, status_class, outcome) (rate({codex_count}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(6, "Codex HTTP Latency", [(f'sum(rate({codex_sum}[5m])) / clamp_min(sum(rate({codex_duration_count}[5m])), 0.000001)', "avg"), (f'histogram_quantile(0.95, sum by (le) (rate(codex_gateway_http_request_duration_seconds_bucket{{{codex_job},path!="/metrics"}}[5m])))', "p95")], grid(12, 4, 12, 8), unit="s"),
        timeseries_panel(7, "Codex Runs", f'sum by (mode, outcome) (rate(codex_gateway_codex_runs_total{{{codex_job}}}[5m]))', grid(0, 12, 12, 8), unit="ops"),
        timeseries_panel(8, "AAC Executions", f'sum by (status) (rate(codex_gateway_aac_executions_total{{{codex_job}}}[5m]))', grid(12, 12, 12, 8), unit="ops"),
        timeseries_panel(9, "Runtime Memory", [(f'codex_gateway_nodejs_heap_used_bytes{{{codex_job}}}', "heap"), (f'codex_gateway_nodejs_rss_bytes{{{codex_job}}}', "rss")], grid(0, 20, 12, 8), unit="bytes"),
        table_panel(10, "Codex HTTP Routes", f'topk(30, sum by (method, path, status, outcome) (rate({codex_count}[5m])))', grid(12, 20, 12, 8)),
    ]
    write_dashboard("ghostcache-codex-signals.json", d)


def write_prometheus_rules():
    PROM_RULES_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROM_RULES_FILE.write_text(('''groups:
  - name: ghostcache-api
    interval: 30s
    rules:
      - record: ghostcache:api:http_requests:rate1m
        expr: sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1m]))

      - record: ghostcache:api:http_requests:rate5m
        expr: sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m]))

      - record: ghostcache:api:http_requests_by_status:rate5m
        expr: sum by (status) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m]))

      - record: ghostcache:api:http_errors_4xx:rate5m
        expr: sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"4.."}[5m]))

      - record: ghostcache:api:http_errors_5xx:rate5m
        expr: sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m]))

      - record: ghostcache:api:http_error_ratio5m
        expr: sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 1)

      - record: ghostcache:api:http_latency_seconds:avg1m
        expr: sum(rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[1m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[1m])), 0.000001)

      - record: ghostcache:api:http_latency_seconds:avg5m
        expr: sum(rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[5m])) / clamp_min(sum(rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 0.000001)

      - record: ghostcache:api:route_requests:rate5m
        expr: sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m]))

      - record: ghostcache:api:route_errors_5xx:rate5m
        expr: sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",status=~"5.."}[5m]))

      - record: ghostcache:api:route_latency_seconds:avg5m
        expr: sum by (method, route) (rate(ktor_http_server_requests_seconds_sum{job="ghostcache-api",route!="/metrics"}[5m])) / clamp_min(sum by (method, route) (rate(ktor_http_server_requests_seconds_count{job="ghostcache-api",route!="/metrics"}[5m])), 0.000001)

      - record: ghostcache:api:jvm_heap_used_ratio
        expr: sum(jvm_memory_used_bytes{job="ghostcache-api",area="heap"}) / clamp_min(sum(jvm_memory_max_bytes{job="ghostcache-api",area="heap"}), 1)

      - record: ghostcache:api:slo:availability5m
        expr: 1 - ghostcache:api:http_error_ratio5m

      - record: ghostcache:api:slo:error_budget_burn5m
        expr: ghostcache:api:http_error_ratio5m / 0.001

      - alert: GhostcacheAPIDown
        expr: up{job="ghostcache-api"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache API metrics endpoint is down
          description: Prometheus cannot scrape the Ghostcache API metrics endpoint.

      - alert: GhostcacheAPIHigh5xxRatio
        expr: ghostcache:api:http_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache API 5xx ratio is high
          description: More than 5% of API requests have returned 5xx responses over the last 5 minutes.

      - alert: GhostcacheAPIHighAverageLatency
        expr: ghostcache:api:http_latency_seconds:avg5m > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache API average latency is high
          description: Average API request latency has exceeded 1 second for 5 minutes.

      - alert: GhostcacheAPIHighErrorBudgetBurn
        expr: ghostcache:api:slo:error_budget_burn5m > 14
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache API is burning error budget quickly
          description: The 5-minute 99.9% availability burn rate is above 14x.

      - alert: GhostcacheAPIHighHeapUsage
        expr: ghostcache:api:jvm_heap_used_ratio > 0.9
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache API heap usage is high
          description: JVM heap usage has been above 90% for 10 minutes.


  - name: ghostcache-frontend
    interval: 30s
    rules:
      - record: ghostcache:frontend:page_views:rate5m
        expr: sum(rate(frontend_page_views_total{job="ghostcache-frontend"}[5m]))

      - record: ghostcache:frontend:http_requests:rate5m
        expr: sum(rate(frontend_http_requests_total{job="ghostcache-frontend"}[5m]))

      - record: ghostcache:frontend:http_error_ratio5m
        expr: sum(rate(frontend_http_requests_total{job="ghostcache-frontend",outcome="error"}[5m])) / clamp_min(sum(rate(frontend_http_requests_total{job="ghostcache-frontend"}[5m])), 1)

      - record: ghostcache:frontend:http_latency_seconds:avg5m
        expr: sum(rate(frontend_http_request_duration_seconds_sum{job="ghostcache-frontend"}[5m])) / clamp_min(sum(rate(frontend_http_request_duration_seconds_count{job="ghostcache-frontend"}[5m])), 0.000001)

      - record: ghostcache:frontend:browser_errors:rate5m
        expr: sum(rate(frontend_browser_errors_total{job="ghostcache-frontend"}[5m]))

      - alert: GhostcacheFrontendTelemetryDown
        expr: up{job="ghostcache-frontend"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache frontend telemetry collector is down
          description: Prometheus cannot scrape the frontend browser telemetry collector.

      - alert: GhostcacheFrontendHighFetchErrorRatio
        expr: ghostcache:frontend:http_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache frontend fetch error ratio is high
          description: More than 5% of browser fetch requests have failed over the last 5 minutes.

      - alert: GhostcacheFrontendBrowserErrors
        expr: ghostcache:frontend:browser_errors:rate5m > 0.1
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache frontend browser errors are elevated
          description: Browser clients are reporting JavaScript errors or unhandled rejections.

  - name: ghostcache-media-services
    interval: 30s
    rules:
      - record: ghostcache:media:http_requests:rate1m
        expr: sum by (job) (rate(media_service_http_requests_total{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[1m]))

      - record: ghostcache:media:http_requests:rate5m
        expr: sum by (job) (rate(media_service_http_requests_total{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m]))

      - record: ghostcache:media:http_error_ratio5m
        expr: sum by (job) (rate(media_service_http_requests_total{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder",outcome="error"}[5m])) / clamp_min(sum by (job) (rate(media_service_http_requests_total{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m])), 1)

      - record: ghostcache:media:http_latency_seconds:avg5m
        expr: sum by (job) (rate(media_service_http_request_duration_seconds_sum{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m])) / clamp_min(sum by (job) (rate(media_service_http_request_duration_seconds_count{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m])), 0.000001)

      - record: ghostcache:media:processing_latency_seconds:avg5m
        expr: sum by (job, operation) (rate(media_service_processing_duration_seconds_sum{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m])) / clamp_min(sum by (job, operation) (rate(media_service_processing_duration_seconds_count{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"}[5m])), 0.000001)

      - record: ghostcache:media:processing_errors:rate5m
        expr: sum by (job, operation) (rate(media_service_processing_requests_total{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder",outcome="error"}[5m]))

      - alert: GhostcacheMediaServiceDown
        expr: up{job=~"ghostcache-video-transcoder|ghostcache-avatar-processor|ghostcache-image-processor|ghostcache-audio-transcoder"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache media service metrics endpoint is down
          description: Prometheus cannot scrape one of the processor/transcoder metrics endpoints.

      - alert: GhostcacheMediaServiceHigh5xxRatio
        expr: ghostcache:media:http_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache media service 5xx ratio is high
          description: More than 5% of requests to a media service have returned 5xx responses over the last 5 minutes.

      - alert: GhostcacheMediaServiceHighLatency
        expr: ghostcache:media:http_latency_seconds:avg5m > 5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache media service average latency is high
          description: Average media service request latency has exceeded 5 seconds for 5 minutes.

      - alert: GhostcacheMediaProcessingErrors
        expr: ghostcache:media:processing_errors:rate5m > 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache media processing errors are occurring
          description: A media processor or transcoder is reporting failed processing operations.


  - name: ghostcache-codex
    interval: 30s
    rules:
      - record: ghostcache:codex:http_requests:rate5m
        expr: sum by (path, status_class, outcome) (rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",path!="/metrics"}[5m]))

      - record: ghostcache:codex:http_error_ratio5m
        expr: sum(rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",outcome="error",path!="/metrics"}[5m])) / clamp_min(sum(rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",path!="/metrics"}[5m])), 1)

      - record: ghostcache:codex:http_latency_seconds:avg5m
        expr: sum(rate(codex_gateway_http_request_duration_seconds_sum{job="ghostcache-openai-codex",path!="/metrics"}[5m])) / clamp_min(sum(rate(codex_gateway_http_request_duration_seconds_count{job="ghostcache-openai-codex",path!="/metrics"}[5m])), 0.000001)

      - record: ghostcache:codex:runs:rate5m
        expr: sum by (mode, outcome) (rate(codex_gateway_codex_runs_total{job="ghostcache-openai-codex"}[5m]))

      - alert: GhostcacheOpenAiCodexDown
        expr: up{job="ghostcache-openai-codex"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache openai-codex metrics endpoint is down
          description: Prometheus cannot scrape the openai-codex gateway metrics endpoint.

      - alert: GhostcacheOpenAiCodexHighErrorRatio
        expr: ghostcache:codex:http_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache openai-codex HTTP error ratio is high
          description: More than 5% of openai-codex gateway requests have failed over the last 5 minutes.

      - alert: GhostcacheOpenAiCodexHighLatency
        expr: ghostcache:codex:http_latency_seconds:avg5m > 30
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache openai-codex average latency is high
          description: Average openai-codex gateway request latency has exceeded 30 seconds for 5 minutes.

''').rstrip() + "\n")


def obj(kind, id_, attrs, refs=None):
    return {"type": kind, "id": id_, "attributes": attrs, "references": refs or []}


def search_meta(query):
    return {"searchSourceJSON": json.dumps({"query": {"query": query, "language": "kuery"}, "filter": [], "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index"}, separators=(",", ":"))}


def refs_index():
    return [{"name": "kibanaSavedObjectMeta.searchSourceJSON.index", "type": "index-pattern", "id": "ghostcache-logs"}]


def vis_line_count(id_, title, query=""):
    vis = {"title": title, "type": "line", "aggs": [{"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}}, {"id": "2", "enabled": True, "type": "date_histogram", "schema": "segment", "params": {"field": "@timestamp", "timeRange": {"from": "now-1h", "to": "now"}, "useNormalizedEsInterval": True, "interval": "auto", "drop_partials": False, "min_doc_count": 1, "extended_bounds": {}}}], "params": {"type": "line", "grid": {"categoryLines": False}, "categoryAxes": [{"id": "CategoryAxis-1", "type": "category", "position": "bottom", "show": True, "style": {}, "scale": {"type": "linear"}, "labels": {"show": True, "truncate": 100}, "title": {}}], "valueAxes": [{"id": "ValueAxis-1", "name": "LeftAxis-1", "type": "value", "position": "left", "show": True, "style": {}, "scale": {"type": "linear", "mode": "normal"}, "labels": {"show": True, "rotate": 0, "filter": False, "truncate": 100}, "title": {"text": "Count"}}], "seriesParams": [{"show": True, "type": "line", "mode": "normal", "data": {"label": "Count", "id": "1"}, "valueAxis": "ValueAxis-1", "drawLinesBetweenPoints": True, "lineWidth": 2, "showCircles": True}], "addTooltip": True, "addLegend": True, "legendPosition": "right", "times": [], "addTimeMarker": False}}
    return obj("visualization", id_, {"title": title, "description": "Provisioned by scripts/generate-dashboards.py", "version": 1, "visState": json.dumps(vis, separators=(",", ":")), "uiStateJSON": "{}", "kibanaSavedObjectMeta": search_meta(query)}, refs_index())


def vis_metric_count(id_, title, query=""):
    vis = {"title": title, "type": "metric", "aggs": [{"id": "1", "enabled": True, "type": "count", "schema": "metric", "params": {}}], "params": {"addTooltip": True, "addLegend": False, "type": "metric", "metric": {"percentageMode": False, "useRanges": False, "colorSchema": "Green to Red", "metricColorMode": "None", "colorsRange": [{"from": 0, "to": 10000}], "labels": {"show": True}, "invertColors": False, "style": {"bgFill": "#000", "bgColor": False, "labelColor": False, "subText": ""}}}}
    return obj("visualization", id_, {"title": title, "description": "Provisioned by scripts/generate-dashboards.py", "version": 1, "visState": json.dumps(vis, separators=(",", ":")), "uiStateJSON": "{}", "kibanaSavedObjectMeta": search_meta(query)}, refs_index())


def vis_terms_table(id_, title, field, query="", size=10, metric="count", metric_field=None):
    metric_agg = {"id": "1", "enabled": True, "type": metric, "schema": "metric", "params": {}}
    if metric_field:
        metric_agg["params"]["field"] = metric_field
    vis = {"title": title, "type": "table", "aggs": [metric_agg, {"id": "2", "enabled": True, "type": "terms", "schema": "bucket", "params": {"field": field, "orderBy": "1", "order": "desc", "size": size, "otherBucket": False, "otherBucketLabel": "Other", "missingBucket": False, "missingBucketLabel": "Missing"}}], "params": {"perPage": 10, "showPartialRows": False, "showMetricsAtAllLevels": False, "showTotal": False, "totalFunc": "sum", "percentageCol": ""}}
    return obj("visualization", id_, {"title": title, "description": "Provisioned by scripts/generate-dashboards.py", "version": 1, "visState": json.dumps(vis, separators=(",", ":")), "uiStateJSON": "{}", "kibanaSavedObjectMeta": search_meta(query)}, refs_index())


def dash(id_, title, panels, description):
    refs = []
    panel_json = []
    for i, (vis_id, x, y, w, h) in enumerate(panels):
        panel_ref = f"panel_{i}"
        refs.append({"name": panel_ref, "type": "visualization", "id": vis_id})
        panel_json.append({"version": "8.19.4", "type": "visualization", "gridData": {"x": x, "y": y, "w": w, "h": h, "i": str(i + 1)}, "panelIndex": str(i + 1), "embeddableConfig": {}, "panelRefName": panel_ref})
    return obj("dashboard", id_, {"title": title, "description": description, "hits": 0, "panelsJSON": json.dumps(panel_json, separators=(",", ":")), "optionsJSON": json.dumps({"useMargins": True, "syncColors": False, "hidePanelTitles": False}, separators=(",", ":")), "version": 1, "timeRestore": True, "timeFrom": "now-1h", "timeTo": "now", "refreshInterval": {"pause": False, "value": 10000}, "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps({"query": {"query": "", "language": "kuery"}, "filter": []}, separators=(",", ":"))}}, refs)


def build_kibana_ndjson():
    objects = [obj("index-pattern", "ghostcache-logs", {"title": "logs-ghostcache.application-*", "timeFieldName": "@timestamp"})]
    objects += [vis_line_count("ghostcache-log-events-over-time", "Ghostcache Log Events Over Time"), vis_metric_count("ghostcache-log-total-events", "Ghostcache Total Log Events"), vis_terms_table("ghostcache-log-events-by-service", "Ghostcache Log Events by Service", "service.name", size=10), dash("ghostcache-logs-dashboard", "Ghostcache Logs Overview", [("ghostcache-log-events-over-time", 0, 0, 12, 8), ("ghostcache-log-total-events", 12, 0, 12, 8), ("ghostcache-log-events-by-service", 0, 8, 24, 10)], "Provisioned Kibana dashboard for Ghostcache Docker logs.")]
    api_q = 'event.action: "http_request_completed"'
    objects += [vis_line_count("ghostcache-api-requests-over-time", "API Requests Over Time", api_q), vis_terms_table("ghostcache-api-status-codes", "API Status Codes", "http.response.status_code", api_q, size=12), vis_terms_table("ghostcache-api-top-paths", "API Top Paths", "url.path", api_q, size=15), vis_terms_table("ghostcache-api-slowest-paths", "API Slowest Paths by Average Duration", "url.path", api_q, size=15, metric="avg", metric_field="event.duration"), dash("ghostcache-api-request-logs-dashboard", "Ghostcache API Request Logs", [("ghostcache-api-requests-over-time", 0, 0, 24, 8), ("ghostcache-api-status-codes", 0, 8, 8, 10), ("ghostcache-api-top-paths", 8, 8, 8, 10), ("ghostcache-api-slowest-paths", 16, 8, 8, 10)], "HTTP request log insight from structured API access events.")]
    err_q = 'log.level: "error" or log.level: "warn" or error.type: * or http.response.status_code >= 500'
    objects += [vis_line_count("ghostcache-errors-over-time", "Warnings and Errors Over Time", err_q), vis_metric_count("ghostcache-error-total", "Total Warning/Error Events", err_q), vis_terms_table("ghostcache-errors-by-type", "Errors by Type", "error.type", err_q, size=15), vis_terms_table("ghostcache-errors-by-logger", "Errors by Logger", "log.logger", err_q, size=15), vis_terms_table("ghostcache-errors-by-dataset", "Errors by Dataset", "event.dataset", err_q, size=15), dash("ghostcache-error-explorer-dashboard", "Ghostcache Error Explorer", [("ghostcache-errors-over-time", 0, 0, 18, 8), ("ghostcache-error-total", 18, 0, 6, 8), ("ghostcache-errors-by-type", 0, 8, 8, 10), ("ghostcache-errors-by-logger", 8, 8, 8, 10), ("ghostcache-errors-by-dataset", 16, 8, 8, 10)], "Error and warning log explorer across Ghostcache services.")]
    auth_q = 'url.path: "/api/login" or http.response.status_code: 401 or http.response.status_code: 403 or message: "session_backend_unavailable" or message: "edge.reject"'
    objects += [vis_line_count("ghostcache-auth-events-over-time", "Auth and Session Events Over Time", auth_q), vis_metric_count("ghostcache-login-events", "Login Events", 'url.path: "/api/login" or message: "login_response"'), vis_terms_table("ghostcache-auth-failures-by-path", "Auth Failures by Path", "url.path", 'http.response.status_code: 401 or http.response.status_code: 403', size=15), vis_metric_count("ghostcache-session-backend-unavailable", "Session Backend Unavailable Events", 'message: "session_backend_unavailable" or message: "Session backend temporarily unavailable"'), vis_terms_table("ghostcache-auth-events-by-service", "Auth Events by Service", "service.name", auth_q, size=10), dash("ghostcache-auth-session-dashboard", "Ghostcache Auth and Session", [("ghostcache-auth-events-over-time", 0, 0, 18, 8), ("ghostcache-login-events", 18, 0, 6, 4), ("ghostcache-session-backend-unavailable", 18, 4, 6, 4), ("ghostcache-auth-failures-by-path", 0, 8, 12, 10), ("ghostcache-auth-events-by-service", 12, 8, 12, 10)], "Login, auth failure, and session backend signals.")]

    frontend_q = 'service.name: "ghostcache-frontend" and event.dataset: "frontend.browser"'
    frontend_http_q = 'service.name: "ghostcache-frontend" and event.action: "frontend_http_request_completed"'
    frontend_error_q = 'service.name: "ghostcache-frontend" and (event.action: "frontend_browser_error" or event.action: "frontend_unhandled_rejection" or log.level: "error")'
    objects += [vis_line_count("ghostcache-frontend-events-over-time", "Frontend Browser Events Over Time", frontend_q), vis_metric_count("ghostcache-frontend-error-total", "Frontend Browser Error Events", frontend_error_q), vis_terms_table("ghostcache-frontend-events-by-action", "Frontend Events by Action", "event.action", frontend_q, size=12), vis_terms_table("ghostcache-frontend-events-by-level", "Frontend Events by Level", "log.level", frontend_q, size=10), vis_terms_table("ghostcache-frontend-http-paths", "Frontend Fetch Paths", "url.path", frontend_http_q, size=15), vis_terms_table("ghostcache-frontend-http-statuses", "Frontend Fetch Status Codes", "http.response.status_code", frontend_http_q, size=12), vis_terms_table("ghostcache-frontend-web-vitals", "Frontend Web Vitals", "web_vital.name", frontend_q, size=10), vis_terms_table("ghostcache-frontend-error-types", "Frontend Error Types", "error.type", frontend_error_q, size=15), dash("ghostcache-frontend-browser-logs-dashboard", "Ghostcache Frontend Browser Logs", [("ghostcache-frontend-events-over-time", 0, 0, 18, 8), ("ghostcache-frontend-error-total", 18, 0, 6, 8), ("ghostcache-frontend-events-by-action", 0, 8, 8, 10), ("ghostcache-frontend-events-by-level", 8, 8, 8, 10), ("ghostcache-frontend-error-types", 16, 8, 8, 10), ("ghostcache-frontend-http-paths", 0, 18, 8, 10), ("ghostcache-frontend-http-statuses", 8, 18, 8, 10), ("ghostcache-frontend-web-vitals", 16, 18, 8, 10)], "Browser-side frontend logs, fetch events, Web Vitals, console warnings, and JavaScript errors.")]
    redis_q = 'message: "Redis unavailable" or message: "redis" or message: "cache"'
    objects += [vis_line_count("ghostcache-redis-cache-events-over-time", "Redis and Cache Events Over Time", redis_q), vis_terms_table("ghostcache-redis-cache-by-service", "Redis/Cache Events by Service", "service.name", redis_q, size=10), vis_terms_table("ghostcache-cache-top-paths", "Cache-related API Paths", "url.path", 'message: "cache" or message: "cached"', size=15), vis_terms_table("ghostcache-redis-cache-loggers", "Redis/Cache Loggers", "log.logger", redis_q, size=15), dash("ghostcache-redis-cache-dashboard", "Ghostcache Redis and Cache Signals", [("ghostcache-redis-cache-events-over-time", 0, 0, 24, 8), ("ghostcache-redis-cache-by-service", 0, 8, 8, 10), ("ghostcache-cache-top-paths", 8, 8, 8, 10), ("ghostcache-redis-cache-loggers", 16, 8, 8, 10)], "Redis and cache-related events from structured logs.")]

    media_q = 'service.name: "video-transcoder" or service.name: "avatar-processor" or service.name: "image-processor" or service.name: "audio-transcoder"'
    media_http_q = '(' + media_q + ') and event.action: "http_request_completed"'
    media_error_q = '(' + media_q + ') and (log.level: "error" or log.level: "warn" or http.response.status_code >= 500)'
    objects += [vis_line_count("ghostcache-media-events-over-time", "Media Service Logs Over Time", media_q), vis_metric_count("ghostcache-media-error-total", "Media Warning/Error Events", media_error_q), vis_terms_table("ghostcache-media-events-by-service", "Media Logs by Service", "service.name", media_q, size=10), vis_terms_table("ghostcache-media-events-by-level", "Media Logs by Level", "log.level", media_q, size=10), vis_terms_table("ghostcache-media-http-statuses", "Media HTTP Status Codes", "http.response.status_code", media_http_q, size=12), vis_terms_table("ghostcache-media-http-paths", "Media HTTP Paths", "url.path", media_http_q, size=15), vis_terms_table("ghostcache-media-operations", "Media Operations", "media.operation", media_http_q, size=15), vis_terms_table("ghostcache-media-slowest-operations", "Slowest Media Operations", "media.operation", media_http_q, size=15, metric="avg", metric_field="event.duration"), dash("ghostcache-media-services-logs-dashboard", "Ghostcache Media Services", [("ghostcache-media-events-over-time", 0, 0, 18, 8), ("ghostcache-media-error-total", 18, 0, 6, 8), ("ghostcache-media-events-by-service", 0, 8, 8, 10), ("ghostcache-media-events-by-level", 8, 8, 8, 10), ("ghostcache-media-http-statuses", 16, 8, 8, 10), ("ghostcache-media-http-paths", 0, 18, 8, 10), ("ghostcache-media-operations", 8, 18, 8, 10), ("ghostcache-media-slowest-operations", 16, 18, 8, 10)], "Structured log insight for avatar/image processors and audio/video transcoders.")]

    orchestration_q = 'service.name: "openai-codex" or service.name: "ghost-aac-worker" or service.name: "ghostcache-ai-foundation"'
    orchestration_error_q = '(' + orchestration_q + ') and (log.level: "error" or log.level: "warn" or error.type: *)'
    codex_http_q = 'service.name: "openai-codex" and event.action: "http_request_completed"'
    codex_aac_q = 'service.name: "openai-codex" and event.action: ("aac_execute_started" or "aac_execute_succeeded" or "aac_execute_failed_callback_sent")'
    aac_worker_q = 'service.name: "ghost-aac-worker"'
    foundation_q = 'service.name: "ghostcache-ai-foundation"'
    objects += [vis_line_count("ghostcache-orchestration-events-over-time", "Codex Orchestration Logs Over Time", orchestration_q), vis_metric_count("ghostcache-orchestration-error-total", "Orchestration Warning/Error Events", orchestration_error_q), vis_terms_table("ghostcache-orchestration-events-by-service", "Orchestration Logs by Service", "service.name", orchestration_q, size=10), vis_terms_table("ghostcache-orchestration-events-by-level", "Orchestration Logs by Level", "log.level", orchestration_q, size=10), vis_terms_table("ghostcache-codex-http-paths", "Codex HTTP Paths", "url.path", codex_http_q, size=15), vis_terms_table("ghostcache-codex-http-statuses", "Codex HTTP Status Codes", "http.response.status_code", codex_http_q, size=12), vis_terms_table("ghostcache-codex-aac-events", "Codex AAC Events", "event.action", codex_aac_q, size=12), vis_terms_table("ghostcache-aac-worker-messages", "AAC Worker Messages", "message.keyword", aac_worker_q, size=15), vis_terms_table("ghostcache-ai-foundation-messages", "AI Foundation Messages", "msg.keyword", foundation_q, size=15), vis_terms_table("ghostcache-codex-slowest-paths", "Codex Slowest Paths", "url.path", codex_http_q, size=15, metric="avg", metric_field="event.duration"), dash("ghostcache-codex-orchestration-logs-dashboard", "Ghostcache Codex Orchestration", [("ghostcache-orchestration-events-over-time", 0, 0, 18, 8), ("ghostcache-orchestration-error-total", 18, 0, 6, 8), ("ghostcache-orchestration-events-by-service", 0, 8, 8, 10), ("ghostcache-orchestration-events-by-level", 8, 8, 8, 10), ("ghostcache-codex-http-statuses", 16, 8, 8, 10), ("ghostcache-codex-http-paths", 0, 18, 8, 10), ("ghostcache-codex-aac-events", 8, 18, 8, 10), ("ghostcache-aac-worker-messages", 16, 18, 8, 10), ("ghostcache-ai-foundation-messages", 0, 28, 12, 10), ("ghostcache-codex-slowest-paths", 12, 28, 12, 10)], "Structured log insight for Codex upstream, the AAC worker, and Ghostcache AI Foundation.")]
    KIBANA_FILE.parent.mkdir(parents=True, exist_ok=True)
    KIBANA_FILE.write_text("\n".join(json.dumps(o, separators=(",", ":")) for o in objects) + "\n")


def main():
    build_grafana_dashboards()
    write_prometheus_rules()
    build_kibana_ndjson()


if __name__ == "__main__":
    main()
