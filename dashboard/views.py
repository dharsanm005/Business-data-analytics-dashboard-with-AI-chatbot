import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.conf import settings

from .models import Dataset
from chatbot.models import ChatMessage
from .analysis import (
    parse_file_to_dataframe,
    detect_columns,
    build_summary,
    dataframe_to_capped_records,
    DataAnalysisError,
)

ALLOWED_EXTENSIONS = {'.csv': 'csv', '.docx': 'docx', '.xlsx': 'xlsx', '.xls': 'xlsx'}


class HomeView(LoginRequiredMixin, View):
    """Landing spot after login: go to the most recent dashboard, or to Upload if none yet."""

    def get(self, request):
        latest = Dataset.objects.filter(user=request.user, status='ready').first()
        if latest:
            return redirect('dashboard:detail', pk=latest.pk)
        return redirect('dashboard:upload')


class UploadView(LoginRequiredMixin, View):
    template_name = 'dashboard/upload.html'

    def get(self, request):
        datasets = Dataset.objects.filter(user=request.user)
        return render(request, self.template_name, {'datasets': datasets, 'active_nav': 'upload'})

    def post(self, request):
        uploaded_file = request.FILES.get('data_file')
        datasets = Dataset.objects.filter(user=request.user)
        ctx = {'datasets': datasets, 'active_nav': 'upload'}

        if not uploaded_file:
            messages.error(request, 'Please choose a CSV, Excel, or Word file to upload.')
            return render(request, self.template_name, ctx)

        ext = os.path.splitext(uploaded_file.name)[1].lower()
        file_type = ALLOWED_EXTENSIONS.get(ext)
        if not file_type:
            messages.error(request, 'Unsupported file type. Please upload a .csv, .xlsx, or .docx file.')
            return render(request, self.template_name, ctx)

        if uploaded_file.size > settings.MAX_UPLOAD_SIZE:
            limit_mb = settings.MAX_UPLOAD_SIZE // (1024 * 1024)
            messages.error(request, f'That file is too large. Please upload a file under {limit_mb} MB.')
            return render(request, self.template_name, ctx)

        dataset = Dataset.objects.create(
            user=request.user,
            title=os.path.splitext(uploaded_file.name)[0][:255],
            source_file=uploaded_file,
            file_type=file_type,
        )

        try:
            df = parse_file_to_dataframe(dataset.source_file, file_type)
            columns = detect_columns(df)
            summary = build_summary(df, columns)

            dataset.row_count = len(df)
            dataset.column_count = df.shape[1]
            dataset.column_map = columns
            dataset.summary = summary
            dataset.data_rows = dataframe_to_capped_records(df)
            dataset.status = 'ready'
            dataset.save()
        except DataAnalysisError as exc:
            dataset.status = 'failed'
            dataset.error_message = str(exc)
            dataset.save()
            messages.error(request, str(exc))
            return redirect('dashboard:upload')
        except Exception:
            dataset.status = 'failed'
            dataset.error_message = 'Something unexpected went wrong while reading this file.'
            dataset.save()
            messages.error(request, 'Something unexpected went wrong while reading this file. Please double-check the format and try again.')
            return redirect('dashboard:upload')

        messages.success(request, f'"{dataset.title}" is ready — here is your dashboard.')
        return redirect('dashboard:detail', pk=dataset.pk)


class DashboardDetailView(LoginRequiredMixin, View):
    template_name = 'dashboard/dashboard.html'

    def get(self, request, pk):
        dataset = get_object_or_404(Dataset, pk=pk, user=request.user)
        all_datasets = Dataset.objects.filter(user=request.user, status='ready')
        chat_history = list(
            ChatMessage.objects.filter(dataset=dataset, user=request.user)
            .order_by('created_at')
            .values('role', 'content')
        )
        return render(request, self.template_name, {
            'dataset': dataset,
            'summary': dataset.summary,
            'all_datasets': all_datasets,
            'chat_history': chat_history,
            'active_nav': 'dashboard',
        })


class DeleteDatasetView(LoginRequiredMixin, View):
    def post(self, request, pk):
        dataset = get_object_or_404(Dataset, pk=pk, user=request.user)
        title = dataset.title
        dataset.source_file.delete(save=False)
        dataset.delete()
        messages.success(request, f'"{title}" was deleted.')
        return redirect('dashboard:upload')
