"""
Gemini エージェント対応のユニットテスト（pytest）
BDD Scenario 1, 4, 2, 3, 5 に対応
"""

import asyncio

import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from src.agent_manager import AgentManager, BaseAgent


# --- Scenario 1: type: gemini のエージェントが登録できる（正常系） ---


def test_register_gemini_agent_success():
    """
    Given: 設定に id, name, type: gemini, model が含まれる、GEMINI_API_KEY が環境変数に設定されている
    When: AgentManager.register_agent(agent_config) を実行する
    Then: 例外が発生しない。get_agent で取得できる。BaseAgent のインスタンスである。
    """
    mock_genai = MagicMock()
    mock_genai.Client.return_value = MagicMock()
    with patch("src.agent_manager.genai", mock_genai):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-api-key"}, clear=False):
            manager = AgentManager()
            agent_config = {
                "id": "gemini-test",
                "name": "Gemini Test",
                "type": "gemini",
                "model": "gemini-2.5-flash",
                "parameters": {},
            }
            manager.register_agent(agent_config)
            agent = manager.get_agent("gemini-test")
    assert agent is not None
    assert isinstance(agent, BaseAgent)


# --- Scenario 4: type: gemini で API キーが未設定のとき登録に失敗する（異常系） ---


def test_register_gemini_agent_fails_without_api_key():
    """
    Given: type: gemini、環境変数 GEMINI_API_KEY が未設定
    When: AgentManager.register_agent(agent_config) を実行する
    Then: ValueError が発生し、メッセージに API キー未設定の旨が含まれる
    """
    with patch.dict("os.environ", {"GEMINI_API_KEY": ""}, clear=False):
        manager = AgentManager()
        agent_config = {
            "id": "gemini-no-key",
            "name": "Gemini No Key",
            "type": "gemini",
            "model": "gemini-2.5-flash",
            "parameters": {},
        }
        with pytest.raises(ValueError) as exc_info:
            manager.register_agent(agent_config)
    msg = str(exc_info.value)
    assert "APIキー" in msg
    assert "設定されていません" in msg


# --- Scenario 2: Gemini エージェントで chat を呼ぶとテキスト応答が返る（正常系） ---


def test_gemini_agent_chat_returns_text():
    """
    Given: Gemini エージェントが登録されている、API が正常に応答する（モック）
    When: await agent.chat("こんにちは") を実行する
    Then: 戻り値は文字列で空でない
    """
    mock_genai = MagicMock()
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(
        return_value=MagicMock(text="こんにちは、何かお手伝いしましょうか。")
    )
    mock_genai.Client.return_value = mock_client
    with patch("src.agent_manager.genai", mock_genai):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}, clear=False):
            manager = AgentManager()
            manager.register_agent({
                "id": "gemini-chat",
                "name": "Gemini Chat",
                "type": "gemini",
                "model": "gemini-2.5-flash",
                "parameters": {},
            })
            agent = manager.get_agent("gemini-chat")
    result = asyncio.run(agent.chat("こんにちは"))
    assert isinstance(result, str)
    assert result != ""


# --- Scenario 3: chat_with_usage で応答とトークン数が返る（正常系） ---


def test_gemini_agent_chat_with_usage_returns_usage():
    """
    Given: Gemini エージェントが登録されている、API が usage_metadata を返す（モック）
    When: await agent.chat_with_usage("短い質問") を実行する
    Then: (text, usage) が返り、usage に input_tokens, output_tokens があり TokenUsage.from_dict が通る
    """
    from src.cost_tracker import TokenUsage
    mock_genai = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "短い回答です。"
    mock_response.usage_metadata = MagicMock()
    mock_response.usage_metadata.prompt_token_count = 10
    mock_response.usage_metadata.candidates_token_count = 5
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(return_value=mock_response)
    mock_genai.Client.return_value = mock_client
    with patch("src.agent_manager.genai", mock_genai):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"}, clear=False):
            manager = AgentManager()
            manager.register_agent({
                "id": "gemini-usage",
                "name": "Gemini Usage",
                "type": "gemini",
                "model": "gemini-2.5-flash",
                "parameters": {},
            })
            agent = manager.get_agent("gemini-usage")
    text, usage = asyncio.run(agent.chat_with_usage("短い質問"))
    assert isinstance(text, str)
    assert isinstance(usage, dict)
    assert "input_tokens" in usage
    assert "output_tokens" in usage
    token_usage = TokenUsage.from_dict(usage)
    assert token_usage.input_tokens == 10
    assert token_usage.output_tokens == 5


# --- Scenario 5: Gemini API がエラーを返したとき呼び出し元に例外で伝わる（異常系） ---


def test_gemini_agent_chat_propagates_api_error():
    """
    Given: Gemini エージェントが登録されている、API が例外を出す（モック）
    When: await agent.chat("任意のプロンプト") を実行する
    Then: 例外が発生し、メッセージに「Gemini」または「API」が含まれる
    """
    mock_genai = MagicMock()
    mock_client = MagicMock()
    mock_client.aio.models.generate_content = AsyncMock(
        side_effect=Exception("Invalid API key")
    )
    mock_genai.Client.return_value = mock_client
    with patch("src.agent_manager.genai", mock_genai):
        with patch.dict("os.environ", {"GEMINI_API_KEY": "bad-key"}, clear=False):
            manager = AgentManager()
            manager.register_agent({
                "id": "gemini-error",
                "name": "Gemini Error",
                "type": "gemini",
                "model": "gemini-2.5-flash",
                "parameters": {},
            })
            agent = manager.get_agent("gemini-error")
    with pytest.raises(Exception) as exc_info:
        asyncio.run(agent.chat("任意のプロンプト"))
    msg = str(exc_info.value)
    assert "Gemini" in msg or "API" in msg, f"メッセージに Gemini/API が含まれること: {msg!r}"
