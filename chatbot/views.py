import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from dashboard.models import Dataset
from .models import ChatMessage
from .services import get_ai_reply


@login_required
@require_POST
def send_message(request, pk):
    dataset = get_object_or_404(Dataset, pk=pk, user=request.user)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid request.'}, status=400)

    user_text = (payload.get('message') or '').strip()
    if not user_text:
        return JsonResponse({'error': 'Please type a question first.'}, status=400)
    if len(user_text) > 2000:
        return JsonResponse({'error': 'That message is too long.'}, status=400)

    history_qs = ChatMessage.objects.filter(dataset=dataset, user=request.user).order_by('created_at')
    history = [{'role': m.role, 'content': m.content} for m in history_qs]

    ChatMessage.objects.create(dataset=dataset, user=request.user, role='user', content=user_text)

    reply = get_ai_reply(dataset, history, user_text)

    ChatMessage.objects.create(dataset=dataset, user=request.user, role='assistant', content=reply)

    return JsonResponse({'reply': reply})


@login_required
def message_history(request, pk):
    dataset = get_object_or_404(Dataset, pk=pk, user=request.user)
    messages_qs = ChatMessage.objects.filter(dataset=dataset, user=request.user).order_by('created_at')
    return JsonResponse({
        'messages': [{'role': m.role, 'content': m.content} for m in messages_qs]
    })
