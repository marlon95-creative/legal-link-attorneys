from django.http import JsonResponse


def health(request):
    return JsonResponse({'status': 'UP'})


def not_found(request, exception=None):
    return JsonResponse({'status': 404, 'error': 'NOT_FOUND', 'message': 'Not found.'}, status=404)


def server_error(request):
    return JsonResponse({'status': 500, 'error': 'SERVER_ERROR', 'message': 'Something went wrong.'}, status=500)
