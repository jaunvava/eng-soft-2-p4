from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from clientes.models import Cliente
from core.models import Empresa, PerfilUsuario
from financeiro.models import ContaReceber

from .comandos import AlterarStatusOS
from .estados import TransicaoInvalida
from .models import HistoricoStatusOS, OrdemServico
from .observadores import (
    GerarContaReceberNaEntrega,
    MudancaStatusOS,
    ObservadorStatusOS,
    PublicadorStatusOS,
    RegistrarHistoricoStatus,
)


class ObservadorFalso(ObservadorStatusOS):
    def __init__(self):
        self.recebidos = []

    def receber(self, evento):
        self.recebidos.append(evento)


class PublicadorTests(SimpleTestCase):
    def _evento(self, novo='em_andamento'):
        return MudancaStatusOS(ordem=None, anterior='aberta', novo=novo)

    def test_publicar_avisa_todos_os_inscritos(self):
        publicador, a, b = PublicadorStatusOS(), ObservadorFalso(), ObservadorFalso()
        publicador.inscrever(a)
        publicador.inscrever(b)
        evento = self._evento()
        publicador.publicar(evento)
        self.assertEqual(a.recebidos, [evento])
        self.assertEqual(b.recebidos, [evento])

    def test_inscrever_duas_vezes_nao_duplica(self):
        publicador, a = PublicadorStatusOS(), ObservadorFalso()
        publicador.inscrever(a)
        publicador.inscrever(a)
        publicador.publicar(self._evento())
        self.assertEqual(len(a.recebidos), 1)

    def test_removido_nao_recebe_mais(self):
        publicador, a = PublicadorStatusOS(), ObservadorFalso()
        publicador.inscrever(a)
        publicador.remover(a)
        publicador.publicar(self._evento())
        self.assertEqual(a.recebidos, [])

    def test_inscrito_pode_se_remover_durante_a_publicacao(self):
        publicador = PublicadorStatusOS()

        class SaiDepoisDoPrimeiro(ObservadorFalso):
            def receber(self, evento):
                super().receber(evento)
                publicador.remover(self)

        primeiro, segundo = SaiDepoisDoPrimeiro(), ObservadorFalso()
        publicador.inscrever(primeiro)
        publicador.inscrever(segundo)
        publicador.publicar(self._evento())
        self.assertEqual(len(segundo.recebidos), 1)


class ObservadoresBase(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='OBS', nome='Observer')
        self.cliente = Cliente.objects.create(empresa=self.empresa, nome='Maria')
        self.user = User.objects.create_user('admin-obs', password='senha')
        PerfilUsuario.objects.create(user=self.user, empresa=self.empresa, perfil='admin')

    def _ordem(self, status='aberta', servicos='100', pecas='50'):
        return OrdemServico.objects.create(
            empresa=self.empresa, cliente=self.cliente, status=status,
            equipamento='Gol', defeito_reclamado='Revisão',
            valor_servicos=Decimal(servicos), valor_pecas=Decimal(pecas),
        )


class ObservadoresConcretosTests(ObservadoresBase):
    def test_historico_registra_a_mudanca(self):
        ordem = self._ordem()
        RegistrarHistoricoStatus().receber(
            MudancaStatusOS(ordem, 'aberta', 'em_andamento', self.user)
        )
        registro = HistoricoStatusOS.objects.get(ordem=ordem)
        self.assertEqual(
            (registro.status_anterior, registro.status_novo, registro.usuario),
            ('aberta', 'em_andamento', self.user),
        )

    def test_entrega_gera_conta_a_receber_e_avisa(self):
        ordem = self._ordem('pronta')
        evento = MudancaStatusOS(ordem, 'pronta', 'entregue', self.user)
        GerarContaReceberNaEntrega().receber(evento)
        conta = ContaReceber.objects.get(empresa=self.empresa)
        self.assertEqual(conta.cliente, self.cliente)
        self.assertEqual(conta.valor, Decimal('150'))
        self.assertEqual(conta.numero_titulo, f'OS-{ordem.numero}')
        self.assertEqual(conta.vencimento, date.today())
        self.assertEqual(conta.status, 'pendente')
        self.assertEqual(evento.avisos, [f'Conta a receber de R$ 150,00 gerada (título OS-{ordem.numero}).'])

    def test_outros_status_nao_geram_conta(self):
        ordem = self._ordem()
        GerarContaReceberNaEntrega().receber(MudancaStatusOS(ordem, 'aberta', 'pronta'))
        self.assertFalse(ContaReceber.objects.exists())

    def test_os_sem_valor_nao_gera_conta(self):
        ordem = self._ordem('pronta', servicos='0', pecas='0')
        GerarContaReceberNaEntrega().receber(MudancaStatusOS(ordem, 'pronta', 'entregue'))
        self.assertFalse(ContaReceber.objects.exists())

    def test_nao_gera_conta_repetida_para_a_mesma_os(self):
        ordem = self._ordem('pronta')
        observador = GerarContaReceberNaEntrega()
        observador.receber(MudancaStatusOS(ordem, 'pronta', 'entregue'))
        observador.receber(MudancaStatusOS(ordem, 'pronta', 'entregue'))
        self.assertEqual(ContaReceber.objects.count(), 1)


class ComandoPublicaTests(ObservadoresBase):
    def setUp(self):
        super().setUp()
        self.publicador = PublicadorStatusOS()
        self.observador = ObservadorFalso()
        self.publicador.inscrever(self.observador)

    def test_alterar_status_publica_a_mudanca(self):
        ordem = self._ordem()
        AlterarStatusOS(ordem, 'em_andamento', self.user, self.publicador).executar()
        [evento] = self.observador.recebidos
        self.assertEqual(
            (evento.ordem, evento.anterior, evento.novo, evento.usuario),
            (ordem, 'aberta', 'em_andamento', self.user),
        )

    def test_transicao_invalida_nao_publica(self):
        ordem = self._ordem('cancelada')
        with self.assertRaises(TransicaoInvalida):
            AlterarStatusOS(ordem, 'aberta', self.user, self.publicador).executar()
        self.assertEqual(self.observador.recebidos, [])

    def test_desfazer_publica_a_volta(self):
        ordem = self._ordem()
        comando = AlterarStatusOS(ordem, 'pronta', self.user, self.publicador)
        comando.executar()
        comando.desfazer()
        self.assertEqual(
            [(e.anterior, e.novo) for e in self.observador.recebidos],
            [('aberta', 'pronta'), ('pronta', 'aberta')],
        )


class FluxoStatusViewTests(ObservadoresBase):
    def setUp(self):
        super().setUp()
        self.client.login(username='admin-obs', password='senha')

    def test_criar_os_registra_o_status_inicial_no_historico(self):
        self.client.post(reverse('ordens:nova'), {
            'cliente': self.cliente.pk, 'status': 'aberta', 'prioridade': 'normal',
            'equipamento': 'Gol', 'defeito_reclamado': 'Revisão', 'garantia_dias': 30, 'desconto': 0,
        })
        ordem = OrdemServico.objects.get(empresa=self.empresa)
        registro = ordem.historico_status.get()
        self.assertEqual((registro.status_anterior, registro.status_novo, registro.usuario),
                         ('', 'aberta', self.user))

    def test_entregar_pela_tela_gera_a_conta_e_avisa(self):
        ordem = self._ordem('pronta')
        response = self.client.post(
            reverse('ordens:status', args=[ordem.pk]), {'status': 'entregue'}, follow=True,
        )
        self.assertTrue(ContaReceber.objects.filter(numero_titulo=f'OS-{ordem.numero}').exists())
        self.assertContains(response, 'Conta a receber de R$ 150,00 gerada')
        self.assertEqual(ordem.historico_status.get().status_novo, 'entregue')

    def test_detalhe_mostra_o_historico(self):
        ordem = self._ordem()
        self.client.post(reverse('ordens:status', args=[ordem.pk]), {'status': 'em_andamento'})
        response = self.client.get(reverse('ordens:detalhe', args=[ordem.pk]))
        self.assertContains(response, 'Histórico de Status')
        self.assertContains(response, 'admin-obs')
