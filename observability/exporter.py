"""NEXUS Observability Exporter — Real trace, metric, and log export.

This provides:
1. OpenTelemetry-compatible span export to console and file
2. Langfuse-compatible trace export for production monitoring
3. Phase-level metric aggregation
4. Structured logging with JSON format

Usage:
    python exporter.py --trace "Phase 06 implementation" --attributes phase=06,model=sonnet
    python exporter.py --export-langfuse
    python exporter.py --metrics
"""

import argparse
import json
import os
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
TRACE_LOG = BASE_DIR / "observability" / "trace.log"
METRICS_FILE = BASE_DIR / "observability" / "metrics.json"
STATE_FILE = BASE_DIR / "state" / "workflow_state.json"


def load_json(path):
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def append_jsonl(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(data) + "\n")


class Span:
    """A single span in a trace (OTel-compatible structure)."""

    def __init__(self, name: str, span_kind: str = "internal",
                 parent_span_id: str = None, attributes: dict = None):
        self.span_id = uuid.uuid4().hex[:16]
        self.trace_id = uuid.uuid4().hex[:32]
        self.name = name
        self.kind = span_kind
        self.parent_span_id = parent_span_id
        self.attributes = attributes or {}
        self.status = "OK"
        self.status_message = ""
        self.start_time = datetime.now(timezone.utc).isoformat()
        self.end_time: Optional[str] = None
        self.events: list[dict] = []

    def add_event(self, name: str, attributes: dict = None):
        self.events.append({
            "name": name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "attributes": attributes or {},
        })

    def end(self):
        self.end_time = datetime.now(timezone.utc).isoformat()

    def set_status(self, status: str, message: str = ""):
        self.status = status
        self.status_message = message

    def to_dict(self) -> dict:
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "name": self.name,
            "kind": self.kind,
            "parent_span_id": self.parent_span_id,
            "status": self.status,
            "status_message": self.status_message,
            "attributes": self.attributes,
            "events": self.events,
            "start_time": self.start_time,
            "end_time": self.end_time,
        }

    def get_duration_ms(self) -> Optional[float]:
        if not self.end_time:
            return None
        fmt = "%Y-%m-%dT%H:%M:%S.%f%z"
        try:
            start = datetime.strptime(self.start_time, fmt)
            end = datetime.strptime(self.end_time, fmt)
            return (end - start).total_seconds() * 1000
        except ValueError:
            return None


class Tracer:
    """OpenTelemetry-compatible tracer with file + console export."""

    def __init__(self, service_name: str = "nexus", service_version: str = "2.0.0"):
        self.service_name = service_name
        self.service_version = service_version
        self.spans: list[Span] = []
        self.active_spans: dict[str, Span] = {}

    def start_span(self, name: str, span_kind: str = "internal",
                   parent_span_id: str = None, attributes: dict = None) -> Span:
        span = Span(name, span_kind, parent_span_id, attributes)
        self.active_spans[span.span_id] = span
        return span

    def end_span(self, span: Span):
        span.end()
        self.spans.append(span)
        if span.span_id in self.active_spans:
            del self.active_spans[span.span_id]
        # Export immediately
        self._export_span(span)

    def _export_span(self, span: Span):
        """Export span to console and file."""
        duration = span.get_duration_ms()
        duration_str = f" ({duration:.0f}ms)" if duration else ""

        print(f"[TRACE] {span.name}{duration_str} — {span.status}")

        entry = span.to_dict()
        entry["service_name"] = self.service_name
        entry["service_version"] = self.service_version
        append_jsonl(TRACE_LOG, entry)

    def get_trace(self, trace_id: str) -> list[Span]:
        """Get all spans in a trace."""
        return [s for s in self.spans if s.trace_id == trace_id]

    def get_metrics(self) -> dict:
        """Get aggregated metrics from all spans."""
        metrics = {
            "service": self.service_name,
            "version": self.service_version,
            "total_spans": len(self.spans),
            "by_name": defaultdict(int),
            "by_status": defaultdict(int),
            "total_duration_ms": 0.0,
            "errors": 0,
        }
        for span in self.spans:
            metrics["by_name"][span.name] += 1
            metrics["by_status"][span.status] += 1
            if span.status != "OK":
                metrics["errors"] += 1
            d = span.get_duration_ms()
            if d:
                metrics["total_duration_ms"] += d
        return dict(metrics)


# Global tracer instance
_TRACER = None


def get_tracer() -> Tracer:
    global _TRACER
    if _TRACER is None:
        _TRACER = Tracer()
    return _TRACER


# ─── Metric Aggregation ───────────────────────────────────────────────────

class MetricsCollector:
    """Collects and aggregates phase-level metrics."""

    def __init__(self):
        self.metrics = self._load()

    def _load(self) -> dict:
        data = load_json(METRICS_FILE)
        if data:
            return data
        return {
            "phase_costs": {},
            "phase_latencies": {},
            "eval_scores": {},
            "tokens_total": 0,
            "phases_completed": 0,
        }

    def save(self):
        save_json(METRICS_FILE, self.metrics)

    def record_phase(self, phase_num: str, cost: float = 0.0,
                     latency_ms: float = 0.0, tokens: int = 0,
                     eval_scores: dict = None):
        self.metrics["phases_completed"] += 1
        self.metrics["tokens_total"] += tokens

        if phase_num not in self.metrics["phase_costs"]:
            self.metrics["phase_costs"][phase_num] = []
        self.metrics["phase_costs"][phase_num].append(cost)

        if phase_num not in self.metrics["phase_latencies"]:
            self.metrics["phase_latencies"][phase_num] = []
        self.metrics["phase_latencies"][phase_num].append(latency_ms)

        if eval_scores:
            if phase_num not in self.metrics["eval_scores"]:
                self.metrics["eval_scores"][phase_num] = []
            self.metrics["eval_scores"][phase_num].append(eval_scores)

        self.save()

    def get_summary(self) -> dict:
        summary = {
            "phases_completed": self.metrics["phases_completed"],
            "total_tokens": self.metrics["tokens_total"],
            "per_phase": {},
        }
        all_phases = set(list(self.metrics["phase_costs"].keys()) +
                         list(self.metrics["phase_latencies"].keys()))
        for phase in sorted(all_phases):
            costs = self.metrics["phase_costs"].get(phase, [])
            lats = self.metrics["phase_latencies"].get(phase, [])
            summary["per_phase"][phase] = {
                "runs": len(costs),
                "avg_cost": round(sum(costs) / len(costs), 4) if costs else 0,
                "total_cost": round(sum(costs), 4) if costs else 0,
                "avg_latency_ms": round(sum(lats) / len(lats), 1) if lats else 0,
            }
        summary["total_cost"] = round(
            sum(p["total_cost"] for p in summary["per_phase"].values()), 4
        )
        return summary


# ─── Langfuse Export ──────────────────────────────────────────────────────

def export_langfuse(trace_log_path: str = None) -> list[dict]:
    """Export spans in Langfuse-compatible format.
    
    Langfuse expects:
    - observations (spans)
    - traces
    - scores (eval results)
    """
    if trace_log_path is None:
        trace_log_path = TRACE_LOG

    if not os.path.exists(trace_log_path):
        return []

    observations = []
    with open(trace_log_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            span_data = json.loads(line)
            observations.append({
                "id": span_data.get("span_id"),
                "traceId": span_data.get("trace_id"),
                "parentObservationId": span_data.get("parent_span_id"),
                "type": "SPAN",
                "name": span_data.get("name"),
                "startTime": span_data.get("start_time"),
                "endTime": span_data.get("end_time"),
                "status": span_data.get("status"),
                "metadata": span_data.get("attributes", {}),
                "version": "2.0.0",
            })

    return observations


# ─── CLI ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Observability Exporter")
    parser.add_argument("--trace", help="Start and end a trace span")
    parser.add_argument("--attributes", help="Comma-separated key=value attributes")
    parser.add_argument("--export-langfuse", action="store_true", help="Export in Langfuse format")
    parser.add_argument("--metrics", action="store_true", help="Show aggregated metrics")
    parser.add_argument("--status", action="store_true", help="Show observability status")

    args = parser.parse_args()

    if args.trace:
        tracer = get_tracer()
        attrs = {}
        if args.attributes:
            for pair in args.attributes.split(","):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    attrs[k.strip()] = v.strip()
        span = tracer.start_span(args.trace, attributes=attrs)
        print(f"Started span: {span.span_id} (trace: {span.trace_id})")
        tracer.end_span(span)
        sys.exit(0)

    if args.export_langfuse:
        observations = export_langfuse()
        print(json.dumps(observations, indent=2))
        sys.exit(0)

    if args.metrics:
        collector = MetricsCollector()
        summary = collector.get_summary()
        print(json.dumps(summary, indent=2))
        sys.exit(0)

    if args.status:
        tracer = get_tracer()
        metrics = tracer.get_metrics()
        metrics["trace_log"] = str(TRACE_LOG)
        print(json.dumps(metrics, indent=2))
        sys.exit(0)

    print("No action specified. Use --trace, --metrics, --export-langfuse, or --status")
