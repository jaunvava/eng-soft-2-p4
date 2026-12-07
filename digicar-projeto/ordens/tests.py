from decimal import Decimal

from django.test import TestCase
from core.models import Empresa
from clientes.models import Cliente, Veiculo
from .models import OrdemServico
from django.contrib.auth.models import User
from django.urls import reverse
from core.models import PerfilUsuario
from produtos.models import Produto, MovimentoEstoque
from .comandos import AlterarStatusOS, BaixarPecaEstoque, Comando, ExecutorComandos


class OrdemVeiculoTests(TestCase):
    def test_ordem_pode_ser_consultada_por_veiculo(self):
        empresa = Empresa.objects.create(codigo='OS', nome='Oficina')
        cliente = Cliente.objects.create(empresa=empresa, nome='Cliente')
        veiculo = Veiculo.objects.create(cliente=cliente, placa='XYZ9A99', modelo='Gol')
        os = OrdemServico.objects.create(empresa=empresa, cliente=cliente, veiculo=veiculo,
            equipamento='Veículo', defeito_reclamado='Revisão')
        self.assertEqual(veiculo.ordens_servico.get(), os)

    def test_peca_na_ordem_baixa_estoque_e_registra_movimento(self):
        empresa = Empresa.objects.create(codigo='OS2', nome='Oficina 2')
        cliente = Cliente.objects.create(empresa=empresa, nome='Cliente')
        veiculo = Veiculo.objects.create(cliente=cliente, placa='QWE1A23', modelo='Uno')
        produto = Produto.objects.create(empresa=empresa, nome='Filtro', tipo='produto', estoque_atual=10, preco_venda=20)
        user = User.objects.create_user('admin-os', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=empresa, perfil='admin')
        self.client.login(username='admin-os', password='senha')
        response = self.client.post(reverse('ordens:nova'), {
            'cliente': cliente.pk, 'veiculo': veiculo.pk, 'status': 'aberta', 'prioridade': 'normal',
            'equipamento': 'Automóvel', 'defeito_reclamado': 'Revisão', 'garantia_dias': 30, 'desconto': 0,
            'item_tipo': ['peca'], 'item_produto': [str(produto.pk)], 'item_descricao': ['Filtro'],
            'item_quantidade': ['2'], 'item_preco': ['20'],
        })
        self.assertEqual(response.status_code, 302)
        produto.refresh_from_db()
        self.assertEqual(produto.estoque_atual, 8)
        self.assertTrue(MovimentoEstoque.objects.filter(produto=produto, tipo='saida', quantidade=2).exists())


class OrdemSemTecnicoTests(TestCase):
    def setUp(self):
        empresa = Empresa.objects.create(codigo='TEC', nome='Sem técnico')
        cliente = Cliente.objects.create(empresa=empresa, nome='Cliente')
        user = User.objects.create_user('admin-tec', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=empresa, perfil='admin')
        self.os = OrdemServico.objects.create(
            empresa=empresa, cliente=cliente, tecnico=None, equipamento='Carro', defeito_reclamado='Revisão',
        )
        self.client.login(username='admin-tec', password='senha')

    def test_lista_sem_tecnico(self):
        response = self.client.get(reverse('ordens:lista'))
        self.assertEqual(response.status_code, 200)

    def test_detalhe_sem_tecnico(self):
        response = self.client.get(reverse('ordens:detalhe', args=[self.os.pk]))
        self.assertEqual(response.status_code, 200)

    def test_imprimir_sem_tecnico(self):
        response = self.client.get(reverse('ordens:imprimir', args=[self.os.pk]))
        self.assertContains(response, 'Não atribuído')
        self.assertContains(response, 'Técnico Responsável')


class ComandoEstoqueTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='CMD', nome='Comandos')
        self.cliente = Cliente.objects.create(empresa=self.empresa, nome='Cliente')
        self.produto = Produto.objects.create(
            empresa=self.empresa, nome='Filtro', tipo='produto', estoque_atual=10, preco_venda=20,
        )
        self.user = User.objects.create_user('admin-cmd', password='senha')
        PerfilUsuario.objects.create(user=self.user, empresa=self.empresa, perfil='admin')

    def test_executar_tira_do_estoque(self):
        BaixarPecaEstoque(self.produto, Decimal('3'), 7, self.user).executar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual, 7)
        movimento = MovimentoEstoque.objects.get(produto=self.produto)
        self.assertEqual((movimento.tipo, movimento.motivo), ('saida', 'Utilização na OS #7'))

    def test_desfazer_devolve_o_que_executar_tirou(self):
        comando = BaixarPecaEstoque(self.produto, Decimal('3'), 7, self.user)
        comando.executar()
        comando.desfazer()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual, 10)
        self.assertEqual(
            list(MovimentoEstoque.objects.order_by('pk').values_list('tipo', flat=True)),
            ['saida', 'entrada'],
        )

    def test_estoque_insuficiente_nao_movimenta(self):
        with self.assertRaises(ValueError):
            BaixarPecaEstoque(self.produto, Decimal('11'), 7, self.user).executar()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual, 10)
        self.assertFalse(MovimentoEstoque.objects.exists())

    def test_executor_desfaz_na_ordem_inversa(self):
        ordem = []

        class ComandoFalso(Comando):
            def __init__(self, nome):
                self.nome = nome

            def executar(self):
                ordem.append(f'+{self.nome}')

            def desfazer(self):
                ordem.append(f'-{self.nome}')

        executor = ExecutorComandos()
        executor.executar(ComandoFalso('a'))
        executor.executar(ComandoFalso('b'))
        executor.desfazer_todos()
        self.assertEqual(ordem, ['+a', '+b', '-b', '-a'])
        self.assertEqual(executor.historico, ())

    def test_alterar_status_e_desfazer(self):
        os = OrdemServico.objects.create(
            empresa=self.empresa, cliente=self.cliente, equipamento='Carro', defeito_reclamado='Revisão',
        )
        comando = AlterarStatusOS(os, 'pronta')
        comando.executar()
        os.refresh_from_db()
        self.assertEqual(os.status, 'pronta')
        self.assertIsNotNone(os.data_conclusao)

        comando.desfazer()
        os.refresh_from_db()
        self.assertEqual(os.status, 'aberta')
        self.assertIsNone(os.data_conclusao)

    def test_excluir_os_devolve_as_pecas(self):
        self.client.login(username='admin-cmd', password='senha')
        self.client.post(reverse('ordens:nova'), {
            'cliente': self.cliente.pk, 'status': 'aberta', 'prioridade': 'normal',
            'equipamento': 'Automóvel', 'defeito_reclamado': 'Revisão', 'garantia_dias': 30, 'desconto': 0,
            'item_tipo': ['peca'], 'item_produto': [str(self.produto.pk)], 'item_descricao': ['Filtro'],
            'item_quantidade': ['4'], 'item_preco': ['20'],
        })
        os = OrdemServico.objects.get(empresa=self.empresa)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual, 6)

        response = self.client.post(reverse('ordens:excluir', args=[os.pk]))
        self.assertEqual(response.status_code, 302)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual, 10)
        estorno = MovimentoEstoque.objects.get(tipo='entrada')
        self.assertEqual(estorno.motivo, f'Estorno por exclusão da OS #{os.numero}')
        self.assertFalse(OrdemServico.objects.filter(pk=os.pk).exists())
