from django.utils import translation


class ArabicDefaultMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = request.session.get('django_language')
        if not lang:
            lang = request.COOKIES.get('django_language')
        if not lang:
            lang = 'ar'
        translation.activate(lang)
        request.LANGUAGE_CODE = lang
        response = self.get_response(request)
        response.setdefault('Content-Language', lang)
        return response
