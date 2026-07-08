#!/usr/bin/env python3
import json
import os
import re
import sys
import threading
import time
from collections import defaultdict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib import request


HOST = os.getenv("FRONTEND_TELEMETRY_HOST", "0.0.0.0")
PORT = int(os.getenv("FRONTEND_TELEMETRY_PORT", "9103"))
SERVICE_NAME = os.getenv("FRONTEND_SERVICE_NAME", "ghostcache-frontend")
ENVIRONMENT = os.getenv("APP_ENV", "local")
MAX_BODY_BYTES = int(os.getenv("FRONTEND_TELEMETRY_MAX_BODY_BYTES", "262144"))
LOGSTASH_FORWARD_ENABLED = os.getenv("LOGSTASH_FORWARD_ENABLED", "true").lower() == "true"
LOGSTASH_INGEST_URL = os.getenv("LOGSTASH_INGEST_URL", "http://logstash:8080").rstrip("/")
LOGSTASH_TIMEOUT_SECONDS = float(os.getenv("LOGSTASH_TIMEOUT_SECONDS", "2"))
ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_TELEMETRY_ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
}

HTTP_DURATION_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
_uuid_re = re.compile(r"/[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,36}(?=/|$)")
_long_hex_re = re.compile(r"/[0-9a-fA-F]{16,}(?=/|$)")
_numeric_re = re.compile(r"/\d{4,}(?=/|$)")


class MetricsStore:
    def __init__(self):
        self._lock = threading.Lock()
        self.counters = defaultdict(float)
        self.gauges = {}
        self.histograms = {}

    def inc(self, name, labels=None, value=1.0):
        key = (name, label_tuple(labels))
        with self._lock:
            self.counters[key] += float(value)

    def set_gauge(self, name, labels=None, value=0.0):
        key = (name, label_tuple(labels))
        with self._lock:
            self.gauges[key] = float(value)

    def observe(self, name, labels=None, value=0.0, buckets=HTTP_DURATION_BUCKETS):
        key = (name, label_tuple(labels))
        value = max(0.0, float(value))
        with self._lock:
            state = self.histograms.setdefault(
                key,
                {"buckets": list(buckets), "counts": [0] * len(buckets), "sum": 0.0, "count": 0},
            )
            for index, bucket in enumerate(state["buckets"]):
                if value <= bucket:
                    state["counts"][index] += 1
            state["sum"] += value
            state["count"] += 1

    def render(self):
        lines = [
            "# HELP frontend_page_views_total Browser page view events received from the Ghostcache frontend.",
            "# TYPE frontend_page_views_total counter",
            "# HELP frontend_http_requests_total Browser fetch requests completed by the Ghostcache frontend.",
            "# TYPE frontend_http_requests_total counter",
            "# HELP frontend_http_request_duration_seconds Browser fetch request duration.",
            "# TYPE frontend_http_request_duration_seconds histogram",
            "# HELP frontend_web_vital_events_total Web vital events reported by browser clients.",
            "# TYPE frontend_web_vital_events_total counter",
            "# HELP frontend_web_vital_value Latest reported web vital value.",
            "# TYPE frontend_web_vital_value gauge",
            "# HELP frontend_browser_errors_total Browser JavaScript errors and unhandled rejections.",
            "# TYPE frontend_browser_errors_total counter",
            "# HELP frontend_console_events_total Browser console warning and error events.",
            "# TYPE frontend_console_events_total counter",
            "# HELP frontend_log_events_total Browser log events accepted by the frontend telemetry collector.",
            "# TYPE frontend_log_events_total counter",
        ]
        with self._lock:
            for (name, labels), value in sorted(self.counters.items()):
                lines.append(f"{name}{format_labels(labels)} {format_value(value)}")
            for (name, labels), value in sorted(self.gauges.items()):
                lines.append(f"{name}{format_labels(labels)} {format_value(value)}")
            for (name, labels), state in sorted(self.histograms.items()):
                for bucket, count in zip(state["buckets"], state["counts"]):
                    bucket_labels = labels + (("le", format_bucket(bucket)),)
                    lines.append(f"{name}_bucket{format_labels(bucket_labels)} {count}")
                inf_labels = labels + (("le", "+Inf"),)
                lines.append(f"{name}_bucket{format_labels(inf_labels)} {state['count']}")
                lines.append(f"{name}_sum{format_labels(labels)} {format_value(state['sum'])}")
                lines.append(f"{name}_count{format_labels(labels)} {state['count']}")
        return "\n".join(lines) + "\n"


metrics = MetricsStore()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def label_tuple(labels):
    return tuple(sorted((str(k), str(v)) for k, v in (labels or {}).items() if v is not None))


def format_labels(labels):
    if not labels:
        return ""
    encoded = ",".join(f'{k}="{escape_label(v)}"' for k, v in labels)
    return "{" + encoded + "}"


def escape_label(value):
    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def format_value(value):
    if float(value).is_integer():
        return str(int(value))
    return f"{float(value):.9g}"


def format_bucket(bucket):
    return str(int(bucket)) if float(bucket).is_integer() else str(bucket)


def clean_string(value, max_len=1000):
    if value is None:
        return None
    text = str(value).replace("\x00", "").strip()
    if len(text) > max_len:
        return text[: max_len - 3] + "..."
    return text


def normalize_path(raw):
    path = clean_string(raw or "/", 250) or "/"
    if "://" in path:
        parsed = urlparse(path)
        path = parsed.path or "/"
    path = path.split("?", 1)[0].split("#", 1)[0] or "/"
    path = _uuid_re.sub("/:id", path)
    path = _long_hex_re.sub("/:id", path)
    path = _numeric_re.sub("/:id", path)
    return path


def status_class(status):
    try:
        code = int(status)
    except (TypeError, ValueError):
        return "unknown"
    if code <= 0:
        return "network_error"
    return f"{code // 100}xx"


def coerce_items(payload, key):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get(key), list):
        return payload[key]
    if isinstance(payload, dict):
        return [payload]
    return []


def update_metric(event):
    event_type = clean_string(event.get("type") or event.get("event_type"), 80)
    path = normalize_path(event.get("path") or event.get("url.path") or event.get("url"))

    if event_type == "page_view":
        metrics.inc("frontend_page_views_total", {"service": SERVICE_NAME, "path": path})
        return

    if event_type == "http_request":
        method = clean_string(event.get("method") or "GET", 16).upper()
        status = event.get("status")
        outcome = clean_string(event.get("outcome") or ("error" if status_class(status) in {"5xx", "network_error"} else "success"), 40)
        labels = {
            "service": SERVICE_NAME,
            "method": method,
            "path": path,
            "status_class": status_class(status),
            "outcome": outcome,
        }
        metrics.inc("frontend_http_requests_total", labels)
        duration_ms = event.get("duration_ms")
        if isinstance(duration_ms, (int, float)):
            metrics.observe("frontend_http_request_duration_seconds", labels, duration_ms / 1000.0)
        return

    if event_type == "web_vital":
        name = clean_string(event.get("name"), 30)
        rating = clean_string(event.get("rating") or "unknown", 30)
        if not name:
            return
        labels = {"service": SERVICE_NAME, "metric": name, "rating": rating, "path": path}
        metrics.inc("frontend_web_vital_events_total", labels)
        value = event.get("value")
        if isinstance(value, (int, float)):
            metrics.set_gauge("frontend_web_vital_value", labels, value)
        return

    if event_type == "browser_error":
        error_type = clean_string(event.get("error_type") or event.get("name") or "Error", 120)
        metrics.inc("frontend_browser_errors_total", {"service": SERVICE_NAME, "error_type": error_type, "path": path})
        return

    if event_type == "console":
        level = clean_string(event.get("level") or "warn", 20)
        metrics.inc("frontend_console_events_total", {"service": SERVICE_NAME, "level": level, "path": path})


def ecs_log(event):
    level = clean_string(event.get("level") or event.get("log.level") or "info", 20)
    action = clean_string(event.get("event_action") or event.get("event.action") or event.get("type") or "frontend_event", 120)
    path = normalize_path(event.get("path") or event.get("url.path") or event.get("url") or "/")
    message = clean_string(event.get("message") or action, 1000)
    duration_ms = event.get("duration_ms")

    document = {
        "@timestamp": clean_string(event.get("@timestamp")) or now_iso(),
        "message": message,
        "log": {"level": level, "logger": "frontend.browser"},
        "service": {"name": SERVICE_NAME, "environment": ENVIRONMENT},
        "event": {"dataset": "frontend.browser", "action": action},
        "url": {"path": path},
        "user_agent": {"original": clean_string(event.get("user_agent") or event.get("userAgent"), 500)},
    }

    if isinstance(duration_ms, (int, float)):
        document["event"]["duration"] = int(duration_ms * 1_000_000)
    if event.get("trace_id"):
        document["trace"] = {"id": clean_string(event.get("trace_id"), 64)}
    if event.get("span_id"):
        document["span"] = {"id": clean_string(event.get("span_id"), 32)}
    if event.get("error_type") or event.get("error_message") or event.get("stack"):
        document["error"] = {
            "type": clean_string(event.get("error_type") or event.get("name"), 120),
            "message": clean_string(event.get("error_message") or event.get("message"), 1000),
            "stack_trace": clean_string(event.get("stack"), 2000),
        }
    if event.get("method") or event.get("status"):
        document["http"] = {
            "request": {"method": clean_string(event.get("method"), 16)},
            "response": {"status_code": event.get("status")},
        }
    if event.get("web_vital"):
        document["web_vital"] = event["web_vital"]

    return {k: v for k, v in document.items() if v is not None}


def write_log(event):
    document = ecs_log(event)
    level = document.get("log", {}).get("level", "info")
    action = document.get("event", {}).get("action", "frontend_event")
    metrics.inc("frontend_log_events_total", {"service": SERVICE_NAME, "level": level, "event_action": action})
    encoded = json.dumps(document, separators=(",", ":"))
    print(encoded, flush=True)

    if LOGSTASH_FORWARD_ENABLED and LOGSTASH_INGEST_URL:
        try:
            req = request.Request(
                LOGSTASH_INGEST_URL,
                data=encoded.encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            request.urlopen(req, timeout=LOGSTASH_TIMEOUT_SECONDS).read()
        except Exception as exc:
            print(json.dumps({
                "@timestamp": now_iso(),
                "message": "frontend telemetry logstash forward failed",
                "service": {"name": "frontend-telemetry", "environment": ENVIRONMENT},
                "log": {"level": "warn", "logger": "frontend.telemetry"},
                "event": {"dataset": "frontend.telemetry", "action": "logstash_forward_failed"},
                "error": {"type": exc.__class__.__name__, "message": clean_string(exc, 500)},
            }, separators=(",", ":")), flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "GhostcacheFrontendTelemetry/1.0"

    def log_message(self, fmt, *args):
        return

    def end_headers(self):
        origin = self.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "content-type,traceparent,tracestate")
        self.send_header("Access-Control-Max-Age", "600")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"UP"}\n')
            return
        if self.path == "/metrics":
            body = metrics.render().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self):
        if self.path not in {"/v1/logs", "/logs", "/v1/metrics", "/metrics/events"}:
            self.send_error(404)
            return

        try:
            length = min(int(self.headers.get("Content-Length", "0")), MAX_BODY_BYTES)
            payload = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            self.send_error(400, "invalid json")
            return

        if self.path in {"/v1/logs", "/logs"}:
            for item in coerce_items(payload, "logs"):
                if isinstance(item, dict):
                    write_log(item)
        else:
            for item in coerce_items(payload, "metrics"):
                if isinstance(item, dict):
                    update_metric(item)

        self.send_response(202)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"accepted":true}\n')


def main():
    write_log({"level": "info", "event_action": "frontend_telemetry_started", "message": "frontend telemetry collector started"})
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(json.dumps({"@timestamp": now_iso(), "message": f"listening on {HOST}:{PORT}", "service": {"name": "frontend-observability", "environment": ENVIRONMENT}, "log": {"level": "info"}}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
