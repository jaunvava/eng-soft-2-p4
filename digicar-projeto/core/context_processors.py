from digicar import __version__


def empresa_context(request):
    """Disponibiliza a empresa do tenant e a versão do sistema em todos os templates."""
    empresa = getattr(request, 'empresa', None)
    return {'empresa': empresa, 'versao_sistema': __version__}


def layout_context(request):
    modal = request.GET.get('modal') == '1'
    return {'base_template': 'base_modal.html' if modal else 'base.html'}
