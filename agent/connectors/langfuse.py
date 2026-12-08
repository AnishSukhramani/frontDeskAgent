import base64
import json
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from opentelemetry import context, trace

from config import Settings
from logging_setup import redact

logger = logging.getLogger(__name__)


class _SilentSpan:
    def set_attribute(self, key: str, value: Any) -> None:
        return None

    def end(self) -> None:
        return None


@dataclass
class CallTrace:
    provider: Any = None
    span: Any = None
    token: object = None
    trace_id: str = ""
    closed: bool = False

    @classmethod
    def disabled(cls) -> "CallTrace":
        return cls()

    def finish(self, *, outcome: str, tool_errors: int, started_at: datetime, runtime: str) -> None:
        if self.closed:
            return
        self.closed = True
        if self.span is None or self.provider is None:
            return
        label = outcome or "abandoned"
        duration = max((datetime.now(UTC) - started_at).total_seconds(), 0)
        try:
            self.span.set_attribute("outcome", label)
            self.span.set_attribute("tool_error_count", tool_errors)
            self.span.set_attribute("call_duration_seconds", duration)
            self.span.set_attribute("langfuse.trace.tags", [runtime, label])
            self.span.end()
            if self.token is not None:
                context.detach(self.token)
            self.provider.force_flush()
        except Exception as exc:
            logger.error("langfuse flush failed: %s", type(exc).__name__)


def tracing_enabled(settings: Settings) -> bool:
    public_key = _secret_text(settings.langfuse_public_key)
    secret_key = _secret_text(settings.langfuse_secret_key)
    if not public_key or not secret_key:
        return False
    return not (_is_placeholder(public_key) or _is_placeholder(secret_key))


def setup_call_trace(settings: Settings, session_id: str) -> CallTrace:
    if not tracing_enabled(settings):
        logger.info("langfuse tracing is off")
        return CallTrace.disabled()
    try:
        return _start_trace(settings, session_id)
    except Exception as exc:
        logger.error("langfuse setup failed: %s", type(exc).__name__)
        return CallTrace.disabled()


def _start_trace(settings: Settings, session_id: str) -> CallTrace:
    from livekit.agents.telemetry import set_tracer_provider
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    public_key = _secret_text(settings.langfuse_public_key)
    secret_key = _secret_text(settings.langfuse_secret_key)
    host = _host(settings)
    basic = base64.b64encode(f"{public_key}:{secret_key}".encode()).decode()
    os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = f"{host}/api/public/otel"
    os.environ["OTEL_EXPORTER_OTLP_HEADERS"] = f"Authorization=Basic {basic},x-langfuse-ingestion-version=4"
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    set_tracer_provider(
        provider,
        metadata={
            "langfuse.session.id": session_id,
            "langfuse.trace.name": f"call:{session_id}",
            "langfuse.trace.tags": [settings.runtime],
        },
    )
    tracer = trace.get_tracer("frontdesk")
    span = tracer.start_span(f"call:{session_id}")
    span.set_attribute("runtime", settings.runtime)
    span.set_attribute("model", settings.gpt_live_model)
    span.set_attribute("session_id", session_id)
    token = context.attach(trace.set_span_in_context(span))
    trace_id = format(span.get_span_context().trace_id, "032x")
    return CallTrace(provider=provider, span=span, token=token, trace_id=trace_id)


@contextmanager
def tool_span(name: str, arguments: dict[str, Any]) -> Iterator[Any]:
    span: Any = _SilentSpan()
    opened = None
    try:
        tracer = trace.get_tracer("frontdesk.tools")
        opened = tracer.start_as_current_span(f"tool.{name}")
        span = opened.__enter__()
        safe_arguments = redact(json.dumps(arguments, default=str, ensure_ascii=True))
        span.set_attribute("tool.name", name)
        span.set_attribute("tool.arguments", safe_arguments[:2000])
    except Exception as exc:
        logger.error("tool span setup failed: %s", type(exc).__name__)
        span = _SilentSpan()
        opened = None
    try:
        yield span
    except Exception as exc:
        try:
            span.set_attribute("tool.error", type(exc).__name__)
        except Exception:
            logger.error("tool span error attribute failed")
        raise
    finally:
        if opened is not None:
            try:
                opened.__exit__(None, None, None)
            except Exception as exc:
                logger.error("tool span close failed: %s", type(exc).__name__)


def _secret_text(value: Any) -> str:
    if value is None:
        return ""
    raw = value.get_secret_value() if hasattr(value, "get_secret_value") else str(value)
    return raw.strip()


def _is_placeholder(value: str) -> bool:
    return "changeme" in value.casefold()


def _host(settings: Settings) -> str:
    host = (settings.langfuse_host or "").strip().rstrip("/")
    if not host.startswith("http"):
        return "https://cloud.langfuse.com"
    return host
