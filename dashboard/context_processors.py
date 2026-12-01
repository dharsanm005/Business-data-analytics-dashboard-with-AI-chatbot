from .models import Dataset


def sidebar_datasets(request):
    """Makes the user's ready datasets available to every template for the sidebar switcher."""
    if request.user.is_authenticated:
        return {'sidebar_datasets': Dataset.objects.filter(user=request.user, status='ready')}
    return {'sidebar_datasets': []}
