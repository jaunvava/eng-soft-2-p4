from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from clientes.models import Cliente
from core.models import Empresa, PerfilUsuario
from produtos.models import Produto

from .composicao import ComposicaoOS, GrupoItensOS, ItemOS
from .models import ItemOrdemServico, OrdemServico


class ComposicaoTests(SimpleTestCase):
    def test_item_vale_quantidade_vezes_preco(self):
        self.assertEqual(ItemOS('Filtro', Decimal('2'), Decimal('20.50')).total(), Decimal('41.00'))

    def test_grupo_soma_os_filhos(self):
        grupo = GrupoItensOS('Peças')
        grupo.adicionar(ItemOS('Filtro', Decimal('2'), Decimal('20')))
        grupo.adicionar(ItemOS('Óleo', Decimal('4'), Decimal('35')))
        self.assertEqual(grupo.total(), Decimal('180'))
        self.assertEqual(grupo.quantidade_itens(), 2)

    def test_grupo_vazio_vale_zero(self):
        self.assertEqual(GrupoItensOS('Vazio').total(), Decimal('0'))

    def test_grupo_dentro_de_grupo(self):
        kit = GrupoItensOS('Kit revisão')
        kit.adicionar(ItemOS('Filtro', Decimal('1'), Decimal('20')))
        kit.adicionar(ItemOS('Óleo', Decimal('4'), Decimal('35')))
        pecas = GrupoItensOS('Peças')
        pecas.adicionar(kit)
        pecas.adicionar(ItemOS('Lâmpada', Decimal('2'), Decimal('10')))
        self.assertEqual(pecas.total(), Decimal('180'))
        self.assertEqual(pecas.quantidade_itens(), 3)
        self.assertEqual([folha.descricao for folha in pecas.folhas()], ['Filtro', 'Óleo', 'Lâmpada'])

    def test_quem_usa_nao_distingue_folha_de_grupo(self):
        grupo = GrupoItensOS('Serviços')
        grupo.adicionar(ItemOS('Mão de obra', Decimal('1'), Decimal('80')))
        componentes = [ItemOS('Alinhamento', Decimal('1'), Decimal('60')), grupo]
        self.assertEqual(sum(c.total() for c in componentes), Decimal('140'))

    def test_composicao_da_os_separa_servicos_e_pecas(self):
        composicao = ComposicaoOS()
        composicao.adicionar_item(ItemOrdemServico(
            tipo='servico', descricao='Mão de obra', quantidade=Decimal('1'), preco_unitario=Decimal('100')))
        composicao.adicionar_item(ItemOrdemServico(
            tipo='peca', descricao='Filtro', quantidade=Decimal('2'), preco_unitario=Decimal('25')))
        self.assertEqual(composicao.servicos.total(), Decimal('100'))
        self.assertEqual(composicao.pecas.total(), Decimal('50'))
        self.assertEqual(composicao.total(), Decimal('150'))

    def test_grupos_sem_itens_ficam_fora_da_exibicao(self):
        composicao = ComposicaoOS()
        composicao.adicionar_item(ItemOrdemServico(
            tipo='peca', descricao='Filtro', quantidade=Decimal('1'), preco_unitario=Decimal('25')))
        self.assertEqual([g.descricao for g in composicao.grupos()], ['Peças'])


class ComposicaoViewTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='CMP', nome='Composite')
        self.cliente = Cliente.objects.create(empresa=self.empresa, nome='Cliente')
        self.filtro = Produto.objects.create(
            empresa=self.empresa, nome='Filtro', tipo='produto', estoque_atual=10, preco_venda=25)
        user = User.objects.create_user('admin-cmp', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=self.empresa, perfil='admin')
        self.client.login(username='admin-cmp', password='senha')

    def _criar_os(self):
        self.client.post(reverse('ordens:nova'), {
            'cliente': self.cliente.pk, 'status': 'aberta', 'prioridade': 'normal',
            'equipamento': 'Carro', 'defeito_reclamado': 'Revisão', 'garantia_dias': 30, 'desconto': '10',
            'item_tipo': ['servico', 'peca'],
            'item_produto': ['', str(self.filtro.pk)],
            'item_descricao': ['Mão de obra', 'Filtro'],
            'item_quantidade': ['1', '2'],
            'item_preco': ['100', '25'],
        })
        return OrdemServico.objects.get(empresa=self.empresa)

    def test_nova_os_calcula_os_valores_pela_composicao(self):
        ordem = self._criar_os()
        self.assertEqual(ordem.valor_servicos, Decimal('100'))
        self.assertEqual(ordem.valor_pecas, Decimal('50'))
        self.assertEqual(ordem.total, Decimal('140'))

    def test_detalhe_mostra_cada_grupo_com_subtotal(self):
        ordem = self._criar_os()
        response = self.client.get(reverse('ordens:detalhe', args=[ordem.pk]))
        self.assertContains(response, 'data-grupo="Serviços"')
        self.assertContains(response, 'data-grupo="Peças"')
        self.assertContains(response, 'Subtotal: R$ 50,00')

    def test_impressao_mostra_cada_grupo_com_subtotal(self):
        ordem = self._criar_os()
        response = self.client.get(reverse('ordens:imprimir', args=[ordem.pk]))
        self.assertContains(response, 'data-grupo="Peças"')
        self.assertContains(response, 'Subtotal Serviços: R$ 100,00')
