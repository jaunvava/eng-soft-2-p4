import json

from django.http import HttpResponse

REDIRECIONAMENTOS = (301, 302, 303, 307, 308)


class ModalFormMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.GET.get('modal') != '1':
            return response
        if response.status_code in REDIRECIONAMENTOS and response.has_header('Location'):
            response = self._concluir(response['Location'])
        response['X-Frame-Options'] = 'SAMEORIGIN'
        return response

    @staticmethod
    def _concluir(destino):
        url = json.dumps(destino).replace('<', '\\u003c')
        return HttpResponse(
            '<!DOCTYPE html><meta charset="utf-8"><script>'
            '(function (url) {'
            'if (window.parent !== window && window.parent.ModalForm) { window.parent.ModalForm.concluir(url); }'
            ' else { window.location.replace(url); }'
            f'}})({url});'
            '</script>'
        )


class TenantMiddleware:
    """
    Middleware multi-tenant: injeta request.empresa com base no perfil do usuário logado.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.empresa = None
        if request.user.is_authenticated:
            try:
                request.empresa = request.user.perfil.empresa
            except Exception:
                pass
        response = self.get_response(request)
        return response
