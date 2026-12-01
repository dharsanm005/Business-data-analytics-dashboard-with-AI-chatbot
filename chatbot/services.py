"""
Turns a Dataset's pre-computed summary + a sample of its rows into
grounding context for the AI chatbot, and calls the configured LLM API.
"""
import json
import os

from django.conf import settings

SYSTEM_PROMPT = """You are the data analyst assistant embedded in a business \
analytics dashboard. A user has uploaded a business dataset (from a CSV, \
Excel, or Word file). You are given:
1. Which columns were detected as Revenue/Value, Date, Region, Product, \
Quantity, and Customer.
2. Pre-computed KPIs and chart data (revenue trend, category breakdown, \
region breakdown, top products).
3. A sample of the raw data rows (may not include every row if the \
dataset is large).

Answer the user's questions about THIS data only. Be concise, use \
specific numbers from the context when possible, and format currency \
and percentages clearly. If something can't be answered from the data \
provided, say so plainly instead of guessing. Do not invent numbers \
that aren't supported by the context. Keep answers short and easy for \
a non-technical business user to read - use plain sentences or short \
bullet points, not long reports."""


def build_dataset_context(dataset):
    sample_rows = dataset.data_rows[:80]
    context = {
        'file_name': dataset.title,
        'total_rows_in_file': dataset.row_count,
        'rows_included_in_this_sample': len(sample_rows),
        'detected_columns': dataset.column_map,
        'precomputed_kpis_and_charts': dataset.summary,
        'sample_rows': sample_rows,
    }
    return json.dumps(context, default=str)


def _model_candidates(model_name):
    seen = set()
    candidates = []
    legacy_blocklist = {'gemini-2.5-flash', 'gemini-2.5-flash-lite'}

    for candidate in [
        model_name,
        'gemini-3.6-flash',
        'gemini-3.1-flash',
        'gemini-3.1-flash-lite',
        'gemini-flash-latest',
    ]:
        if not candidate or candidate in seen or candidate in legacy_blocklist:
            continue
        seen.add(candidate)
        candidates.append(candidate)
    return candidates


def _extract_response_text(response):
    text = getattr(response, 'text', '')
    if text:
        return text.strip()
    if hasattr(response, 'candidates'):
        text = ''.join(
            ''.join(part.text for part in candidate.content.parts if hasattr(part, 'text'))
            for candidate in response.candidates
            if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts')
        )
        if text:
            return text.strip()
    return ''


def _get_provider_settings():
    provider = getattr(settings, 'AI_PROVIDER', 'google').strip().lower()
    if provider == 'nvidia':
        return {
            'provider': 'nvidia',
            'api_key': getattr(settings, 'NVIDIA_API_KEY', ''),
            'base_url': getattr(settings, 'NVIDIA_BASE_URL', 'https://integrate.api.nvidia.com/v1'),
            'model': getattr(settings, 'NVIDIA_MODEL', 'nvidia/llama-3.1-nemotron-70b-instruct'),
        }
    if provider == 'openrouter':
        return {
            'provider': 'openrouter',
            'api_key': getattr(settings, 'OPENROUTER_API_KEY', '') or getattr(settings, 'GEMINI_API_KEY', '') or getattr(settings, 'ANTHROPIC_API_KEY', ''),
            'base_url': getattr(settings, 'OPENROUTER_BASE_URL', 'https://openrouter.ai/api/v1'),
            'model': getattr(settings, 'GEMINI_MODEL', getattr(settings, 'ANTHROPIC_MODEL', 'moonshotai/kimi-k3')),
        }
    return {
        'provider': 'google',
        'api_key': getattr(settings, 'GEMINI_API_KEY', '') or getattr(settings, 'ANTHROPIC_API_KEY', ''),
        'base_url': None,
        'model': getattr(settings, 'GEMINI_MODEL', getattr(settings, 'ANTHROPIC_MODEL', 'gemini-3.6-flash')),
    }


def _call_openai_compatible(prompt, model_name, api_key, base_url):
    try:
        import openai
    except ImportError:
        return None, (
            "OpenRouter is configured, but the 'openai' package is missing. "
            "Install it with: pip install openai"
        )

    try:
        client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url,
        )
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user', 'content': prompt},
            ],
            temperature=0.2,
        )
        content = getattr(response.choices[0].message, 'content', '')
        if isinstance(content, list):
            content = ''.join(part.get('text', '') for part in content if isinstance(part, dict))
        return (content or '').strip(), None
    except Exception as exc:
        return None, exc


def _call_google(prompt, model_name, api_key):
    try:
        from google import genai
    except ImportError:
        return None, (
            "Google Gemini is configured, but the 'google-genai' package is missing. "
            "Install it with: pip install google-genai and confirm GEMINI_API_KEY is set in .env"
        )

    client = genai.Client(api_key=api_key)
    last_error = None
    for candidate_model in _model_candidates(model_name):
        try:
            response = client.models.generate_content(
                model=candidate_model,
                contents=prompt,
            )
            text = _extract_response_text(response)
            if text:
                return text, None
            return "I couldn't come up with an answer for that — could you rephrase your question?", None
        except Exception as exc:
            last_error = exc
            message = str(exc).lower()
            transient_errors = (
                'unavailable', 'high demand', 'overloaded', 'not available', 'not found',
                'rate limit', 'too many requests', 'service unavailable', 'temporarily',
            )
            if not any(token in message for token in transient_errors):
                return None, exc

    return None, last_error


def get_ai_reply(dataset, history, user_message):
    """
    history: list of {"role": "user"/"assistant", "content": str}, oldest first.
    Returns the assistant's reply text.
    """
    provider_cfg = _get_provider_settings()
    api_key = provider_cfg['api_key']
    if not api_key:
        if provider_cfg['provider'] == 'nvidia':
            return (
                "The AI chatbot isn't set up yet. Add your NVIDIA API key to the "
                "NVIDIA_API_KEY value in your .env file, then restart the server."
            )
        if provider_cfg['provider'] == 'openrouter':
            return (
                "The AI chatbot isn't set up yet. Add your OpenRouter API key to the "
                "OPENROUTER_API_KEY value in your .env file, then restart the server."
            )
        return (
            "The AI chatbot isn't set up yet. Add your Google Gemini API key to the "
            "GEMINI_API_KEY value in your .env file, then restart the server. "
            "You can get a key at https://aistudio.google.com/app/apikey"
        )

    dataset_context = build_dataset_context(dataset)

    prompt_lines = [
        SYSTEM_PROMPT,
        '',
        f'Here is the dataset context in JSON:\n{dataset_context}\n\nI will now ask questions about this data.',
    ]

    for turn in history[-12:]:
        role = turn.get('role', 'user')
        content = turn.get('content', '')
        prompt_lines.append(f"{role}: {content}")

    prompt_lines.append(f"user: {user_message}")
    prompt_lines.append('assistant:')
    prompt = '\n'.join(prompt_lines)

    model_name = provider_cfg['model']
    if provider_cfg['provider'] in ('openrouter', 'nvidia'):
        text, error = _call_openai_compatible(
            prompt, model_name, api_key, provider_cfg['base_url']
        )
        if text:
            return text
        if error:
            return f"Sorry, I ran into a problem reaching the AI service: {error}"
        return "I couldn't come up with an answer for that — could you rephrase your question?"

    text, error = _call_google(prompt, model_name, api_key)
    if text:
        return text
    if error:
        return f"Sorry, I ran into a problem reaching the AI service: {error}"
    return "I couldn't come up with an answer for that — could you rephrase your question?"
