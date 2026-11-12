"""OpenTelemetry spans that do nothing where the package is missing (only the hosted agent image has it)."""

from contextlib import contextmanager

try:
    from opentelemetry import trace
except ImportError:
    trace = None


@contextmanager
def span(name, **attributes):
    if trace is None:
        yield None
        return
    with trace.get_tracer("certprepper").start_as_current_span(name) as current:
        for key, value in attributes.items():
            current.set_attribute(key, value)
        yield current


def record_usage(current, usage):
    if current is not None:
        current.set_attribute("gen_ai.usage.input_tokens", usage.prompt)
        current.set_attribute("gen_ai.usage.output_tokens", usage.completion)
