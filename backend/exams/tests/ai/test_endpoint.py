import json
from unittest import mock

from django.test import SimpleTestCase, override_settings

from exams.ai import auth, endpoint, foundry, llm

OPENAI = {"MODEL_PROVIDER": "openai", "FOUNDRY_ENDPOINT": "http://ollama:11434/v1/", "FOUNDRY_API_KEY": "sk-1"}
FOUNDRY = {"MODEL_PROVIDER": "foundry", "FOUNDRY_ENDPOINT": "https://x.example/", "FOUNDRY_AUTH": "key"}
BODY = {
    "messages": [{"role": "developer", "content": "be brief"}, {"role": "user", "content": "hi"}],
    "reasoning_effort": "low",
    "max_completion_tokens": 10,
}


@override_settings(**FOUNDRY)
class FoundryEndpointTests(SimpleTestCase):
    def test_urls_name_the_deployment_and_the_api_version(self):
        self.assertEqual(
            endpoint.chat_url("pdf"),
            "https://x.example/openai/deployments/pdf/chat/completions?api-version=2025-04-01-preview",
        )
        self.assertEqual(
            endpoint.embeddings_url("emb"),
            "https://x.example/openai/deployments/emb/embeddings?api-version=2024-10-21",
        )

    def test_bodies_are_left_alone(self):
        self.assertIs(endpoint.chat_body(BODY, "pdf"), BODY)
        self.assertEqual(endpoint.embeddings_body({"input": ["a"]}, "emb"), {"input": ["a"]})


@override_settings(**OPENAI)
class OpenAiEndpointTests(SimpleTestCase):
    def test_urls_hang_off_the_base_address(self):
        self.assertEqual(endpoint.chat_url("m"), "http://ollama:11434/v1/chat/completions")
        self.assertEqual(endpoint.embeddings_url("m"), "http://ollama:11434/v1/embeddings")

    def test_chat_body_carries_the_model_a_system_role_and_no_reasoning_effort(self):
        body = endpoint.chat_body(BODY, "llama3")
        self.assertEqual(body["model"], "llama3")
        self.assertEqual([message["role"] for message in body["messages"]], ["system", "user"])
        self.assertNotIn("reasoning_effort", body)
        self.assertEqual(body["max_completion_tokens"], 10)
        self.assertEqual(BODY["messages"][0]["role"], "developer")

    def test_embeddings_body_carries_the_model(self):
        self.assertEqual(endpoint.embeddings_body({"input": ["a"]}, "nomic"), {"input": ["a"], "model": "nomic"})

    def test_the_key_is_a_bearer_token(self):
        self.assertEqual(auth.headers(), {"Authorization": "Bearer sk-1", "Content-Type": "application/json"})

    def test_a_server_without_a_key_still_counts_as_configured(self):
        with override_settings(FOUNDRY_API_KEY=""):
            self.assertTrue(auth.is_configured())
        with override_settings(FOUNDRY_ENDPOINT=""):
            self.assertFalse(auth.is_configured())

    def test_a_chat_call_sends_the_openai_request(self):
        answer = {
            "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }
        with mock.patch.object(llm.retry, "post_json", return_value=json.dumps(answer)) as post:
            llm.post("llama3", llm.request_body("sys", [llm.text_part("hi")], {}, "low", 100))
        url, body, headers = post.call_args.args[:3]
        self.assertEqual(url, "http://ollama:11434/v1/chat/completions")
        self.assertEqual((body["model"], headers["Authorization"]), ("llama3", "Bearer sk-1"))

    @override_settings(FOUNDRY_EMBEDDINGS_DEPLOYMENT="nomic")
    def test_an_embeddings_call_sends_the_openai_request(self):
        answer = {"data": [{"index": 0, "embedding": [1.0, 0.0]}]}
        with mock.patch.object(foundry.retry, "post_json", return_value=json.dumps(answer)) as post:
            foundry.post_batch(["a"])
        self.assertEqual(post.call_args.args[0], "http://ollama:11434/v1/embeddings")
        self.assertEqual(post.call_args.args[1], {"input": ["a"], "model": "nomic"})
