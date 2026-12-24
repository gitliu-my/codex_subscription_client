from __future__ import annotations

import base64
import json
import threading
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from codex_subscription.api_keys import ApiKeyStore, MemorySecretStore
from codex_subscription.client import (
    CodexBackendError,
    CodexResponse,
    CodexSubscriptionClient,
    SubscriptionModel,
    ToolCall,
)
from codex_subscription.server import (
    SubscriptionApi,
    SubscriptionApiServer,
    _chat_completion_body,
    _chat_messages_to_input,
    _chat_sse_event_stream,
    _normalize_chat_tools,
    _normalize_responses_input,
    _responses_body,
)


class _NoopClient:
    def list_models(self):
        return []


class _BlockingModelsClient:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def list_models(self):
        self.started.set()
        self.release.wait(timeout=2)
        return []


class _PolicyClient:
    model = "gpt-5.6-luna"
    reasoning_effort = "low"

    def list_models(self):
        return [
            SubscriptionModel(
                slug=slug,
                display_name=slug,
                description="",
                default_reasoning_effort="low",
                supported_reasoning_efforts=("low", "medium"),
                input_modalities=("text",),
            )
            for slug in ("gpt-5.6-luna", "gpt-5.6-sol")
        ]


class ImageGenerationTests(unittest.TestCase):
    PNG = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
        "+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        keys = ApiKeyStore(Path(directory.name) / "keys.db", MemorySecretStore())
        _, self.key = keys.create("image", {"default-model": ["low"], "other": ["high"]})
        client = CodexSubscriptionClient(
            model="default-model", reasoning_effort="low", allow_login=False
        )
        self.server = SubscriptionApiServer(
            ("127.0.0.1", 0), client, api_keys=keys,
            max_concurrency=1, queue_timeout_seconds=0,
        )
        thread = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        upstream = patch.object(CodexSubscriptionClient, "_stream_authenticated", autospec=True)
        self.send = upstream.start()
        self.addCleanup(upstream.stop)
        self.send.return_value = self.events(self.PNG)

    @staticmethod
    def events(image):
        return [
            {"type": "response.output_item.done", "item": {"type": "reasoning"}},
            {"type": "response.output_item.done", "item": {
                "type": "image_generation_call", "result": image,
                "status": "completed", "revised_prompt": "a blue circle",
            }},
            {"type": "response.completed", "response": {}},
        ]

    def post(self, body, status=200, *, authorized=True):
        headers = {"Content-Type": "application/json"}
        if authorized:
            headers["Authorization"] = f"Bearer {self.key}"
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.server.server_port}/v1/images/generations",
            data=json.dumps(body).encode(), headers=headers,
        )
        try:
            response = urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            result = json.load(response)
            self.assertEqual(response.status, status, result)
            if status != 200:
                self.assertTrue(result["error"]["message"])
            return result

    def test_siri_relay_shape_and_forced_tool(self) -> None:
        body = self.post({"model": "default-model", "prompt": "画一个蓝色的圆"})
        self.assertIsInstance(body["created"], int)
        self.assertEqual(body["data"], [
            {"b64_json": self.PNG, "revised_prompt": "a blue circle"}
        ])
        payload = self.send.call_args.args[1]
        self.assertEqual(payload["model"], "default-model")
        self.assertEqual(payload["input"][0]["content"][0]["text"], "画一个蓝色的圆")
        self.assertEqual(payload["tool_choice"], {"type": "image_generation"})
        self.assertFalse(payload["parallel_tool_calls"])
        self.assertFalse(payload["store"])
        self.assertEqual(payload["tools"], [{"type": "image_generation", "output_format": "png"}])

    def test_options_and_model_override(self) -> None:
        for fmt, header in [("jpeg", b"\xff\xd8\xff"), ("webp", b"RIFF1234WEBP")]:
            with self.subTest(fmt=fmt):
                image = base64.b64encode(header + b"test").decode()
                self.send.return_value = self.events(image)
                opts = dict(size="1536x1024", quality="low", output_format=fmt,
                            output_compression=80, background="opaque")
                result = self.post(dict(prompt="a", model="other", reasoning_effort="high",
                                        response_format="b64_json", n=1, stream=False, **opts))
                self.assertEqual(result["data"][0]["b64_json"], image)
                payload = self.send.call_args.args[1]
                self.assertEqual(payload["tools"], [{"type": "image_generation", **opts}])
                self.assertEqual(payload["model"], "other")
                self.assertEqual(payload["reasoning"]["effort"], "high")

    def test_auth_policy_and_capacity_precede_upstream(self) -> None:
        self.post({"prompt": "test"}, 401, authorized=False)
        self.post({"prompt": "test", "model": "denied"}, 403)
        self.post({"prompt": "test", "reasoning_effort": "high"}, 403)
        with self.server.request_slots:
            self.post({"prompt": "test"}, 429)
        self.send.assert_not_called()

    def test_invalid_parameters_do_not_invoke_model(self) -> None:
        for options in (
            {"prompt": " "}, {"prompt": []}, {"model": 42}, {"stream": True},
            {"response_format": "url"}, {"n": 2}, {"n": True}, {"size": "64x64"},
            {"quality": "hd"}, {"output_format": "gif"}, {"output_compression": 10},
            {"output_format": "jpeg", "background": "transparent"},
            {"output_format": "webp", "output_compression": 101}, {"tools": []},
        ):
            with self.subTest(options=options):
                self.post({"prompt": "test", **options}, 400)
        self.post({}, 400)
        self.send.assert_not_called()

    def test_missing_or_invalid_image_is_a_gateway_error(self) -> None:
        for image in (None, "", "bad base64", "YWJj"):
            self.send.return_value = self.events(image)
            self.post({"prompt": "test"}, 502)
        self.send.return_value = [{"type": "response.completed", "response": {}}]
        self.post({"prompt": "test"}, 502)
        self.send.return_value = self.events(self.PNG)
        self.assertEqual(self.post({"prompt": "test"})["data"][0]["b64_json"], self.PNG)


class AgentGatewayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            CodexSubscriptionClient(model="default", reasoning_effort="low", allow_login=False),
            api_key="a" * 32,
        )
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        mock = patch.object(CodexSubscriptionClient, "_stream_authenticated")
        self.send = mock.start()
        self.addCleanup(mock.stop)
        self.send.side_effect = lambda payload: iter([
            {"type": "response.output_text.delta", "delta": "  ok\n"},
            {"type": "response.completed", "response": {"usage": {"total_tokens": 7}}},
        ])
        self.messages = [
            {"role": "system", "content": "  policy\n"},
            {"role": "user", "content": "ask"},
            {"role": "developer", "content": [
                {"type": "text", "text": "rule A"}, {"type": "text", "text": "\nrule B"},
            ]},
            {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function",
                "function": {"name": "lookup", "arguments": '{ "k": "v" }'},
            }]},
            {"role": "tool", "tool_call_id": "call_1", "content": "  result\n"},
            {"role": "system", "content": "last"},
        ]
        self.tools = [{"type": "function", "function": {
            "name": "lookup", "strict": True, "description": "Lookup",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        }}]

    def post(self, body, route="chat/completions", status=200):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.server.server_port}/v1/{route}",
            data=json.dumps(body).encode(),
            headers={"Authorization": "Bearer " + "a" * 32, "Content-Type": "application/json"},
        )
        try:
            response = urllib.request.urlopen(request, timeout=3)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            data = response.read().decode()
            self.assertEqual(response.status, status, data)
            return response.headers.get("X-Csub-Ignored-Request-Fields"), data

    def test_chat_json_and_sse_preserve_policy_tools_and_controls(self) -> None:
        named = {"type": "function", "function": {"name": "lookup"}}
        flat = {"type": "function", "name": "lookup"}
        subset = {"type": "allowed_tools", "allowed_tools": {"mode": "required", "tools": [named]}}
        schema = {"name": "answer", "schema": {"type": "object"}, "strict": False}
        for choice, expected in (
            ("none", "none"), ("auto", "auto"), ("required", "required"), (named, flat),
            (subset, {"type": "allowed_tools", "mode": "required", "tools": [flat]}),
        ):
            for stream in (False, True):
                with self.subTest(choice=choice, stream=stream):
                    body = {
                        "messages": self.messages, "tools": self.tools, "tool_choice": choice,
                        "parallel_tool_calls": False, "stream": stream,
                        "model": "test", "reasoning_effort": "high", "verbosity": "low",
                        "service_tier": "auto", "prompt_cache_key": "test-cache",
                        "response_format": {"type": "json_schema", "json_schema": schema},
                        "max_tokens": 100, "temperature": 0,
                    }
                    if stream:
                        body["stream_options"] = {"include_usage": True}
                    ignored, data = self.post(body)
                    self.assertEqual(ignored, "max_tokens, temperature")
                    if stream:
                        self.assertIn('"total_tokens": 7', data)
                        self.assertIn("[DONE]", data)
                    else:
                        self.assertEqual(json.loads(data)["choices"][0]["message"]["content"], "  ok\n")
                    payload = self.send.call_args.args[0]
                    self.assertEqual(payload["instructions"], "")
                    self.assertEqual(payload["input"], [
                        {"role": "system",
                         "content": [{"type": "input_text", "text": "  policy\n"}]},
                        {"role": "user", "type": "message",
                         "content": [{"type": "input_text", "text": "ask"}]},
                        {"role": "developer", "type": "message", "content": [
                            {"type": "input_text", "text": "rule A"},
                            {"type": "input_text", "text": "\nrule B"},
                        ]},
                        {"type": "function_call", "call_id": "call_1", "name": "lookup",
                         "arguments": '{ "k": "v" }'},
                        {"type": "function_call_output", "call_id": "call_1", "output": "  result\n"},
                        {"role": "system",
                         "content": [{"type": "input_text", "text": "last"}]},
                    ])
                    self.assertEqual(payload["tools"], [{"type": "function", **self.tools[0]["function"]}])
                    self.assertEqual(payload["tool_choice"], expected)
                    self.assertIs(payload["parallel_tool_calls"], False)
                    self.assertEqual(payload["reasoning"], {"effort": "high"})
                    self.assertEqual(payload["model"], "test")
                    self.assertEqual(payload["text"], {
                        "verbosity": "low", "format": {"type": "json_schema", **schema},
                    })
                    self.assertEqual(payload["prompt_cache_key"], "test-cache")
                    self.assertEqual(payload["service_tier"], "auto")
                    for key in ("temperature", "max_tokens", "stream_options", "include"):
                        self.assertNotIn(key, payload)

    def test_both_routes_leave_unspecified_controls_to_backend(self) -> None:
        for stream in (False, True):
            for route, inputs in (
                ("chat/completions", {"messages": [{"role": "user", "content": "hi"}]}),
                ("responses", {"input": "hi"}),
            ):
                with self.subTest(route=route, stream=stream):
                    ignored, _ = self.post(dict(inputs, stream=stream), route)
                    self.assertIsNone(ignored)
                    self.assertEqual(self.send.call_args.args[0], {
                        "model": "default", "instructions": "", "tools": [],
                        "input": [{"type": "message", "role": "user",
                                   "content": [{"type": "input_text", "text": "hi"}]}],
                        "stream": True, "store": False, "reasoning": {"effort": "low"},
                    })

    def test_responses_explicit_policy_and_controls_are_not_augmented(self) -> None:
        body = {
            "instructions": "  exact\n", "input": [{"role": "developer", "content": "policy"}],
            "tools": [{"type": "function", "name": "lookup", "strict": False}],
            "tool_choice": "none", "parallel_tool_calls": True, "include": [],
            "reasoning": {"effort": "medium", "summary": "auto"}, "text": {"verbosity": "high"},
        }
        for stream in (False, True):
            with self.subTest(stream=stream):
                self.post(dict(body, stream=stream), "responses")
                self.assertEqual(self.send.call_args.args[0], {
                    **body, "store": False, "stream": True, "model": "default",
                })

    def test_system_input_uses_backend_shorthand_without_changing_role_or_order(self) -> None:
        parts = [{"type": "input_text", "text": "  one"}, {"type": "input_text", "text": "\ntwo"}]
        items = [
            {"type": "message", "role": "system", "content": parts},
            {"type": "message", "role": "developer", "content": "keep"},
            {"role": "system", "content": "already short"},
            {"role": "user", "content": "hello"},
        ]
        for stream in (False, True):
            self.post({"stream": stream, "instructions": "explicit", "input": items}, "responses")
            payload = self.send.call_args.args[0]
            self.assertEqual(payload["instructions"], "explicit")
            self.assertEqual(payload["input"], [{"role": "system", "content": parts}, *items[1:]])

    def test_chat_rejects_unrepresentable_controls_before_upstream(self) -> None:
        for overrides in (
            {"tool_choice": "invalid"}, {"tool_choice": "required", "tools": []},
            {"tool_choice": {"type": "function", "function": {"name": "other"}}},
            {"tool_choice": {"type": "allowed_tools", "allowed_tools": {"mode": "auto", "tools": []}}},
            {"tools": [{"type": "function", "function": {"name": "x", "strict": "false"}}]},
            {"parallel_tool_calls": "false"}, {"stream_options": {"include_usage": 1}},
            {"response_format": {"type": "json_schema"}}, {"instructions": "not a Chat field"},
            {"function_call": "none"}, {"store": True}, {"n": 2}, {"unknown": 1},
        ):
            for stream in (False, True):
                with self.subTest(overrides=overrides, stream=stream):
                    _, data = self.post({
                        "stream": stream, "tools": self.tools,
                        "messages": self.messages, **overrides,
                    }, status=400)
                    self.assertEqual(json.loads(data)["error"]["type"], "invalid_request_error")
        self.send.assert_not_called()

    def test_chat_preserves_raw_tool_arguments_in_both_modes(self) -> None:
        raw = '{  "key" : "文字" }\n'
        call = {"type": "function_call", "name": "lookup", "arguments": raw, "call_id": "c1"}
        self.send.side_effect = lambda payload: iter([
            {"type": "response.output_item.done", "item": call, "output_index": 0},
            {"type": "response.completed", "response": {"output": [call]}},
        ])
        body = {"messages": self.messages[:2], "tools": self.tools}
        _, data = self.post(body)
        choice = json.loads(data)["choices"][0]
        self.assertEqual(choice["finish_reason"], "tool_calls")
        self.assertEqual(choice["message"]["tool_calls"][0]["function"]["arguments"], raw)
        _, data = self.post(dict(body, stream=True))
        chunks = [json.loads(line[6:]) for line in data.splitlines() if line.startswith("data: {")]
        calls = [tool for chunk in chunks
                 for tool in chunk["choices"][0]["delta"].get("tool_calls", [])]
        self.assertEqual("".join(t["function"]["arguments"] for t in calls), raw)

    def test_final_only_call_and_already_streamed_call_are_each_delivered_once(self) -> None:
        first = {"type": "function_call", "name": "lookup", "call_id": "c1", "arguments": "{}"}
        last = {**first, "call_id": "c2", "arguments": '{"v":2}'}
        self.send.side_effect = lambda payload: iter([
            {"type": "response.output_item.added", "item": first, "output_index": 0},
            {"type": "response.function_call_arguments.delta", "delta": "{}", "output_index": 0},
            {"type": "response.output_item.done", "item": first, "output_index": 0},
            {"type": "response.completed", "response": {"output": [first, last]}},
        ])
        body = {"messages": self.messages[:2], "tools": self.tools, "parallel_tool_calls": True}
        _, data = self.post(body)
        calls = json.loads(data)["choices"][0]["message"]["tool_calls"]
        self.assertEqual([call["id"] for call in calls], ["c1", "c2"])
        _, data = self.post(dict(body, stream=True))
        chunks = [json.loads(line[6:]) for line in data.splitlines() if line.startswith("data: {")]
        calls = [tool for chunk in chunks
                 for tool in chunk["choices"][0]["delta"].get("tool_calls", [])]
        self.assertEqual([call["id"] for call in calls if "id" in call], ["c1", "c2"])
        self.assertEqual("".join(t["function"]["arguments"] for t in calls), '{}{"v":2}')
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"], "tool_calls")
        self.assertIs(self.send.call_args.args[0]["parallel_tool_calls"], True)

    def test_chat_does_not_send_success_before_upstream_starts(self) -> None:
        self.send.side_effect = CodexBackendError("unavailable")
        body = {"messages": self.messages[:2], "stream": True}
        _, data = self.post(body, status=502)
        self.assertEqual(json.loads(data)["error"]["message"], "unavailable")
        self.send.side_effect = lambda payload: iter([{"type": "response.created"}])
        _, data = self.post(body)
        self.assertIn('"type": "error"', data)
        self.assertNotIn("[DONE]", data)
        self.assertNotIn('"finish_reason": "stop"', data)


class ServerTests(unittest.TestCase):
    def test_application_keys_are_independent_from_control_key(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            keys = ApiKeyStore(
                Path(directory) / "api_keys.db", MemorySecretStore()
            )
            control_key = "control-local-api-key-1234567890"
            keys.ensure_legacy_key(control_key)
            app_record, app_key = keys.create("agent-a")
            server = SubscriptionApiServer(
                ("127.0.0.1", 0),
                _NoopClient(),
                api_key=control_key,
                api_keys=keys,
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{server.server_port}"
                request = urllib.request.Request(
                    f"{base_url}/v1/models",
                    headers={"Authorization": f"Bearer {app_key}"},
                )
                with urllib.request.urlopen(request) as response:
                    self.assertEqual(response.status, 200)

                control_request = urllib.request.Request(
                    f"{base_url}/__csub/status",
                    headers={"Authorization": f"Bearer {app_key}"},
                )
                with self.assertRaises(urllib.error.HTTPError) as context:
                    urllib.request.urlopen(control_request)
                self.assertEqual(context.exception.code, 401)
                context.exception.close()

                keys.set_enabled(app_record.id, False)
                with self.assertRaises(urllib.error.HTTPError) as context:
                    urllib.request.urlopen(request)
                self.assertEqual(context.exception.code, 401)
                context.exception.close()
                # Catalog/control traffic is not inference usage.
                self.assertEqual(keys.get(app_record.id).request_count, 0)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_application_key_policy_filters_models_and_rejects_requests(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            keys = ApiKeyStore(
                Path(directory) / "api_keys.db", MemorySecretStore()
            )
            _, app_key = keys.create(
                "restricted-agent", {"gpt-5.6-luna": ["low"]}
            )
            server = SubscriptionApiServer(
                ("127.0.0.1", 0),
                _PolicyClient(),
                api_key="control-local-api-key-1234567890",
                api_keys=keys,
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{server.server_port}"
                models_request = urllib.request.Request(
                    f"{base_url}/v1/models",
                    headers={"Authorization": f"Bearer {app_key}"},
                )
                with urllib.request.urlopen(models_request) as response:
                    models = json.load(response)
                self.assertEqual(
                    [item["id"] for item in models["data"]],
                    ["gpt-5.6-luna"],
                )

                denied_requests = (
                    (
                        "/v1/responses",
                        {
                            "model": "gpt-5.6-sol",
                            "reasoning": {"effort": "low"},
                            "input": "hello",
                        },
                        "model gpt-5.6-sol",
                    ),
                    (
                        "/v1/chat/completions",
                        {
                            "model": "gpt-5.6-luna",
                            "reasoning_effort": "medium",
                            "messages": [{"role": "user", "content": "hello"}],
                        },
                        "reasoning effort medium",
                    ),
                )
                for path, body, message in denied_requests:
                    request = urllib.request.Request(
                        f"{base_url}{path}",
                        data=json.dumps(body).encode(),
                        headers={
                            "Authorization": f"Bearer {app_key}",
                            "Content-Type": "application/json",
                        },
                    )
                    with self.assertRaises(urllib.error.HTTPError) as context:
                        urllib.request.urlopen(request)
                    self.assertEqual(context.exception.code, 403)
                    error = json.loads(context.exception.read())
                    self.assertIn(message, error["error"]["message"])
                    context.exception.close()
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_server_rejects_non_loopback_bind_and_short_key(self) -> None:
        with self.assertRaisesRegex(ValueError, "only bind"):
            SubscriptionApiServer(("0.0.0.0", 0), _NoopClient())
        with self.assertRaisesRegex(ValueError, "at least 24"):
            SubscriptionApiServer(
                ("127.0.0.1", 0), _NoopClient(), api_key="too-short"
            )

    def test_options_supports_browser_extension_preflight(self) -> None:
        server = SubscriptionApiServer(
            ("127.0.0.1", 0), _NoopClient(), api_key="a" * 32
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
                method="OPTIONS",
                headers={"Origin": "chrome-extension://extension-id"},
            )
            with urllib.request.urlopen(request) as response:
                self.assertEqual(response.status, 204)
                self.assertEqual(
                    response.headers["Access-Control-Allow-Origin"],
                    "chrome-extension://extension-id",
                )
                self.assertIn(
                    "Authorization", response.headers["Access-Control-Allow-Headers"]
                )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_web_page_origin_is_rejected(self) -> None:
        server = SubscriptionApiServer(
            ("127.0.0.1", 0), _NoopClient(), api_key="a" * 32
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/chat/completions",
                method="OPTIONS",
                headers={"Origin": "https://example.invalid"},
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(request)
            self.assertEqual(context.exception.code, 403)
            self.assertIsNone(
                context.exception.headers.get("Access-Control-Allow-Origin")
            )
            context.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_api_key_is_always_required_but_health_is_public(self) -> None:
        server = SubscriptionApiServer(("127.0.0.1", 0), _NoopClient())
        self.assertGreaterEqual(len(server.api_key), 32)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}"
            with urllib.request.urlopen(f"{base_url}/health") as response:
                self.assertEqual(response.status, 200)
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(f"{base_url}/v1/models")
            self.assertEqual(context.exception.code, 401)
            context.exception.close()

            request = urllib.request.Request(
                f"{base_url}/v1/models",
                headers={"Authorization": f"Bearer {server.api_key}"},
            )
            with urllib.request.urlopen(request) as response:
                self.assertEqual(response.status, 200)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_responses_string_input_is_normalized(self) -> None:
        items = _normalize_responses_input("hello")
        self.assertEqual(items[0]["role"], "user")
        self.assertEqual(items[0]["content"][0]["text"], "hello")

    def test_chat_messages_support_system_text_and_images(self) -> None:
        items = _chat_messages_to_input(
            [
                {"role": "system", "content": "Be concise."},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "What is this?"},
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/png;base64,AA=="},
                        },
                    ],
                },
            ]
        )
        self.assertEqual(items[0]["role"], "system")
        self.assertEqual(items[0]["content"], [{"type": "input_text", "text": "Be concise."}])
        self.assertEqual(items[1]["content"][1]["type"], "input_image")

    def test_tool_output_preserves_text_parts_without_inserting_separators(self) -> None:
        items = _chat_messages_to_input([{
            "role": "tool", "tool_call_id": "call_1",
            "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
        }])
        self.assertEqual(items[0]["output"], [
            {"type": "input_text", "text": "a"}, {"type": "input_text", "text": "b"},
        ])

    def test_chat_tools_are_converted_to_responses_shape(self) -> None:
        tools = _normalize_chat_tools(
            [
                {
                    "type": "function",
                    "function": {
                        "name": "local_time",
                        "description": "Get time",
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
            ]
        )
        assert tools is not None
        self.assertEqual(tools[0]["name"], "local_time")
        self.assertIs(tools[0]["strict"], False)
        self.assertNotIn("function", tools[0])

    def test_response_shapes_include_text_and_tool_calls(self) -> None:
        response = CodexResponse(
            text="OK",
            tool_calls=[ToolCall("call-1", "local_time", {"timezone": "UTC"})],
            output_items=[],
            usage={"input_tokens": 5, "output_tokens": 2, "total_tokens": 7},
        )
        responses_body = _responses_body(response, "gpt-5.6-luna")
        chat_body = _chat_completion_body(response, "gpt-5.6-luna")

        self.assertEqual(responses_body["output_text"], "OK")
        self.assertEqual(chat_body["choices"][0]["finish_reason"], "tool_calls")
        self.assertEqual(
            chat_body["choices"][0]["message"]["tool_calls"][0]["function"]["name"],
            "local_time",
        )
        self.assertEqual(responses_body["usage"]["total_tokens"], 7)
        self.assertEqual(chat_body["usage"]["prompt_tokens"], 5)

    def test_responses_shape_preserves_generated_image_output(self) -> None:
        result = CodexResponse(
            text="图片如下",
            output_items=[
                {
                    "type": "image_generation_call",
                    "id": "image-1",
                    "result": "aW1hZ2U=",
                }
            ],
            response_id="resp-image",
            model="gpt-test",
        )

        response = _responses_body(result, "gpt-test")

        self.assertEqual(response["output"][0]["type"], "image_generation_call")
        self.assertEqual(response["output"][0]["result"], "aW1hZ2U=")

    def test_responses_parameters_are_translated_for_upstream(self) -> None:
        api = SubscriptionApi(CodexSubscriptionClient(allow_login=False))
        with patch.object(
            CodexSubscriptionClient,
            "create_response",
            return_value=CodexResponse(text="OK"),
        ) as create_response:
            api.responses(
                {
                    "model": "gpt-test",
                    "input": "hello",
                    "stream": False,
                    "max_output_tokens": 200,
                    "tool_choice": "required",
                    "parallel_tool_calls": False,
                    "reasoning": {"effort": "high", "summary": "detailed"},
                }
            )

        extra = create_response.call_args.kwargs["extra_body"]
        self.assertNotIn("max_output_tokens", extra)
        self.assertEqual(extra["tool_choice"], "required")
        self.assertFalse(extra["parallel_tool_calls"])
        self.assertEqual(extra["reasoning"]["summary"], "detailed")
        self.assertNotIn("stream", extra)

    def test_pi_responses_preserve_agent_policy_and_tool_loop(self) -> None:
        api = SubscriptionApi(CodexSubscriptionClient(allow_login=False))
        tool = {"type": "function", "name": "write", "parameters": {"type": "object"}}
        call = {"type": "function_call", "call_id": "call_1", "name": "write",
                "arguments": '{"path":"probe.txt"}'}
        result = {"type": "function_call_output", "call_id": "call_1", "output": "OK"}
        for role in ("developer", "system"):
            with self.subTest(role=role):
                items = [{"role": role, "content": "Only edit the sandbox."},
                         {"role": "user", "content": "Create probe.txt."}]
                body = {"input": items, "tools": [tool], "stream": True,
                        "reasoning": {"effort": "high"}, "max_output_tokens": 32000}
                event = {"type": "response.output_item.done", "item": call}
                with patch.object(CodexSubscriptionClient, "_stream_authenticated",
                                  return_value=iter([event])) as backend:
                    self.assertEqual(list(api.responses_stream(body)), [event])
                    payload = backend.call_args.args[0]
                    self.assertEqual(payload["instructions"], "")
                    self.assertEqual(payload["input"], items)
                    self.assertEqual(payload["tools"], [tool])
                    self.assertNotIn("tool_choice", payload)
                    self.assertNotIn("parallel_tool_calls", payload)
                followup = [*items, call, result]
                with patch.object(CodexSubscriptionClient, "_stream_authenticated",
                                  return_value=iter([])) as backend:
                    list(api.responses_stream(dict(body, instructions="", input=followup)))
                    payload = backend.call_args.args[0]
                    self.assertEqual(payload["instructions"], "")
                    self.assertEqual(payload["input"], followup)

    def test_dsh_like_responses_request_succeeds_through_fake_backend(self) -> None:
        captured_payloads: list[dict[str, object]] = []
        output = [
            {
                "type": "reasoning",
                "summary": [{"type": "summary_text", "text": "checked"}],
            },
            {
                "type": "function_call",
                "call_id": "call-1",
                "name": "lookup",
                "arguments": '{"query":"csub"}',
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": "OK",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://example.com/source",
                                "title": "Source",
                            }
                        ],
                    }
                ],
            },
            {
                "type": "image_generation_call",
                "id": "image-1",
                "result": "aW1hZ2U=",
            },
        ]

        def fake_backend(client, payload):
            captured_payloads.append(payload)
            yield {
                "type": "response.completed",
                "response": {
                    "id": "resp-dsh",
                    "model": "gpt-test",
                    "output": output,
                    "usage": {
                        "input_tokens": 12,
                        "output_tokens": 4,
                        "total_tokens": 16,
                    },
                },
            }

        server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            CodexSubscriptionClient(allow_login=False),
            api_key="d" * 32,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            body = {
                "model": "gpt-test",
                "input": "hello",
                "instructions": "answer briefly",
                "tools": [
                    {
                        "type": "function",
                        "name": "lookup",
                        "parameters": {"type": "object"},
                    }
                ],
                "tool_choice": "auto",
                "parallel_tool_calls": False,
                "reasoning": {"effort": "medium", "summary": "detailed"},
                "text": {"verbosity": "low"},
                "include": ["file_search_call.results"],
                "store": False,
                "service_tier": "auto",
                "prompt_cache_key": "dsh-session-1",
                "prompt_cache_retention": "24h",
                "prompt_cache_options": {"mode": "explicit"},
                "max_output_tokens": 32_000,
            }
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/responses",
                data=json.dumps(body).encode(),
                headers={
                    "Authorization": "Bearer " + "d" * 32,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(
                CodexSubscriptionClient, "_stream_authenticated", fake_backend
            ):
                with urllib.request.urlopen(request) as response:
                    result = json.load(response)
                    ignored = response.headers["X-Csub-Ignored-Request-Fields"]
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertIn("max_output_tokens", ignored)
        self.assertIn("prompt_cache_options", ignored)
        self.assertIn("prompt_cache_retention", ignored)
        self.assertEqual(result["id"], "resp-dsh")
        self.assertEqual(result["usage"]["total_tokens"], 16)
        self.assertEqual(result["output"][0]["type"], "reasoning")
        self.assertEqual(result["output"][1]["type"], "function_call")
        self.assertEqual(
            result["output"][2]["content"][0]["annotations"][0]["type"],
            "url_citation",
        )
        self.assertEqual(result["output"][3]["type"], "image_generation_call")
        payload = captured_payloads[0]
        self.assertEqual(payload["instructions"], "answer briefly")
        self.assertNotIn("max_output_tokens", payload)
        self.assertNotIn("prompt_cache_retention", payload)
        self.assertNotIn("prompt_cache_options", payload)
        self.assertEqual(payload["prompt_cache_key"], "dsh-session-1")
        self.assertEqual(payload["service_tier"], "auto")
        self.assertEqual(payload["reasoning"]["summary"], "detailed")
        self.assertEqual(payload["text"]["verbosity"], "low")
        self.assertEqual(payload["include"], ["file_search_call.results"])
        self.assertFalse(payload["store"])
        self.assertTrue(payload["stream"])

    def test_dsh_like_stream_request_ignores_max_output_tokens(self) -> None:
        captured_payloads: list[dict[str, object]] = []

        def fake_backend(client, payload):
            captured_payloads.append(payload)
            yield {"type": "response.created", "response": {"id": "resp-stream"}}
            yield {"type": "response.output_text.delta", "delta": "OK"}
            yield {
                "type": "response.completed",
                "response": {
                    "id": "resp-stream",
                    "output": [],
                    "usage": {"input_tokens": 2, "output_tokens": 1, "total_tokens": 3},
                },
            }

        server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            CodexSubscriptionClient(allow_login=False),
            api_key="s" * 32,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/responses",
                data=json.dumps(
                    {
                        "model": "gpt-test",
                        "input": "hello",
                        "stream": True,
                        "max_output_tokens": 128_000,
                        "prompt_cache_key": "dsh-stream",
                    }
                ).encode(),
                headers={
                    "Authorization": "Bearer " + "s" * 32,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(
                CodexSubscriptionClient, "_stream_authenticated", fake_backend
            ):
                with urllib.request.urlopen(request) as response:
                    ignored = response.headers["X-Csub-Ignored-Request-Fields"]
                    streamed = response.read().decode()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(ignored, "max_output_tokens")
        self.assertIn("response.output_text.delta", streamed)
        self.assertIn("[DONE]", streamed)
        self.assertNotIn("max_output_tokens", captured_payloads[0])
        self.assertEqual(captured_payloads[0]["prompt_cache_key"], "dsh-stream")

    def test_unknown_responses_field_returns_local_400_without_backend_call(self) -> None:
        backend_called = False

        def fake_backend(client, payload):
            nonlocal backend_called
            backend_called = True
            yield {"type": "response.completed", "response": {"output": []}}

        server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            CodexSubscriptionClient(allow_login=False),
            api_key="u" * 32,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/responses",
                data=b'{"input":"hello","unknown_option":true}',
                headers={
                    "Authorization": "Bearer " + "u" * 32,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(
                CodexSubscriptionClient, "_stream_authenticated", fake_backend
            ):
                with self.assertRaises(urllib.error.HTTPError) as context:
                    urllib.request.urlopen(request)
                error = json.loads(context.exception.read())
                context.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(context.exception.code, 400)
        self.assertEqual(error["error"]["type"], "invalid_request_error")
        self.assertIn("unknown_option", error["error"]["message"])
        self.assertFalse(backend_called)

    def test_real_backend_failure_remains_502(self) -> None:
        def failing_backend(client, payload):
            raise CodexBackendError("backend unavailable")
            yield

        server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            CodexSubscriptionClient(allow_login=False),
            api_key="f" * 32,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/responses",
                data=b'{"input":"hello"}',
                headers={
                    "Authorization": "Bearer " + "f" * 32,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(
                CodexSubscriptionClient, "_stream_authenticated", failing_backend
            ):
                with self.assertRaises(urllib.error.HTTPError) as context:
                    urllib.request.urlopen(request)
                error = json.loads(context.exception.read())
                context.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(context.exception.code, 502)
        self.assertEqual(error["error"]["type"], "codex_subscription_error")
        self.assertIn("backend unavailable", error["error"]["message"])

    def test_chat_stream_converts_text_deltas_and_usage(self) -> None:
        upstream = iter(
            [
                {"type": "response.created", "response": {}},
                {"type": "response.output_text.delta", "delta": "A"},
                {"type": "response.output_text.delta", "delta": "B"},
                {
                    "type": "response.completed",
                    "response": {
                        "usage": {
                            "input_tokens": 4,
                            "output_tokens": 2,
                            "total_tokens": 6,
                        }
                    },
                },
            ]
        )
        chunks = list(_chat_sse_event_stream(upstream, "gpt-test", True))

        text = "".join(
            choice["delta"].get("content", "")
            for chunk in chunks
            for choice in chunk["choices"]
        )
        self.assertEqual(text, "AB")
        self.assertEqual(chunks[-1]["usage"]["total_tokens"], 6)

    def test_chat_stream_converts_tool_argument_deltas(self) -> None:
        upstream = iter(
            [
                {
                    "type": "response.output_item.added",
                    "output_index": 0,
                    "item": {
                        "type": "function_call",
                        "call_id": "call-1",
                        "name": "get_weather",
                        "arguments": "",
                    },
                },
                {
                    "type": "response.function_call_arguments.delta",
                    "output_index": 0,
                    "delta": '{"city":',
                },
                {
                    "type": "response.function_call_arguments.delta",
                    "output_index": 0,
                    "delta": '"上海"}',
                },
                {"type": "response.completed", "response": {}},
            ]
        )
        chunks = list(_chat_sse_event_stream(upstream, "gpt-test", False))
        tool_chunks = [
            call
            for chunk in chunks
            for choice in chunk["choices"]
            for call in choice["delta"].get("tool_calls", [])
        ]

        self.assertEqual(tool_chunks[0]["function"]["name"], "get_weather")
        arguments = "".join(
            call["function"].get("arguments", "") for call in tool_chunks
        )
        self.assertEqual(arguments, '{"city":"上海"}')
        self.assertEqual(chunks[-1]["choices"][0]["finish_reason"], "tool_calls")

    def test_sse_reaches_client_before_upstream_completion(self) -> None:
        release = threading.Event()

        def events(*args, **kwargs):
            yield {"type": "response.created", "response": {}}
            yield {"type": "response.output_text.delta", "delta": "first"}
            release.wait(timeout=2)
            yield {
                "type": "response.completed",
                "response": {"output": []},
            }

        client = CodexSubscriptionClient(allow_login=False)
        server = SubscriptionApiServer(
            ("127.0.0.1", 0), client, api_key="a" * 32
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/responses",
                data=b'{"model":"gpt-test","input":"hi","stream":true}',
                headers={
                    "Authorization": "Bearer " + "a" * 32,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(CodexSubscriptionClient, "iter_response_events", events):
                with urllib.request.urlopen(request, timeout=2) as response:
                    first = response.readline().decode()
                    self.assertIn("response.created", first)
                    line = response.readline().decode()
                    if not line.strip():
                        line = response.readline().decode()
                    self.assertIn("response.output_text.delta", line)
                    self.assertFalse(release.is_set())
                    release.set()
                    self.assertIn(b"[DONE]", response.read())
        finally:
            release.set()
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_concurrency_limit_returns_429_after_queue_timeout(self) -> None:
        client = _BlockingModelsClient()
        server = SubscriptionApiServer(
            ("127.0.0.1", 0),
            client,
            api_key="a" * 32,
            max_concurrency=1,
            queue_timeout_seconds=0.05,
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        first_done = threading.Event()

        def first_request() -> None:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/models",
                headers={"Authorization": "Bearer " + "a" * 32},
            )
            with urllib.request.urlopen(request, timeout=2) as response:
                response.read()
            first_done.set()

        caller = threading.Thread(target=first_request)
        caller.start()
        try:
            self.assertTrue(client.started.wait(timeout=1))
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/v1/models",
                headers={"Authorization": "Bearer " + "a" * 32},
            )
            with self.assertRaises(urllib.error.HTTPError) as context:
                urllib.request.urlopen(request, timeout=1)
            self.assertEqual(context.exception.code, 429)
            context.exception.close()
        finally:
            client.release.set()
            caller.join(timeout=2)
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        self.assertTrue(first_done.is_set())


if __name__ == "__main__":
    unittest.main()
