from unittest import mock

from django.test import SimpleTestCase

from exams.ai import llm, tracing


class TracingTests(SimpleTestCase):
    def test_without_the_package_a_span_is_a_no_op(self):
        with mock.patch.object(tracing, "trace", None):
            with tracing.span("certprepper.stage.x", job="j1") as current:
                self.assertIsNone(current)

    def test_a_span_carries_its_attributes(self):
        fake = mock.MagicMock()
        current = fake.get_tracer.return_value.start_as_current_span.return_value.__enter__.return_value
        with mock.patch.object(tracing, "trace", fake):
            with tracing.span("certprepper.stage.x", job="j1"):
                pass
        fake.get_tracer.return_value.start_as_current_span.assert_called_once_with("certprepper.stage.x")
        current.set_attribute.assert_called_once_with("job", "j1")

    def test_usage_goes_on_the_span_as_gen_ai_tokens(self):
        current = mock.Mock()
        tracing.record_usage(current, llm.Usage(12, 5))
        current.set_attribute.assert_any_call("gen_ai.usage.input_tokens", 12)
        current.set_attribute.assert_any_call("gen_ai.usage.output_tokens", 5)

    def test_usage_on_no_span_does_nothing(self):
        tracing.record_usage(None, llm.Usage(1, 1))
