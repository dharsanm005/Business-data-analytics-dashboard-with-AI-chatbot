from django.urls import path
from . import views

app_name = 'chatbot'

urlpatterns = [
    path('<int:pk>/send/', views.send_message, name='send'),
    path('<int:pk>/history/', views.message_history, name='history'),
]
