from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Empresa, PerfilUsuario
from produtos.models import Produto


class FormularioOSMediatorTests(TestCase):
    def setUp(self):
        empresa = Empresa.objects.create(codigo='MED', nome='Mediator')
        Produto.objects.create(empresa=empresa, nome='Óleo "5W30"', tipo='produto', preco_venda=Decimal('1234.56'))
        user = User.objects.create_user('admin-med', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=empresa, perfil='admin')
        self.client.login(username='admin-med', password='senha')

    def test_formulario_carrega_o_mediador(self):
        response = self.client.get(reverse('ordens:nova'))
        self.assertContains(response, 'js/mediador_os.js')

    def test_campos_nao_se_chamam_diretamente(self):
        html = self.client.get(reverse('ordens:nova')).content.decode()
        for chamada_direta in ('onclick="addItemOS()"', 'onchange="recalcOS()"', 'onchange="selecionarProduto(this)"'):
            self.assertNotIn(chamada_direta, html)

    def test_linha_de_item_vem_de_um_modelo_com_os_produtos(self):
        response = self.client.get(reverse('ordens:nova'))
        self.assertContains(response, '<template id="modeloItemOS">')
        self.assertContains(response, 'data-acao="adicionar-item"')
        self.assertContains(response, 'data-preco="1234.56"')
        self.assertContains(response, 'data-nome="Óleo &quot;5W30&quot;"')
