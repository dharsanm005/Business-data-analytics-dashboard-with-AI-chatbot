from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.HomeView.as_view(), name='home'),
    path('upload/', views.UploadView.as_view(), name='upload'),
    path('dashboard/<int:pk>/', views.DashboardDetailView.as_view(), name='detail'),
    path('dashboard/<int:pk>/delete/', views.DeleteDatasetView.as_view(), name='delete'),
]
