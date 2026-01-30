"""
Gemini エージェント対応のユニットテスト
BDD Scenario 1, 4, 2, 3, 5 に対応
"""

import asyncio
import unittest
from unittest.mock import patch, MagicMock, AsyncMock

from src.agent_manager import AgentManager, BaseAgent


class TestGeminiAgentRegistration(unittest.TestCase):
    """Scenario 1: type: gemini のエージェントが登録できる（正常系）"""

    def test_register_gemini_agent_success(self):
        """
        Given: 設定に id, name, type: gemini, model が含まれる、GOOGLE_API_KEY が環境変数に設定されている
        When: AgentManager.register_agent(agent_config) を実行する
        Then: 例外が発生しない。get_agent で取得できる。BaseAgent のインスタンスである。
        """
        mock_genai = MagicMock()
        mock_genai.Client.return_value = MagicMock()
        with patch("src.agent_manager.genai", mock_genai):
            with patch.dict("os.environ", {"GOOGLE_API_KEY": "test-api-key"}, clear=False):
                manager = AgentManager()
                agent_config = {
                    "id": "gemini-test",
                    "name": "Gemini Test",
                    "type": "gemini",
                    "model": "gemini-1.5-flash",
                    "parameters": {},
                }
                manager.register_agent(agent_config)
                agent = manager.get_agent("gemini-test")
        self.assertIsNotNone(agent)
        self.assertIsInstance(agent, BaseAgent)


class TestGeminiAgentNoApiKey(unittest.TestCase):
    """Scenario 4: type: gemini で API キーが未設定のとき登録に失敗する（異常系）"""

    def test_register_gemini_agent_fails_without_api_key(self):
        """
        Given: type: gemini、環境変数 GOOGLE_API_KEY が未設定
        When: AgentManager.register_agent(agent_config) を実行する
        Then: ValueError が発生し、メッセージに API キー未設定の旨が含まれる
        """
        with patch.dict("os.environ", {"GOOGLE_API_KEY": ""}, clear=False):
            manager = AgentManager()
            agent_config = {
                "id": "gemini-no-key",
                "name": "Gemini No Key",
                "type": "gemini",
                "model": "gemini-1.5-flash",
                "parameters": {},
            }
            with self.assertRaises(ValueError) as ctx:
                manager.register_agent(agent_config)
            msg = str(ctx.exception)
            self.assertIn("APIキー", msg)
            self.assertIn("設定されていません", msg)


class TestGeminiAgentChat(unittest.TestCase):
    """Scenario 2: Gemini エージェントで chat を呼ぶとテキスト応答が返る（正常系）"""

    def test_gemini_agent_chat_returns_text(self):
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
            with patch.dict("os.environ", {"GOOGLE_API_KEY": "test-key"}, clear=False):
                manager = AgentManager()
                manager.register_agent({
                    "id": "gemini-chat",
                    "name": "Gemini Chat",
                    "type": "gemini",
                    "model": "gemini-1.5-flash",
                    "parameters": {},
                })
                agent = manager.get_agent("gemini-chat")
        result = asyncio.run(agent.chat("こんにちは"))
        self.assertIsInstance(result, str)
        self.assertNotEqual(result, "")


class TestGeminiAgentChatWithUsage(unittest.TestCase):
    """Scenario 3: chat_with_usage で応答とトークン数が返る（正常系）"""

    def test_gemini_agent_chat_with_usage_returns_usage(self):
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
            with patch.dict("os.environ", {"GOOGLE_API_KEY": "test-key"}, clear=False):
                manager = AgentManager()
                manager.register_agent({
                    "id": "gemini-usage",
                    "name": "Gemini Usage",
                    "type": "gemini",
                    "model": "gemini-1.5-flash",
                    "parameters": {},
                })
                agent = manager.get_agent("gemini-usage")
        text, usage = asyncio.run(agent.chat_with_usage("短い質問"))
        self.assertIsInstance(text, str)
        self.assertIsInstance(usage, dict)
        self.assertIn("input_tokens", usage)
        self.assertIn("output_tokens", usage)
        token_usage = TokenUsage.from_dict(usage)
        self.assertEqual(token_usage.input_tokens, 10)
        self.assertEqual(token_usage.output_tokens, 5)


class TestGeminiAgentApiError(unittest.TestCase):
    """Scenario 5: Gemini API がエラーを返したとき呼び出し元に例外で伝わる（異常系）"""

    def test_gemini_agent_chat_propagates_api_error(self):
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
            with patch.dict("os.environ", {"GOOGLE_API_KEY": "bad-key"}, clear=False):
                manager = AgentManager()
                manager.register_agent({
                    "id": "gemini-error",
                    "name": "Gemini Error",
                    "type": "gemini",
                    "model": "gemini-1.5-flash",
                    "parameters": {},
                })
                agent = manager.get_agent("gemini-error")
        with self.assertRaises(Exception) as ctx:
            asyncio.run(agent.chat("任意のプロンプト"))
        msg = str(ctx.exception)
        self.assertTrue("Gemini" in msg or "API" in msg, f"メッセージに Gemini/API が含まれること: {msg!r}")


if __name__ == "__main__":
    unittest.main()
