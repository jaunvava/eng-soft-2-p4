import json
from dataclasses import FrozenInstanceError
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from core.models import Empresa, PerfilUsuario

from .memento import HistoricoEdicoes, ProdutoMemento
from .models import Produto


def produto_em_memoria(pk=1, **dados):
    valores = dict(
        pk=pk, tipo='produto', codigo='789', nome='Filtro de óleo', unidade='UN',
        preco_custo=Decimal('12.00'), preco_venda=Decimal('20.00'),
        estoque_atual=Decimal('10.000'), estoque_minimo=Decimal('2.000'), ativo=True,
    )
    valores.update(dados)
    return Produto(**valores)


class ProdutoMementoTests(SimpleTestCase):
    def test_restaurar_volta_os_dados_do_cadastro(self):
        produto = produto_em_memoria()
        retrato = produto.criar_memento()
        produto.nome, produto.preco_venda, produto.ativo = 'Outro nome', Decimal('99.90'), False
        produto.restaurar(retrato)
        self.assertEqual(
            (produto.nome, produto.preco_venda, produto.ativo),
            ('Filtro de óleo', Decimal('20.00'), True),
        )

    def test_estoque_atual_fica_fora_do_retrato(self):
        produto = produto_em_memoria()
        retrato = produto.criar_memento()
        produto.estoque_atual = Decimal('3')
        produto.restaurar(retrato)
        self.assertEqual(produto.estoque_atual, Decimal('3'))

    def test_retrato_nao_pode_ser_alterado(self):
        retrato = produto_em_memoria().criar_memento()
        with self.assertRaises(FrozenInstanceError):
            retrato.produto_id = 2

    def test_retrato_de_outro_produto_e_recusado(self):
        retrato = produto_em_memoria(pk=1).criar_memento()
        with self.assertRaises(ValueError):
            produto_em_memoria(pk=2).restaurar(retrato)

    def test_valores_iguais_em_formatos_diferentes_dao_o_mesmo_retrato(self):
        do_banco = produto_em_memoria()
        do_formulario = produto_em_memoria(preco_venda='20', preco_custo='12.0', estoque_minimo='2')
        self.assertEqual(do_banco.criar_memento().estado_igual(do_formulario.criar_memento()), True)

    def test_retrato_vai_para_a_sessao_e_volta_igual(self):
        retrato = produto_em_memoria().criar_memento()
        texto = json.dumps(retrato.para_dict())
        self.assertEqual(ProdutoMemento.de_dict(json.loads(texto)), retrato)


class HistoricoEdicoesTests(SimpleTestCase):
    def setUp(self):
        self.sessao = {}
        self.historico = HistoricoEdicoes(self.sessao)

    def _retrato(self, pk=1, nome='Filtro'):
        return produto_em_memoria(pk=pk, nome=nome).criar_memento()

    def test_desfazer_devolve_do_mais_recente_para_o_mais_antigo(self):
        primeiro, segundo = self._retrato(nome='v1'), self._retrato(nome='v2')
        self.historico.guardar(primeiro)
        self.historico.guardar(segundo)
        self.assertEqual(self.historico.desfazer(1), segundo)
        self.assertEqual(self.historico.desfazer(1), primeiro)
        self.assertIsNone(self.historico.desfazer(1))

    def test_guarda_no_maximo_o_limite_por_produto(self):
        for i in range(HistoricoEdicoes.LIMITE + 2):
            self.historico.guardar(self._retrato(nome=f'v{i}'))
        self.assertEqual(self.historico.quantidade(1), HistoricoEdicoes.LIMITE)

    def test_cada_produto_tem_a_sua_pilha(self):
        self.historico.guardar(self._retrato(pk=1))
        self.historico.guardar(self._retrato(pk=2))
        self.historico.desfazer(1)
        self.assertEqual(self.historico.quantidade(1), 0)
        self.assertEqual(self.historico.quantidade(2), 1)
        self.assertEqual(self.historico.produtos_com_historico(), {2})

    def test_sessao_guarda_so_dados_simples(self):
        self.historico.guardar(self._retrato())
        json.dumps(self.sessao)


class DesfazerEdicaoViewTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='MEM', nome='Memento')
        self.produto = Produto.objects.create(
            empresa=self.empresa, nome='Filtro', tipo='produto', codigo='123', unidade='UN',
            preco_custo=Decimal('10'), preco_venda=Decimal('20'),
            estoque_atual=Decimal('10'), estoque_minimo=Decimal('2'),
        )
        user = User.objects.create_user('admin-mem', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=self.empresa, perfil='admin')
        self.client.login(username='admin-mem', password='senha')

    def _editar(self, **mudancas):
        dados = {
            'ativo': 'on', 'tipo': 'produto', 'codigo': '123', 'nome': 'Filtro', 'unidade': 'UN',
            'preco_custo': '10.00', 'preco_venda': '20.00', 'estoque_atual': '10', 'estoque_minimo': '2',
        }
        dados.update(mudancas)
        return self.client.post(reverse('produtos:editar', args=[self.produto.pk]), dados)

    def _desfazer(self, **extra):
        return self.client.post(
            reverse('produtos:desfazer_edicao', args=[self.produto.pk]), extra, follow=True,
        )

    def test_desfazer_volta_a_edicao_anterior(self):
        self._editar(nome='Filtro Premium', preco_venda='35.00')
        response = self._desfazer()
        self.produto.refresh_from_db()
        self.assertEqual((self.produto.nome, self.produto.preco_venda), ('Filtro', Decimal('20')))
        self.assertContains(response, 'desfeita')

    def test_desfazer_duas_vezes_volta_duas_edicoes(self):
        self._editar(nome='Versão 2')
        self._editar(nome='Versão 3')
        self._desfazer()
        self._desfazer()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.nome, 'Filtro')

    def test_salvar_sem_mudar_nada_nao_cria_desfazer(self):
        self._editar()
        response = self._desfazer()
        self.assertContains(response, 'Não há edição')

    def test_desfazer_nao_mexe_no_estoque(self):
        self._editar(nome='Filtro Premium', estoque_atual='7')
        self._desfazer()
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.nome, 'Filtro')
        self.assertEqual(self.produto.estoque_atual, Decimal('7'))

    def test_produto_de_outra_empresa_nao_e_desfeito(self):
        outra = Empresa.objects.create(codigo='OUT', nome='Outra')
        alheio = Produto.objects.create(empresa=outra, nome='Alheio')
        response = self.client.post(reverse('produtos:desfazer_edicao', args=[alheio.pk]))
        self.assertEqual(response.status_code, 404)

    def test_telas_mostram_o_botao_so_depois_de_editar(self):
        url_desfazer = reverse('produtos:desfazer_edicao', args=[self.produto.pk])
        self.assertNotContains(self.client.get(reverse('produtos:lista')), url_desfazer)
        self._editar(nome='Filtro Premium')
        self.assertContains(self.client.get(reverse('produtos:lista')), url_desfazer)
        self.assertContains(
            self.client.get(reverse('produtos:editar', args=[self.produto.pk])), 'Desfazer última edição',
        )

    def test_desfazer_pela_lista_volta_para_a_lista(self):
        self._editar(nome='Filtro Premium')
        response = self._desfazer(voltar='lista')
        self.assertEqual(response.redirect_chain[-1][0], reverse('produtos:lista'))
