from django.contrib import admin
from .models import Dataset


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'file_type', 'status', 'row_count', 'uploaded_at')
    list_filter = ('status', 'file_type')
    search_fields = ('title', 'user__username')
    readonly_fields = ('summary', 'data_rows', 'column_map', 'row_count', 'column_count')
