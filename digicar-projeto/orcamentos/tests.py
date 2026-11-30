from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from clientes.models import Cliente
from core.models import Empresa, PerfilUsuario

from .models import Orcamento


class OrcamentoSemVendedorTests(TestCase):
    def setUp(self):
        empresa = Empresa.objects.create(codigo='ORC', nome='Orçamentos')
        cliente = Cliente.objects.create(empresa=empresa, nome='Cliente')
        user = User.objects.create_user('admin-orc', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=empresa, perfil='admin')
        self.orcamento = Orcamento.objects.create(
            empresa=empresa, cliente=cliente, vendedor=None, validade=date(2026, 12, 31),
        )
        self.client.login(username='admin-orc', password='senha')

    def test_detalhe_sem_vendedor(self):
        response = self.client.get(reverse('orcamentos:detalhe', args=[self.orcamento.pk]))
        self.assertContains(response, '<strong>Vendedor:</strong> —', html=False)

    def test_imprimir_sem_vendedor(self):
        response = self.client.get(reverse('orcamentos:imprimir', args=[self.orcamento.pk]))
        self.assertContains(response, 'Não informado')
