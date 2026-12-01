from django.contrib import admin
from .models import ChatMessage


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('dataset', 'user', 'role', 'created_at')
    list_filter = ('role',)
    readonly_fields = ('dataset', 'user', 'role', 'content', 'created_at')
