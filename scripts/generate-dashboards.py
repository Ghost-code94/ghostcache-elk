#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "templates"
GRAFANA_DIR = ROOT / "grafana" / "dashboards"
KIBANA_FILE = ROOT / "kibana" / "ghostcache-dashboards.ndjson"
PROM_RULES_FILE = ROOT / "prometheus-rules.yml"

PROM_DS = {"type": "prometheus", "uid": "prometheus"}
ES_DS = {"type": "elasticsearch", "uid": "elasticsearch"}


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


def es_target(query, ref="A", metrics=None, bucket_aggs=None):
    return {"datasource": ES_DS, "refId": ref, "query": query, "timeField": "@timestamp", "metrics": metrics or [{"id": "1", "type": "count"}], "bucketAggs": bucket_aggs or [{"id": "2", "type": "date_histogram", "field": "@timestamp", "settings": {"interval": "auto"}}]}


def es_timeseries_panel(pid, title, query, pos, unit="short", description=None):
    return {"id": pid, "title": title, "type": "timeseries", "datasource": ES_DS, "description": description or "", "gridPos": pos, "fieldConfig": {"defaults": {"unit": unit}, "overrides": []}, "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True}, "tooltip": {"mode": "single", "sort": "none"}}, "targets": [es_target(query)]}


def es_bar_panel(pid, title, query, field, pos, size=10, description=None):
    return {
        "id": pid,
        "title": title,
        "type": "barchart",
        "datasource": ES_DS,
        "description": description or "",
        "gridPos": pos,
        "fieldConfig": {"defaults": {"unit": "short"}, "overrides": []},
        "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": False}, "tooltip": {"mode": "single", "sort": "none"}, "orientation": "auto", "xTickLabelRotation": 0, "xTickLabelSpacing": 0, "showValue": "auto", "stacking": "none", "groupWidth": 0.7, "barWidth": 0.97},
        "targets": [es_target(query, bucket_aggs=[{"id": "2", "type": "terms", "field": field, "settings": {"size": str(size), "order": "desc", "orderBy": "1"}}])],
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

    d = base_dashboard("Ghostcache Cache and Session Signals", "ghostcache-cache-session-signals", tags=["ghostcache", "elk", "logs", "cache", "session"])
    d["panels"] = [
        es_timeseries_panel(1, "Session Manager Logs", 'service.name: "session-manager"', grid(0, 0, 12, 8)),
        es_timeseries_panel(2, "Cached Data Manager Logs", 'service.name: "cached-data-manager"', grid(12, 0, 12, 8)),
        es_timeseries_panel(3, "Redis or Cache Warnings", 'message: "Redis unavailable" or message: "redis" or message: "cache"', grid(0, 8, 12, 8)),
        es_timeseries_panel(4, "Session/Auth Backend Warnings", 'message: "session_backend_unavailable" or message: "Session backend temporarily unavailable" or http.response.status_code: 401 or http.response.status_code: 403', grid(12, 8, 12, 8)),
        es_bar_panel(5, "Manager Logs by Service", 'service.name: "session-manager" or service.name: "cached-data-manager"', "service.name", grid(0, 16, 8, 8)),
        es_bar_panel(6, "Manager Log Levels", 'service.name: "session-manager" or service.name: "cached-data-manager"', "log.level", grid(8, 16, 8, 8)),
        es_bar_panel(7, "Manager Loggers", 'service.name: "session-manager" or service.name: "cached-data-manager"', "log.logger", grid(16, 16, 8, 8)),
    ]
    write_dashboard("ghostcache-cache-session-signals.json", d)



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

    manager_jobs = 'job=~"ghostcache-session-manager|ghostcache-cached-data-manager"'
    manager_count = f'grpc_server_requests_total{{{manager_jobs}}}'
    manager_sum = f'grpc_server_request_duration_seconds_sum{{{manager_jobs}}}'
    manager_duration_count = f'grpc_server_request_duration_seconds_count{{{manager_jobs}}}'
    manager_error_ratio = f'sum(rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum(rate({manager_count}[5m])), 1)'
    d = base_dashboard("Ghostcache Manager gRPC Signals", "ghostcache-manager-grpc-signals", tags=["ghostcache", "elk", "grpc", "session", "cache"])
    d["panels"] = [
        stat_panel(1, "Managers Up", f'sum(up{{{manager_jobs}}})', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 2}]),
        stat_panel(2, "gRPC Request Rate", f'sum(rate({manager_count}[1m]))', grid(4, 0, 5, 4), unit="reqps"),
        stat_panel(3, "gRPC Error Ratio", manager_error_ratio, grid(9, 0, 5, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.01}, {"color": "red", "value": 0.05}]),
        stat_panel(4, "Average Latency", f'sum(rate({manager_sum}[5m])) / clamp_min(sum(rate({manager_duration_count}[5m])), 0.000001)', grid(14, 0, 5, 4), unit="s"),
        stat_panel(5, "Redis Ready", f'min(redis_connection_ready{{{manager_jobs}}})', grid(19, 0, 5, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        timeseries_panel(6, "Request Rate by Manager", f'sum by (job) (rate({manager_count}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(7, "Latency by Manager", f'sum by (job) (rate({manager_sum}[5m])) / clamp_min(sum by (job) (rate({manager_duration_count}[5m])), 0.000001)', grid(12, 4, 12, 8), unit="s"),
        timeseries_panel(8, "Request Rate by RPC Method", f'topk(20, sum by (job, rpc_service, rpc_method) (rate({manager_count}[1m])))', grid(0, 12, 12, 8), unit="reqps"),
        timeseries_panel(9, "gRPC Errors by Method", f'topk(20, sum by (job, rpc_service, rpc_method, grpc_status) (rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])))', grid(12, 12, 12, 8), unit="reqps"),
        table_panel(10, "Application Result Signals", f'topk(40, sum by (job, rpc_method, result_type, result) (rate(grpc_server_response_results_total{{{manager_jobs}}}[5m])))', grid(0, 20, 12, 8)),
        timeseries_panel(11, "Redis Connection Readiness", f'redis_connection_ready{{{manager_jobs}}}', grid(12, 20, 12, 8), unit="none"),
        timeseries_panel(12, "Manager JVM Heap Used", f'sum by (job) (jvm_memory_used_bytes{{{manager_jobs},area="heap"}}) / clamp_min(sum by (job) (jvm_memory_max_bytes{{{manager_jobs},area="heap"}}), 1)', grid(0, 28, 12, 8), unit="percentunit"),
        timeseries_panel(13, "Manager CPU", [(f'process_cpu_usage{{{manager_jobs}}}', "process"), (f'system_cpu_usage{{{manager_jobs}}}', "system")], grid(12, 28, 12, 8), unit="percentunit"),
    ]
    write_dashboard("ghostcache-manager-grpc-signals.json", d)

    d = base_dashboard("Ghostcache Manager Runtime", "ghostcache-manager-runtime", tags=["ghostcache", "elk", "runtime", "session", "cache"])
    d["panels"] = [
        stat_panel(1, "Session Manager Up", 'up{job="ghostcache-session-manager"}', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(2, "Cached Data Manager Up", 'up{job="ghostcache-cached-data-manager"}', grid(4, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(3, "Redis Connections Ready", f'sum(redis_connection_ready{{{manager_jobs}}}) / clamp_min(count(redis_connection_ready{{{manager_jobs}}}), 1)', grid(8, 0, 5, 4), unit="percentunit", thresholds_steps=[{"color": "red", "value": None}, {"color": "yellow", "value": 0.99}, {"color": "green", "value": 1}]),
        stat_panel(4, "Manager Heap Used", f'sum(jvm_memory_used_bytes{{{manager_jobs},area="heap"}}) / clamp_min(sum(jvm_memory_max_bytes{{{manager_jobs},area="heap"}}), 1)', grid(13, 0, 5, 4), unit="percentunit", thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.75}, {"color": "red", "value": 0.9}]),
        stat_panel(5, "Live Threads", f'sum(jvm_threads_live_threads{{{manager_jobs}}})', grid(18, 0, 6, 4), unit="short", decimals=0),
        timeseries_panel(6, "Redis Connection Readiness", f'redis_connection_ready{{{manager_jobs}}}', grid(0, 4, 12, 8), unit="none"),
        timeseries_panel(7, "Heap Usage by Manager", f'sum by (job) (jvm_memory_used_bytes{{{manager_jobs},area="heap"}}) / clamp_min(sum by (job) (jvm_memory_max_bytes{{{manager_jobs},area="heap"}}), 1)', grid(12, 4, 12, 8), unit="percentunit"),
        timeseries_panel(8, "Memory Pools", f'jvm_memory_used_bytes{{{manager_jobs}}}', grid(0, 12, 12, 8), unit="bytes"),
        timeseries_panel(9, "GC Pause Time", f'sum by (job, action, cause) (rate(jvm_gc_pause_seconds_sum{{{manager_jobs}}}[5m]))', grid(12, 12, 12, 8), unit="s"),
        timeseries_panel(10, "Thread Counts", [(f'jvm_threads_live_threads{{{manager_jobs}}}', "live"), (f'jvm_threads_daemon_threads{{{manager_jobs}}}', "daemon"), (f'jvm_threads_peak_threads{{{manager_jobs}}}', "peak")], grid(0, 20, 12, 8)),
        timeseries_panel(11, "CPU Usage", [(f'process_cpu_usage{{{manager_jobs}}}', "process"), (f'system_cpu_usage{{{manager_jobs}}}', "system")], grid(12, 20, 12, 8), unit="percentunit"),
        table_panel(12, "Runtime Snapshot", f'{{__name__=~"process_uptime_seconds|jvm_threads_live_threads|process_cpu_usage|system_cpu_usage",{manager_jobs}}}', grid(0, 28, 24, 8)),
    ]
    write_dashboard("ghostcache-manager-runtime.json", d)

    manager_availability = f'1 - (sum(rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum(rate({manager_count}[5m])), 1))'
    manager_burn = f'(sum(rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum(rate({manager_count}[5m])), 1)) / 0.001'
    manager_latency = f'sum(rate({manager_sum}[5m])) / clamp_min(sum(rate({manager_duration_count}[5m])), 0.000001)'
    d = base_dashboard("Ghostcache Manager SLO and Error Budget", "ghostcache-manager-slo-error-budget", tags=["ghostcache", "elk", "slo", "grpc", "session", "cache"])
    d["panels"] = [
        stat_panel(1, "gRPC Availability 5m", manager_availability, grid(0, 0, 6, 4), unit="percentunit", thresholds_steps=[{"color": "red", "value": None}, {"color": "yellow", "value": 0.99}, {"color": "green", "value": 0.999}]),
        stat_panel(2, "99.9% Burn Rate 5m", manager_burn, grid(6, 0, 6, 4), unit="short", thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 2}, {"color": "red", "value": 14}]),
        stat_panel(3, "Average Latency", manager_latency, grid(12, 0, 6, 4), unit="s", thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.25}, {"color": "red", "value": 1}]),
        stat_panel(4, "Redis Ready", f'min(redis_connection_ready{{{manager_jobs}}})', grid(18, 0, 6, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        timeseries_panel(5, "Availability by Manager", f'1 - (sum by (job) (rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum by (job) (rate({manager_count}[5m])), 1))', grid(0, 4, 12, 8), unit="percentunit"),
        timeseries_panel(6, "Error Budget Burn by Manager", f'(sum by (job) (rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum by (job) (rate({manager_count}[5m])), 1)) / 0.001', grid(12, 4, 12, 8)),
        timeseries_panel(7, "Latency by Method", f'topk(20, sum by (job, rpc_service, rpc_method) (rate({manager_sum}[5m])) / clamp_min(sum by (job, rpc_service, rpc_method) (rate({manager_duration_count}[5m])), 0.000001))', grid(0, 12, 12, 8), unit="s"),
        timeseries_panel(8, "Errors by Method", f'topk(20, sum by (job, rpc_service, rpc_method, grpc_status) (rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])))', grid(12, 12, 12, 8), unit="reqps"),
        table_panel(9, "Methods Consuming Error Budget", f'topk(40, sum by (job, rpc_method, grpc_status) (rate(grpc_server_requests_total{{{manager_jobs},outcome="error"}}[5m])) / clamp_min(sum by (job, rpc_method) (rate({manager_count}[5m])), 1))', grid(0, 20, 12, 8)),
        table_panel(10, "Application Result Signals", f'topk(40, sum by (job, rpc_method, result_type, result) (rate(grpc_server_response_results_total{{{manager_jobs}}}[5m])))', grid(12, 20, 12, 8)),
    ]
    write_dashboard("ghostcache-manager-slo-error-budget.json", d)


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


    mindmap_job = 'job="ghostcache-mindmap-ops"'
    codex_job = 'job="ghostcache-openai-codex"'
    mindmap_count = f'grpc_server_requests_total{{{mindmap_job}}}'
    mindmap_sum = f'grpc_server_request_duration_seconds_sum{{{mindmap_job}}}'
    mindmap_duration_count = f'grpc_server_request_duration_seconds_count{{{mindmap_job}}}'
    codex_count = f'codex_gateway_http_requests_total{{{codex_job},path!="/metrics"}}'
    codex_sum = f'codex_gateway_http_request_duration_seconds_sum{{{codex_job},path!="/metrics"}}'
    codex_duration_count = f'codex_gateway_http_request_duration_seconds_count{{{codex_job},path!="/metrics"}}'
    codex_error_ratio = f'sum(rate(codex_gateway_http_requests_total{{{codex_job},outcome="error",path!="/metrics"}}[5m])) / clamp_min(sum(rate({codex_count}[5m])), 1)'
    d = base_dashboard("Ghostcache Mindmap and Codex Signals", "ghostcache-mindmap-codex-signals", tags=["ghostcache", "elk", "mindmap", "codex", "ai"])
    d["panels"] = [
        stat_panel(1, "Mindmap Ops Up", f'up{{{mindmap_job}}}', grid(0, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(2, "OpenAI Codex Up", f'up{{{codex_job}}}', grid(4, 0, 4, 4), unit="none", decimals=0, thresholds_steps=[{"color": "red", "value": None}, {"color": "green", "value": 1}]),
        stat_panel(3, "Mindmap gRPC Rate", f'sum(rate({mindmap_count}[1m]))', grid(8, 0, 5, 4), unit="reqps"),
        stat_panel(4, "Codex HTTP Rate", f'sum(rate({codex_count}[1m]))', grid(13, 0, 5, 4), unit="reqps"),
        stat_panel(5, "Codex Error Ratio", codex_error_ratio, grid(18, 0, 6, 4), unit="percentunit", decimals=4, thresholds_steps=[{"color": "green", "value": None}, {"color": "yellow", "value": 0.02}, {"color": "red", "value": 0.05}]),
        timeseries_panel(6, "Mindmap gRPC Request Rate", f'sum by (rpc_service, rpc_method, grpc_status) (rate({mindmap_count}[1m]))', grid(0, 4, 12, 8), unit="reqps"),
        timeseries_panel(7, "Mindmap gRPC Latency", f'sum by (rpc_method) (rate({mindmap_sum}[5m])) / clamp_min(sum by (rpc_method) (rate({mindmap_duration_count}[5m])), 0.000001)', grid(12, 4, 12, 8), unit="s"),
        timeseries_panel(8, "Codex HTTP Request Rate", f'sum by (path, status_class, outcome) (rate({codex_count}[1m]))', grid(0, 12, 12, 8), unit="reqps"),
        timeseries_panel(9, "Codex HTTP Latency", [(f'sum(rate({codex_sum}[5m])) / clamp_min(sum(rate({codex_duration_count}[5m])), 0.000001)', "avg"), (f'histogram_quantile(0.95, sum by (le) (rate(codex_gateway_http_request_duration_seconds_bucket{{{codex_job},path!="/metrics"}}[5m])))', "p95")], grid(12, 12, 12, 8), unit="s"),
        timeseries_panel(10, "Mindmap Redis Readiness", f'redis_connection_ready{{{mindmap_job}}}', grid(0, 20, 8, 8), unit="none"),
        timeseries_panel(11, "Mindmap JVM Heap", f'sum(jvm_memory_used_bytes{{{mindmap_job},area="heap"}}) / clamp_min(sum(jvm_memory_max_bytes{{{mindmap_job},area="heap"}}), 1)', grid(8, 20, 8, 8), unit="percentunit"),
        timeseries_panel(12, "Codex Runs", f'sum by (mode, outcome) (rate(codex_gateway_codex_runs_total{{{codex_job}}}[5m]))', grid(16, 20, 8, 8), unit="ops"),
        timeseries_panel(13, "AAC Executions", f'sum by (status) (rate(codex_gateway_aac_executions_total{{{codex_job}}}[5m]))', grid(0, 28, 8, 8), unit="ops"),
        timeseries_panel(14, "Codex Active Sessions", f'codex_gateway_active_sessions{{{codex_job}}}', grid(8, 28, 8, 8), unit="short"),
        timeseries_panel(15, "Runtime Memory", [(f'codex_gateway_nodejs_heap_used_bytes{{{codex_job}}}', "codex heap"), (f'codex_gateway_nodejs_rss_bytes{{{codex_job}}}', "codex rss"), (f'jvm_memory_used_bytes{{{mindmap_job}}}', "mindmap jvm")], grid(16, 28, 8, 8), unit="bytes"),
        table_panel(16, "Mindmap gRPC Methods", f'topk(30, sum by (rpc_service, rpc_method, grpc_status, outcome) (rate({mindmap_count}[5m])))', grid(0, 36, 12, 8)),
        table_panel(17, "Codex HTTP Routes", f'topk(30, sum by (method, path, status, outcome) (rate({codex_count}[5m])))', grid(12, 36, 12, 8)),
    ]
    write_dashboard("ghostcache-mindmap-codex-signals.json", d)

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


  - name: ghostcache-managers
    interval: 30s
    rules:
      - record: ghostcache:manager:grpc_requests:rate1m
        expr: sum by (job) (rate(grpc_server_requests_total{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"}[1m]))

      - record: ghostcache:manager:grpc_requests:rate5m
        expr: sum by (job) (rate(grpc_server_requests_total{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"}[5m]))

      - record: ghostcache:manager:grpc_error_ratio5m
        expr: sum by (job) (rate(grpc_server_requests_total{job=~"ghostcache-session-manager|ghostcache-cached-data-manager",outcome="error"}[5m])) / clamp_min(sum by (job) (rate(grpc_server_requests_total{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"}[5m])), 1)

      - record: ghostcache:manager:grpc_latency_seconds:avg5m
        expr: sum by (job) (rate(grpc_server_request_duration_seconds_sum{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"}[5m])) / clamp_min(sum by (job) (rate(grpc_server_request_duration_seconds_count{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"}[5m])), 0.000001)

      - record: ghostcache:manager:redis_ready
        expr: min by (job) (redis_connection_ready{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"})

      - alert: GhostcacheManagerDown
        expr: up{job=~"ghostcache-session-manager|ghostcache-cached-data-manager"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache manager metrics endpoint is down
          description: Prometheus cannot scrape one of the Ghostcache manager metrics endpoints.

      - alert: GhostcacheManagerHighGrpcErrorRatio
        expr: ghostcache:manager:grpc_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache manager gRPC error ratio is high
          description: More than 5% of manager gRPC requests have failed over the last 5 minutes.

      - alert: GhostcacheManagerHighAverageLatency
        expr: ghostcache:manager:grpc_latency_seconds:avg5m > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache manager gRPC latency is high
          description: Average manager gRPC latency has exceeded 1 second for 5 minutes.

      - alert: GhostcacheManagerRedisDisconnected
        expr: ghostcache:manager:redis_ready < 1
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache manager Redis connection is not ready
          description: A manager service reports at least one Redis connection as not ready.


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


  - name: ghostcache-mindmap-codex
    interval: 30s
    rules:
      - record: ghostcache:mindmap:grpc_requests:rate5m
        expr: sum by (job, rpc_method) (rate(grpc_server_requests_total{job="ghostcache-mindmap-ops"}[5m]))

      - record: ghostcache:mindmap:grpc_error_ratio5m
        expr: sum(rate(grpc_server_requests_total{job="ghostcache-mindmap-ops",outcome="error"}[5m])) / clamp_min(sum(rate(grpc_server_requests_total{job="ghostcache-mindmap-ops"}[5m])), 1)

      - record: ghostcache:mindmap:grpc_latency_seconds:avg5m
        expr: sum(rate(grpc_server_request_duration_seconds_sum{job="ghostcache-mindmap-ops"}[5m])) / clamp_min(sum(rate(grpc_server_request_duration_seconds_count{job="ghostcache-mindmap-ops"}[5m])), 0.000001)

      - record: ghostcache:mindmap:redis_ready
        expr: min(redis_connection_ready{job="ghostcache-mindmap-ops"})

      - record: ghostcache:codex:http_requests:rate5m
        expr: sum by (path, status_class, outcome) (rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",path!="/metrics"}[5m]))

      - record: ghostcache:codex:http_error_ratio5m
        expr: sum(rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",outcome="error",path!="/metrics"}[5m])) / clamp_min(sum(rate(codex_gateway_http_requests_total{job="ghostcache-openai-codex",path!="/metrics"}[5m])), 1)

      - record: ghostcache:codex:http_latency_seconds:avg5m
        expr: sum(rate(codex_gateway_http_request_duration_seconds_sum{job="ghostcache-openai-codex",path!="/metrics"}[5m])) / clamp_min(sum(rate(codex_gateway_http_request_duration_seconds_count{job="ghostcache-openai-codex",path!="/metrics"}[5m])), 0.000001)

      - record: ghostcache:codex:runs:rate5m
        expr: sum by (mode, outcome) (rate(codex_gateway_codex_runs_total{job="ghostcache-openai-codex"}[5m]))

      - alert: GhostcacheMindmapOpsDown
        expr: up{job="ghostcache-mindmap-ops"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache mindmap-ops metrics endpoint is down
          description: Prometheus cannot scrape the mindmap-ops metrics endpoint.

      - alert: GhostcacheMindmapOpsHighGrpcErrorRatio
        expr: ghostcache:mindmap:grpc_error_ratio5m > 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: Ghostcache mindmap-ops gRPC error ratio is high
          description: More than 5% of mindmap-ops gRPC requests have failed over the last 5 minutes.

      - alert: GhostcacheMindmapRedisUnavailable
        expr: ghostcache:mindmap:redis_ready == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: Ghostcache mindmap-ops Redis connection is unavailable
          description: mindmap-ops is reporting Redis readiness as unavailable.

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
    manager_q = 'service.name: "session-manager" or service.name: "cached-data-manager"'
    objects += [vis_line_count("ghostcache-manager-events-over-time", "Session and Cache Manager Logs Over Time", manager_q), vis_terms_table("ghostcache-manager-events-by-service", "Manager Logs by Service", "service.name", manager_q, size=10), vis_terms_table("ghostcache-manager-events-by-level", "Manager Logs by Level", "log.level", manager_q, size=10), vis_terms_table("ghostcache-manager-loggers", "Manager Loggers", "log.logger", manager_q, size=15), vis_metric_count("ghostcache-redis-unavailable-events", "Redis Unavailable Events", 'message: "Redis unavailable" or message: "redis unavailable"'), dash("ghostcache-cache-session-manager-dashboard", "Ghostcache Cache and Session Managers", [("ghostcache-manager-events-over-time", 0, 0, 18, 8), ("ghostcache-redis-unavailable-events", 18, 0, 6, 8), ("ghostcache-manager-events-by-service", 0, 8, 8, 10), ("ghostcache-manager-events-by-level", 8, 8, 8, 10), ("ghostcache-manager-loggers", 16, 8, 8, 10)], "Log-based insight for gRPC session and cached data managers.")]
    manager_grpc_q = '(service.name: "session-manager" or service.name: "cached-data-manager") and event.action: "grpc_request_completed"'
    objects += [vis_line_count("ghostcache-manager-grpc-events-over-time", "Manager gRPC Requests Over Time", manager_grpc_q), vis_metric_count("ghostcache-manager-grpc-total-events", "Manager gRPC Request Events", manager_grpc_q), vis_terms_table("ghostcache-manager-grpc-status-codes", "Manager gRPC Status Codes", "rpc.grpc.status_code", manager_grpc_q, size=12), vis_terms_table("ghostcache-manager-grpc-methods", "Manager gRPC Methods", "rpc.method", manager_grpc_q, size=15), vis_terms_table("ghostcache-manager-grpc-slowest-methods", "Manager gRPC Slowest Methods", "rpc.method", manager_grpc_q, size=15, metric="avg", metric_field="event.duration"), vis_terms_table("ghostcache-manager-grpc-result-types", "Manager gRPC Result Types", "result.type", manager_grpc_q, size=10), vis_terms_table("ghostcache-manager-grpc-result-values", "Manager gRPC Result Values", "result.value", manager_grpc_q, size=10), dash("ghostcache-manager-grpc-logs-dashboard", "Ghostcache Manager gRPC Logs", [("ghostcache-manager-grpc-events-over-time", 0, 0, 18, 8), ("ghostcache-manager-grpc-total-events", 18, 0, 6, 8), ("ghostcache-manager-grpc-status-codes", 0, 8, 8, 10), ("ghostcache-manager-grpc-methods", 8, 8, 8, 10), ("ghostcache-manager-grpc-slowest-methods", 16, 8, 8, 10), ("ghostcache-manager-grpc-result-types", 0, 18, 12, 10), ("ghostcache-manager-grpc-result-values", 12, 18, 12, 10)], "Structured gRPC access logs for session-manager and cached-data-manager.")]
    manager_redis_q = '(service.name: "session-manager" or service.name: "cached-data-manager") and (event.action: "redis_connection_ready" or event.action: "redis_connection_unavailable" or redis.connection.ready: * or message: "Redis unavailable" or message: "redis unavailable")'
    manager_redis_unavailable_q = '(service.name: "session-manager" or service.name: "cached-data-manager") and (event.action: "redis_connection_unavailable" or redis.connection.ready: false or message: "Redis unavailable" or message: "redis unavailable")'
    objects += [vis_line_count("ghostcache-manager-redis-events-over-time", "Manager Redis Events Over Time", manager_redis_q), vis_metric_count("ghostcache-manager-redis-unavailable-total", "Manager Redis Unavailable Events", manager_redis_unavailable_q), vis_terms_table("ghostcache-manager-redis-events-by-service", "Manager Redis Events by Service", "service.name", manager_redis_q, size=10), vis_terms_table("ghostcache-manager-redis-readiness", "Manager Redis Readiness Values", "redis.connection.ready", manager_redis_q, size=10), vis_terms_table("ghostcache-manager-redis-log-levels", "Manager Redis Log Levels", "log.level", manager_redis_q, size=10), dash("ghostcache-manager-redis-dashboard", "Ghostcache Manager Redis Health", [("ghostcache-manager-redis-events-over-time", 0, 0, 18, 8), ("ghostcache-manager-redis-unavailable-total", 18, 0, 6, 8), ("ghostcache-manager-redis-events-by-service", 0, 8, 8, 10), ("ghostcache-manager-redis-readiness", 8, 8, 8, 10), ("ghostcache-manager-redis-log-levels", 16, 8, 8, 10)], "Redis readiness and connection health logs for manager services.")]
    redis_q = 'message: "Redis unavailable" or message: "redis" or message: "cache" or service.name: "cached-data-manager"'
    objects += [vis_line_count("ghostcache-redis-cache-events-over-time", "Redis and Cache Events Over Time", redis_q), vis_terms_table("ghostcache-redis-cache-by-service", "Redis/Cache Events by Service", "service.name", redis_q, size=10), vis_terms_table("ghostcache-cache-top-paths", "Cache-related API Paths", "url.path", 'message: "cache" or message: "cached"', size=15), vis_terms_table("ghostcache-redis-cache-loggers", "Redis/Cache Loggers", "log.logger", redis_q, size=15), dash("ghostcache-redis-cache-dashboard", "Ghostcache Redis and Cache Signals", [("ghostcache-redis-cache-events-over-time", 0, 0, 24, 8), ("ghostcache-redis-cache-by-service", 0, 8, 8, 10), ("ghostcache-cache-top-paths", 8, 8, 8, 10), ("ghostcache-redis-cache-loggers", 16, 8, 8, 10)], "Redis and cache-related events from structured logs.")]

    media_q = 'service.name: "video-transcoder" or service.name: "avatar-processor" or service.name: "image-processor" or service.name: "audio-transcoder"'
    media_http_q = '(' + media_q + ') and event.action: "http_request_completed"'
    media_error_q = '(' + media_q + ') and (log.level: "error" or log.level: "warn" or http.response.status_code >= 500)'
    objects += [vis_line_count("ghostcache-media-events-over-time", "Media Service Logs Over Time", media_q), vis_metric_count("ghostcache-media-error-total", "Media Warning/Error Events", media_error_q), vis_terms_table("ghostcache-media-events-by-service", "Media Logs by Service", "service.name", media_q, size=10), vis_terms_table("ghostcache-media-events-by-level", "Media Logs by Level", "log.level", media_q, size=10), vis_terms_table("ghostcache-media-http-statuses", "Media HTTP Status Codes", "http.response.status_code", media_http_q, size=12), vis_terms_table("ghostcache-media-http-paths", "Media HTTP Paths", "url.path", media_http_q, size=15), vis_terms_table("ghostcache-media-operations", "Media Operations", "media.operation", media_http_q, size=15), vis_terms_table("ghostcache-media-slowest-operations", "Slowest Media Operations", "media.operation", media_http_q, size=15, metric="avg", metric_field="event.duration"), dash("ghostcache-media-services-logs-dashboard", "Ghostcache Media Services", [("ghostcache-media-events-over-time", 0, 0, 18, 8), ("ghostcache-media-error-total", 18, 0, 6, 8), ("ghostcache-media-events-by-service", 0, 8, 8, 10), ("ghostcache-media-events-by-level", 8, 8, 8, 10), ("ghostcache-media-http-statuses", 16, 8, 8, 10), ("ghostcache-media-http-paths", 0, 18, 8, 10), ("ghostcache-media-operations", 8, 18, 8, 10), ("ghostcache-media-slowest-operations", 16, 18, 8, 10)], "Structured log insight for avatar/image processors and audio/video transcoders.")]

    extended_q = 'service.name: "mindmap-ops" or service.name: "openai-codex"'
    extended_error_q = '(' + extended_q + ') and (log.level: "error" or log.level: "warn" or error.type: *)'
    mindmap_grpc_q = 'service.name: "mindmap-ops" and event.action: "grpc_request_completed"'
    codex_http_q = 'service.name: "openai-codex" and event.action: "http_request_completed"'
    codex_aac_q = 'service.name: "openai-codex" and event.action: ("aac_execute_started" or "aac_execute_succeeded" or "aac_execute_failed_callback_sent")'
    objects += [vis_line_count("ghostcache-extended-events-over-time", "Mindmap and Codex Logs Over Time", extended_q), vis_metric_count("ghostcache-extended-error-total", "Mindmap/Codex Warning/Error Events", extended_error_q), vis_terms_table("ghostcache-extended-events-by-service", "Mindmap/Codex Logs by Service", "service.name", extended_q, size=10), vis_terms_table("ghostcache-extended-events-by-level", "Mindmap/Codex Logs by Level", "log.level", extended_q, size=10), vis_terms_table("ghostcache-mindmap-grpc-methods", "Mindmap gRPC Methods", "rpc.method", mindmap_grpc_q, size=15), vis_terms_table("ghostcache-mindmap-grpc-statuses", "Mindmap gRPC Status Codes", "rpc.grpc.status_code", mindmap_grpc_q, size=12), vis_terms_table("ghostcache-codex-http-paths", "Codex HTTP Paths", "url.path", codex_http_q, size=15), vis_terms_table("ghostcache-codex-http-statuses", "Codex HTTP Status Codes", "http.response.status_code", codex_http_q, size=12), vis_terms_table("ghostcache-codex-aac-events", "Codex AAC Events", "event.action", codex_aac_q, size=12), vis_terms_table("ghostcache-codex-slowest-paths", "Codex Slowest Paths", "url.path", codex_http_q, size=15, metric="avg", metric_field="event.duration"), dash("ghostcache-mindmap-codex-logs-dashboard", "Ghostcache Mindmap and Codex", [("ghostcache-extended-events-over-time", 0, 0, 18, 8), ("ghostcache-extended-error-total", 18, 0, 6, 8), ("ghostcache-extended-events-by-service", 0, 8, 8, 10), ("ghostcache-extended-events-by-level", 8, 8, 8, 10), ("ghostcache-mindmap-grpc-statuses", 16, 8, 8, 10), ("ghostcache-mindmap-grpc-methods", 0, 18, 8, 10), ("ghostcache-codex-http-paths", 8, 18, 8, 10), ("ghostcache-codex-http-statuses", 16, 18, 8, 10), ("ghostcache-codex-aac-events", 0, 28, 12, 10), ("ghostcache-codex-slowest-paths", 12, 28, 12, 10)], "Structured log insight for mindmap-ops and openai-codex services.")]
    KIBANA_FILE.parent.mkdir(parents=True, exist_ok=True)
    KIBANA_FILE.write_text("\n".join(json.dumps(o, separators=(",", ":")) for o in objects) + "\n")


def main():
    build_grafana_dashboards()
    write_prometheus_rules()
    build_kibana_ndjson()


if __name__ == "__main__":
    main()
