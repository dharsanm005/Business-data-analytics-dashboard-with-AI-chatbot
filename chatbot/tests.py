from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from chatbot.services import get_ai_reply


class GeminiConfigTests(SimpleTestCase):
    @override_settings(
        AI_PROVIDER='nvidia',
        NVIDIA_API_KEY='demo-nvidia-key',
        NVIDIA_BASE_URL='https://integrate.api.nvidia.com/v1',
        NVIDIA_MODEL='nvidia/llama-3.1-nemotron-70b-instruct',
    )
    @patch('openai.OpenAI')
    def test_uses_nvidia_nemotron_endpoint_and_model(self, mock_openai_cls):
        dataset = SimpleNamespace(
            title='Demo Dataset',
            row_count=10,
            data_rows=[{'Region': 'North', 'Revenue': 120}],
            column_map={'Revenue': 'Revenue'},
            summary={'revenue': 120},
        )
        mock_client = mock_openai_cls.return_value
        mock_client.chat.completions.create.return_value.choices = [
            SimpleNamespace(message=SimpleNamespace(content='Revenue is up 15%.'))
        ]

        result = get_ai_reply(dataset, [], 'What is trending?')

        self.assertEqual(result, 'Revenue is up 15%.')
        mock_openai_cls.assert_called_once_with(
            api_key='demo-nvidia-key',
            base_url='https://integrate.api.nvidia.com/v1',
        )
        self.assertEqual(
            mock_client.chat.completions.create.call_args.kwargs['model'],
            'nvidia/llama-3.1-nemotron-70b-instruct',
        )

    @override_settings(AI_PROVIDER='openrouter', OPENROUTER_API_KEY='demo-openrouter-key', GEMINI_MODEL='moonshotai/kimi-k3')
    @patch('openai.OpenAI')
    def test_uses_openrouter_with_moonshot_model_name(self, mock_openai_cls):
        dataset = SimpleNamespace(
            title='Demo Dataset',
            row_count=10,
            data_rows=[{'Region': 'North', 'Revenue': 120}],
            column_map={'Revenue': 'Revenue'},
            summary={'revenue': 120},
        )

        mock_client = mock_openai_cls.return_value
        mock_client.chat.completions.create.return_value.choices = [
            SimpleNamespace(message=SimpleNamespace(content='Revenue is up 15% in the north region.'))
        ]

        result = get_ai_reply(dataset, [], 'What is trending?')

        self.assertEqual(result, 'Revenue is up 15% in the north region.')
        mock_openai_cls.assert_called_once()
        self.assertEqual(
            mock_client.chat.completions.create.call_args.kwargs['model'],
            'moonshotai/kimi-k3',
        )

    @override_settings(AI_PROVIDER='google', GEMINI_API_KEY='', ANTHROPIC_API_KEY='')
    def test_missing_key_message_mentions_gemini(self):
        dataset = SimpleNamespace(
            title='Demo Dataset',
            row_count=10,
            data_rows=[],
            column_map={},
            summary={},
        )

        result = get_ai_reply(dataset, [], 'What are the trends?')

        self.assertIn('Google Gemini', result)
        self.assertIn('GEMINI_API_KEY', result)

    @override_settings(AI_PROVIDER='google', GEMINI_API_KEY='demo-key', ANTHROPIC_API_KEY='demo-key', GEMINI_MODEL='gemini-2.5-flash')
    @patch('google.genai.Client')
    def test_skips_legacy_unavailable_models_and_retries_supported_fallbacks(self, mock_client_cls):
        dataset = SimpleNamespace(
            title='Demo Dataset',
            row_count=10,
            data_rows=[{'Region': 'North', 'Revenue': 120}],
            column_map={'Revenue': 'Revenue'},
            summary={'revenue': 120},
        )

        class FakeUnavailableError(Exception):
            status_code = 503

        mock_client = mock_client_cls.return_value
        mock_client.models.generate_content.side_effect = [
            FakeUnavailableError('This model models/gemini-3.6-flash is unavailable right now'),
            MagicMock(text='Revenue is up 15% in the north region.'),
        ]

        result = get_ai_reply(dataset, [], 'What is trending?')

        self.assertEqual(result, 'Revenue is up 15% in the north region.')
        self.assertEqual(mock_client.models.generate_content.call_count, 2)
        self.assertEqual(mock_client.models.generate_content.call_args_list[0].kwargs['model'], 'gemini-3.6-flash')
        self.assertEqual(mock_client.models.generate_content.call_args_list[1].kwargs['model'], 'gemini-3.1-flash')
