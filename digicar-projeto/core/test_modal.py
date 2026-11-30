from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from clientes.models import Cliente
from core.middleware import ModalFormMiddleware
from core.models import Empresa, PerfilUsuario

FORMULARIOS = [
    'clientes:novo',
    'clientes:novo_veiculo',
    'fornecedores:novo',
    'produtos:novo',
    'orcamentos:novo',
    'ordens:nova',
    'financeiro:nova_conta_receber',
    'financeiro:nova_conta_pagar',
]

LISTAS = [
    ('clientes:lista', 'xl'),
    ('clientes:veiculos', 'lg'),
    ('fornecedores:lista', 'xl'),
    ('produtos:lista', 'xl'),
    ('orcamentos:lista', 'xl'),
    ('ordens:lista', 'xl'),
    ('financeiro:contas_receber', 'lg'),
    ('financeiro:contas_pagar', 'lg'),
]


class ModalCadastroTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='MOD', nome='Modal')
        self.usuario = User.objects.create_user('admin-modal', password='senha')
        PerfilUsuario.objects.create(user=self.usuario, empresa=self.empresa, perfil='admin')
        self.client.login(username='admin-modal', password='senha')

    def test_formularios_no_modal_usam_o_layout_sem_menu(self):
        for nome in FORMULARIOS:
            with self.subTest(nome):
                response = self.client.get(reverse(nome), {'modal': '1'})
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'base_modal.html')
                self.assertTemplateNotUsed(response, 'base.html')
                self.assertContains(response, 'id="modal-pagina"')
                self.assertNotContains(response, 'id="sidebar"')
                self.assertContains(response, 'data-modal-fechar')
                self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')

    def test_formularios_fora_do_modal_continuam_iguais(self):
        for nome in FORMULARIOS:
            with self.subTest(nome):
                response = self.client.get(reverse(nome))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, 'base.html')
                self.assertTemplateNotUsed(response, 'base_modal.html')
                self.assertEqual(response['X-Frame-Options'], 'DENY')

    def test_listas_abrem_o_cadastro_no_modal(self):
        for nome, tamanho in LISTAS:
            with self.subTest(nome):
                response = self.client.get(reverse(nome))
                self.assertContains(response, f'data-modal-form data-modal-tamanho="{tamanho}"')
                self.assertContains(response, 'js/modal_form.js')

    def test_novo_veiculo_do_cliente_abre_no_modal(self):
        cliente = Cliente.objects.create(empresa=self.empresa, nome='Ana')
        response = self.client.get(reverse('clientes:detalhe', args=[cliente.pk]))
        self.assertContains(response, 'data-modal-form data-modal-tamanho="lg">Novo veículo</a>')

    def test_cadastro_com_sucesso_avisa_a_pagina_principal_sem_consumir_a_mensagem(self):
        response = self.client.post(
            reverse('clientes:novo') + '?modal=1', {'nome': 'Bia', 'tipo': 'PF', 'ativo': 'on'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'window.parent.ModalForm.concluir')
        self.assertContains(response, '"/clientes/"')
        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')
        self.assertTrue(Cliente.objects.filter(empresa=self.empresa, nome='Bia').exists())

        lista = self.client.get(reverse('clientes:lista'))
        self.assertContains(lista, 'Cliente cadastrado com sucesso!')

    def test_erro_no_cadastro_continua_no_modal(self):
        response = self.client.post(reverse('ordens:nova') + '?modal=1', {})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'base_modal.html')
        self.assertContains(response, 'Selecione um cliente da lista.')

    def test_sessao_expirada_leva_ao_login_pela_pagina_principal(self):
        self.client.logout()
        response = self.client.get(reverse('clientes:novo'), {'modal': '1'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'window.parent.ModalForm.concluir')
        self.assertContains(response, 'next=')

    def test_bloqueio_de_perfil_aparece_dentro_do_modal(self):
        operador = User.objects.create_user('operador-modal', password='senha')
        PerfilUsuario.objects.create(user=operador, empresa=self.empresa, perfil='operador')
        self.client.login(username='operador-modal', password='senha')
        response = self.client.post(reverse('clientes:novo') + '?modal=1', {'nome': 'Caio'})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response['X-Frame-Options'], 'SAMEORIGIN')

    def test_destino_nao_fecha_o_script(self):
        response = ModalFormMiddleware._concluir('/x/?q=</script><script>alert(1)</script>')
        self.assertEqual(response.content.decode().count('</script>'), 1)
