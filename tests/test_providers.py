import json
from types import SimpleNamespace
from unittest.mock import patch

from backend.agent.providers import (
    DeepSeekConversation,
    GeminiConversation,
    ToolOutcome,
    get_model_pricing,
    is_key_set,
    mask_key,
)


def test_key_validation_and_masking():
    assert not is_key_set("")
    assert not is_key_set("sk-ant-your-key-here")
    assert is_key_set("AIzaSyRealKey123456")
    assert mask_key("AIzaSyRealKey123456") == "AIza••••3456"


def test_model_pricing_lookup():
    assert get_model_pricing("gemini", "gemini-2.5-flash") == (0.15, 0.60)
    assert get_model_pricing("deepseek", "deepseek-chat") == (0.27, 1.10)
    assert get_model_pricing("anthropic", "claude-sonnet-4-5-20250929") == (3.0, 15.0)


def test_deepseek_conversation_tool_roundtrip():
    tools = [
        {
            "name": "read_file",
            "description": "Read a file",
            "input_schema": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        }
    ]
    convo = DeepSeekConversation("deepseek-chat", "SYS", tools, "USER", api_key="sk-real-deepseek-key")

    fake_resp = SimpleNamespace(
        status_code=200,
        text="ok",
        json=lambda: {
            "choices": [
                {
                    "finish_reason": "tool_calls",
                    "message": {
                        "role": "assistant",
                        "content": "Checking cart.py",
                        "reasoning_content": "Let me inspect cart.py first.",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "read_file",
                                    "arguments": json.dumps({"path": "shopping_cart/cart.py"}),
                                },
                            }
                        ],
                    },
                }
            ],
            "usage": {"prompt_tokens": 120, "completion_tokens": 45},
        },
    )

    with patch("backend.agent.providers.httpx.post", return_value=fake_resp) as mock_post:
        res = convo.step()
        assert mock_post.called
        assert res.input_tokens == 120
        assert res.output_tokens == 45
        assert res.texts == ["Checking cart.py"]
        assert len(res.tool_calls) == 1
        assert res.tool_calls[0].name == "read_file"
        assert res.tool_calls[0].input == {"path": "shopping_cart/cart.py"}
        # Ensure reasoning_content is preserved for deepseek-reasoner compatibility
        assert convo.messages[-1]["reasoning_content"] == "Let me inspect cart.py first."

    convo.add_tool_results([ToolOutcome(tool_call_id="call_1", name="read_file", content="1: x = 1")])
    assert convo.messages[-1]["role"] == "tool"
    assert convo.messages[-1]["tool_call_id"] == "call_1"


def test_gemini_conversation_tool_roundtrip():
    tools = [
        {
            "name": "grep",
            "description": "Search code",
            "input_schema": {
                "type": "object",
                "properties": {"pattern": {"type": "string"}},
                "required": ["pattern"],
            },
        }
    ]
    convo = GeminiConversation("gemini-2.5-flash", "SYS", tools, "USER", api_key="AIzaSyRealKey12345")

    fake_resp = SimpleNamespace(
        status_code=200,
        text="ok",
        json=lambda: {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {"text": "Searching for coupon logic."},
                            {
                                "functionCall": {"name": "grep", "args": {"pattern": "coupon_pct"}},
                                "thoughtSignature": "sig-abc",
                            },
                        ],
                    }
                }
            ],
            "usageMetadata": {"promptTokenCount": 200, "candidatesTokenCount": 30, "thoughtsTokenCount": 10},
        },
    )

    with patch("backend.agent.providers.httpx.post", return_value=fake_resp) as mock_post:
        res = convo.step()
        assert mock_post.called
        assert res.input_tokens == 200
        assert res.output_tokens == 40
        assert res.texts == ["Searching for coupon logic."]
        assert len(res.tool_calls) == 1
        assert res.tool_calls[0].name == "grep"
        assert res.tool_calls[0].input == {"pattern": "coupon_pct"}
        # Ensure thoughtSignature part is preserved verbatim in conversation history
        assert convo.contents[-1]["parts"][1]["thoughtSignature"] == "sig-abc"

    convo.add_tool_results([ToolOutcome(tool_call_id="gemini_tc_1_1", name="grep", content="cart.py:12")])
    assert convo.contents[-1]["role"] == "user"
    assert convo.contents[-1]["parts"][0]["functionResponse"]["name"] == "grep"
