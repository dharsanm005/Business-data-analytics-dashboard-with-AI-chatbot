from django.conf import settings
from django.db import models


def upload_path(instance, filename):
    return f'uploads/user_{instance.user_id}/{filename}'


class Dataset(models.Model):
    """
    One uploaded business data file (CSV or Word .docx table) and
    everything the dashboard + chatbot need to work with it, pre-computed
    once at upload time so page loads stay fast.
    """

    FILE_TYPES = (
        ('csv', 'CSV'),
        ('docx', 'Word Document'),
        ('xlsx', 'Excel'),
    )

    STATUS_CHOICES = (
        ('processing', 'Processing'),
        ('ready', 'Ready'),
        ('failed', 'Failed'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='datasets')
    title = models.CharField(max_length=255)
    source_file = models.FileField(upload_to=upload_path)
    file_type = models.CharField(max_length=10, choices=FILE_TYPES)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='processing')
    error_message = models.CharField(max_length=500, blank=True, default='')

    row_count = models.PositiveIntegerField(default=0)
    column_count = models.PositiveIntegerField(default=0)

    # Which real column in the uploaded file was mapped to each dashboard
    # role, e.g. {"value": "Revenue", "date": "Order Date", ...}
    column_map = models.JSONField(default=dict, blank=True)

    # Pre-computed KPI numbers, chart series and the top-products table.
    # Rebuilt once at upload time; the dashboard view just reads this back.
    summary = models.JSONField(default=dict, blank=True)

    # A capped copy of the parsed rows (list of dicts), used as grounding
    # context for the AI chatbot so it can answer specific questions.
    data_rows = models.JSONField(default=list, blank=True)

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.title} ({self.get_status_display()})'
