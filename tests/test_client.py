from __future__ import annotations

import json
import base64
import os
import tempfile
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from unittest.mock import patch

from codex_subscription.client import (
    CodexBackendError,
    CodexClientProfile,
    CodexResponse,
    CodexSubscriptionClient,
    image_to_url,
    parse_response_sse,
)
from codex_subscription.settings import VerifiedModelStore
from codex_subscription.responses_compat import ResponsesCompatibilityError


TOKEN_PAYLOAD = "eyJodHRwczovL2FwaS5vcGVuYWkuY29tL2F1dGgiOnsiY2hhdGdwdF9hY2NvdW50X2lkIjoiYWNjb3VudC0xMjMifX0"
TEST_TOKEN = f"header.{TOKEN_PAYLOAD}.signature"


class FakeAuth:
    def get_access_token(self, allow_login: bool = True) -> str:
        return TEST_TOKEN


class FakeHttpResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.closed = False

    def __enter__(self) -> FakeHttpResponse:
        return self

    def __exit__(self, *args: object) -> None:
        self.closed = True
        return None

    def read(self) -> bytes:
        return self.body

    def __iter__(self):
        return iter(self.body.splitlines(keepends=True))


def event(data: dict[str, object]) -> str:
    return f"data: {json.dumps(data)}"


class ClientTests(unittest.TestCase):
    def test_session_id_is_sent_only_on_inference(self) -> None:
        sid = uuid.uuid4()
        client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, session_id=sid)
        with patch.object(client, "_open_request", return_value=FakeHttpResponse(b"")) as opened:
            list(client.iter_response_events([{"role": "user", "content": "hi"}]))
            request = opened.call_args.args[0]
            self.assertEqual(request.get_header("Session-id"), str(sid))
            self.assertNotIn(str(sid), request.data.decode())
        with patch.object(client, "_read_request", return_value=b'{"models":[]}') as read:
            client.list_models()
            self.assertIsNone(read.call_args.args[0].get_header("Session-id"))

    def test_verified_model_is_account_scoped_and_does_not_replace_upstream_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = VerifiedModelStore(Path(directory) / "verified.json")
            client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, verified_models=store)
            with patch.object(CodexSubscriptionClient, "create_response", return_value=CodexResponse(text="OK", model="gpt-6-luna")) as generate:
                client.verify_model("gpt-6-luna", "high")
            generate.assert_called_once()
            self.assertEqual(store.models("another-account", client.backend_url), {})
            self.assertEqual(store.models("account-123", "https://another-backend.example"), {})
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)
            with patch.object(client, "_read_request", return_value=b'{"models": []}'):
                models = client.list_models()
            self.assertEqual([(m.slug, m.supported_reasoning_efforts) for m in models], [("gpt-6-luna", ("high",))])
            body = json.dumps({"models": [{"slug": "gpt-6-luna", "input_modalities": ["text", "image"], "supported_reasoning_levels": [{"effort": "medium"}, {"effort": "high"}]}]}).encode()
            with patch.object(client, "_read_request", return_value=body):
                models = client.list_models()
            self.assertEqual(len(models), 1)
            self.assertEqual(models[0].supported_reasoning_efforts, ("medium", "high"))
            self.assertEqual(models[0].input_modalities, ("text", "image"))

    def test_failed_or_substituted_model_is_never_registered(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = VerifiedModelStore(Path(directory) / "verified.json")
            client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, verified_models=store)
            for result in (CodexResponse(text="OK", model="other-model"), CodexResponse(text="", model="gpt-6-luna")):
                with patch.object(CodexSubscriptionClient, "create_response", return_value=result):
                    with self.assertRaises(CodexBackendError):
                        client.verify_model("gpt-6-luna", "high")
            with patch.object(CodexSubscriptionClient, "create_response", side_effect=CodexBackendError("failed")):
                with self.assertRaises(CodexBackendError):
                    client.verify_model("gpt-6-luna", "high")
            self.assertFalse(store.path.exists())

    def test_verified_vision_uses_pixels_and_survives_catalog_refresh(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = VerifiedModelStore(Path(directory) / "verified.json")
            client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, verified_models=store)
            with patch("codex_subscription.client.secrets.SystemRandom.shuffle"), patch.object(
                CodexSubscriptionClient, "create_response", return_value=CodexResponse(text="red, blue, green, yellow", model="gpt-6-luna")
            ) as request:
                client.verify_model("gpt-6-luna", "high", "image_input")
            content = request.call_args.kwargs["input_items"][0]["content"]
            self.assertNotIn("red", content[0]["text"])
            self.assertTrue(base64.b64decode(content[1]["image_url"].split(",", 1)[1]).startswith(b"\x89PNG"))
            with patch.object(client, "_read_request", return_value=b'{"models": []}'):
                model = client.list_models()[0]
            self.assertEqual(model.input_modalities, ("text", "image"))
            self.assertEqual(model.verified_capabilities, ("image_input",))
            self.assertEqual(store.capabilities("other", client.backend_url, model.slug), ())
            self.assertEqual(store.capabilities("account-123", "https://other.example", model.slug), ())
            # A later text-only probe must not erase already verified vision.
            store.record("account-123", client.backend_url, model.slug, "medium")
            self.assertEqual(store.capabilities("account-123", client.backend_url, model.slug), ("image_input",))

    def test_failed_vision_or_text_only_image_generation_never_enables_capability(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = VerifiedModelStore(Path(directory) / "verified.json")
            client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, verified_models=store)
            for capability in ("image_input", "image_generation"):
                with patch.object(CodexSubscriptionClient, "create_response", return_value=CodexResponse(text="I can create images", model="gpt-6-luna")):
                    with self.assertRaises(CodexBackendError):
                        client.verify_model("gpt-6-luna", "high", capability)
            self.assertFalse(store.path.exists())

    def test_image_generation_probe_requires_image_result_and_exact_model(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = VerifiedModelStore(Path(directory) / "verified.json")
            client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False, verified_models=store)
            image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jYw8AAAAASUVORK5CYII="
            response = CodexResponse(text="", model="gpt-6-luna", output_items=[{"type": "image_generation_call", "result": image}])
            with patch.object(CodexSubscriptionClient, "create_response", return_value=response) as request:
                client.verify_model("gpt-6-luna", "high", "image_generation")
            self.assertEqual(request.call_args.kwargs["tools"][0]["type"], "image_generation")
            self.assertEqual(store.capabilities("account-123", client.backend_url, "gpt-6-luna"), ("image_generation",))
            response.model = "other-model"
            with patch.object(CodexSubscriptionClient, "create_response", return_value=response):
                with self.assertRaises(CodexBackendError):
                    client.verify_model("gpt-6-sol", "high", "image_generation")
            self.assertNotIn("gpt-6-sol", store.models("account-123", client.backend_url))

    def test_parse_text_response(self) -> None:
        sse = "\n".join(
            [
                event(
                    {
                        "type": "response.output_item.done",
                        "item": {
                            "type": "message",
                            "content": [{"type": "output_text", "text": "OK"}],
                        },
                    }
                ),
                event(
                    {
                        "type": "response.completed",
                        "response": {
                            "id": "resp-123",
                            "model": "gpt-5.6-luna",
                            "output": [],
                            "usage": {
                                "input_tokens": 12,
                                "output_tokens": 3,
                                "total_tokens": 15,
                            },
                        },
                    }
                ),
            ]
        )
        response = parse_response_sse(sse)
        self.assertIsNotNone(response)
        assert response is not None
        self.assertEqual(response.text, "OK")
        self.assertEqual(response.tool_calls, [])
        self.assertEqual(response.response_id, "resp-123")
        self.assertEqual(response.model, "gpt-5.6-luna")
        assert response.usage is not None
        self.assertEqual(response.usage["total_tokens"], 15)

    def test_streaming_client_yields_each_upstream_event(self) -> None:
        body = (
            event({"type": "response.created", "response": {}})
            + "\n\n"
            + event({"type": "response.output_text.delta", "delta": "O"})
            + "\n\n"
            + event(
                {
                    "type": "response.completed",
                    "response": {"output": [], "usage": {"total_tokens": 1}},
                }
            )
            + "\n\n"
        ).encode()
        client = CodexSubscriptionClient(
            auth=FakeAuth(), allow_login=False  # type: ignore[arg-type]
        )
        with patch(
            "codex_subscription.client.urlopen", return_value=FakeHttpResponse(body)
        ):
            events = list(client.iter_response_events([]))

        self.assertEqual(
            [item["type"] for item in events],
            [
                "response.created",
                "response.output_text.delta",
                "response.completed",
            ],
        )

    def test_closing_event_iterator_closes_upstream_response(self) -> None:
        body = (
            event({"type": "response.created", "response": {}}) + "\n\n"
        ).encode()
        upstream = FakeHttpResponse(body)
        client = CodexSubscriptionClient(
            auth=FakeAuth(), allow_login=False  # type: ignore[arg-type]
        )
        with patch("codex_subscription.client.urlopen", return_value=upstream):
            stream = client.iter_response_events([])
            self.assertEqual(next(stream)["type"], "response.created")
            stream.close()

        self.assertTrue(upstream.closed)

    def test_parse_function_call(self) -> None:
        sse = "\n".join(
            [
                event(
                    {
                        "type": "response.output_item.done",
                        "item": {
                            "type": "function_call",
                            "call_id": "call-1",
                            "name": "local_time",
                            "arguments": '{"timezone":"Asia/Shanghai"}',
                        },
                    }
                ),
                event({"type": "response.completed", "response": {"output": []}}),
            ]
        )
        response = parse_response_sse(sse)
        self.assertIsNotNone(response)
        assert response is not None
        self.assertEqual(response.tool_calls[0].name, "local_time")
        self.assertEqual(response.tool_calls[0].arguments["timezone"], "Asia/Shanghai")

    def test_payload_contains_required_subscription_fields(self) -> None:
        client = CodexSubscriptionClient(
            model="test-model", reasoning_effort="medium", allow_login=False
        )
        payload = client._build_payload([], None, None, None)
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["instructions"], "")
        self.assertEqual(payload["reasoning"], {"effort": "medium"})
        self.assertFalse(payload["store"])
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["tools"], [])
        for field in ("include", "text", "tool_choice", "parallel_tool_calls"):
            self.assertNotIn(field, payload)

    def test_payload_rejects_untranslated_options_that_could_override_invariants(self) -> None:
        client = CodexSubscriptionClient(allow_login=False)

        with self.assertRaisesRegex(ResponsesCompatibilityError, "Unsafe.*model"):
            client._build_payload([], None, None, {"model": "other-model"})

    def test_system_shorthand_does_not_mutate_caller_input(self) -> None:
        client = CodexSubscriptionClient(allow_login=False)
        items = [{"type": "message", "role": "system", "content": "policy"}]
        payload = client._build_payload(items, None, None, None)
        self.assertEqual(payload["input"], [{"role": "system", "content": "policy"}])
        self.assertEqual(items[0]["type"], "message")

    @patch.dict(os.environ, {"CODEX_SUBSCRIPTION_CLIENT_VERSION": ""})
    def test_profile_and_models_are_self_contained(self) -> None:
        client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False)  # type: ignore[arg-type]
        response = {
            "models": [
                {
                    "slug": "gpt-5.6-luna",
                    "display_name": "GPT-5.6-Luna",
                    "description": "Fast model",
                    "default_reasoning_level": "medium",
                    "supported_reasoning_levels": [
                        {"effort": "low"},
                        {"effort": "medium"},
                    ],
                    "input_modalities": ["text", "image"],
                }
            ]
        }
        with patch.object(client, "_read_request", return_value=json.dumps(response).encode()) as read:
            models = client.list_models()

        request = read.call_args.args[0]
        self.assertIn("client_version=0.178.0", request.full_url)
        self.assertIn("codex-tui/0.178.0", request.get_header("User-agent"))
        self.assertEqual(models[0].slug, "gpt-5.6-luna")
        self.assertEqual(models[0].input_modalities, ("text", "image"))

    @patch.dict(os.environ, {"CODEX_SUBSCRIPTION_CLIENT_VERSION": "0.179.2"})
    def test_version_override_reaches_catalog_and_inference(self) -> None:
        client = CodexSubscriptionClient(auth=FakeAuth(), allow_login=False)
        with patch.object(client, "_read_request", return_value=b'{"models":[]}') as read:
            client.list_models()
        request = read.call_args.args[0]
        self.assertTrue(request.full_url.endswith("?client_version=0.179.2"))
        self.assertIn("codex-tui/0.179.2", request.get_header("User-agent"))
        headers = client._headers(TEST_TOKEN, "account-123", "text/event-stream")
        self.assertEqual(headers["User-Agent"], request.get_header("User-agent"))

    @patch.dict(os.environ, {"CODEX_SUBSCRIPTION_CLIENT_VERSION": "bad\r\nHeader: 1"})
    def test_invalid_version_rejected_unless_explicit_profile_supplied(self) -> None:
        with self.assertRaisesRegex(ValueError, "版本"):
            CodexSubscriptionClient()
        profile = CodexClientProfile(client_version="0.160.1", user_agent="custom")
        self.assertIs(CodexSubscriptionClient(client_profile=profile).client_profile, profile)

    def test_image_to_url_encodes_local_image(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pixel.png"
            path.write_bytes(b"\x89PNG\r\n\x1a\n")
            result = image_to_url(path)

        self.assertTrue(result.startswith("data:image/png;base64,"))

    def test_transport_error_is_retried(self) -> None:
        client = CodexSubscriptionClient(allow_login=False)
        request = urllib.request.Request("https://example.com")
        with (
            patch(
                "codex_subscription.client.urlopen",
                side_effect=[
                    urllib.error.URLError("temporary TLS failure"),
                    FakeHttpResponse(b"OK"),
                ],
            ) as urlopen,
            patch("codex_subscription.client.time.sleep") as sleep,
        ):
            result = client._read_request(request)

        self.assertEqual(result, b"OK")
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
