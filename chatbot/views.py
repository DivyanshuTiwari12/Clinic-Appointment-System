import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from .engine import get_reply


def chat(request):
    return render(request, "chatbot/chat.html")


@require_POST
def ask(request):
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    if not isinstance(payload, dict):
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    message = payload.get("message", "")
    if not isinstance(message, str) or not message.strip():
        return JsonResponse({"error": "Please type a message."}, status=400)

    if len(message) > 500:
        return JsonResponse(
            {"error": "Message is too long. Please use 500 characters or less."},
            status=400,
        )

    return JsonResponse(get_reply(message))
