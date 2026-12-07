from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.models import Cliente
from core.models import Empresa, PerfilUsuario

from .estados import ESTADOS, TransicaoInvalida, estado_de, estados_iniciais
from .models import OrdemServico


class EstadosOSTests(SimpleTestCase):
    def test_cada_status_do_model_tem_um_estado_com_o_mesmo_nome(self):
        self.assertEqual(
            [(e.codigo, e.nome) for e in ESTADOS.values()],
            list(OrdemServico.STATUS_CHOICES),
        )

    def test_ordem_entrega_o_objeto_do_seu_estado(self):
        ordem = OrdemServico(status='aguardando_peca')
        self.assertIs(ordem.estado, ESTADOS['aguardando_peca'])

    def test_entregue_e_cancelada_sao_finais(self):
        finais = [codigo for codigo, estado in ESTADOS.items() if estado.final]
        self.assertEqual(finais, ['entregue', 'cancelada'])

    def test_transicoes_permitidas(self):
        self.assertEqual(
            {codigo: estado.proximos for codigo, estado in ESTADOS.items()},
            {
                'aberta': ('em_andamento', 'aguardando_peca', 'pronta', 'cancelada'),
                'em_andamento': ('aguardando_peca', 'pronta', 'cancelada'),
                'aguardando_peca': ('em_andamento', 'cancelada'),
                'pronta': ('entregue', 'em_andamento', 'cancelada'),
                'entregue': (),
                'cancelada': (),
            },
        )

    def test_opcoes_listam_as_transicoes_com_o_nome(self):
        self.assertEqual(
            estado_de('aguardando_peca').opcoes(),
            [('em_andamento', 'Em Andamento'), ('cancelada', 'Cancelada')],
        )

    def test_transicao_invalida_nao_altera_a_ordem(self):
        ordem = OrdemServico(status='entregue')
        with self.assertRaisesMessage(TransicaoInvalida, 'Entregue'):
            ordem.mudar_status('aberta')
        self.assertEqual(ordem.status, 'entregue')

    def test_status_inexistente_e_transicao_invalida(self):
        ordem = OrdemServico(status='aberta')
        with self.assertRaises(TransicaoInvalida):
            ordem.mudar_status('voando')
        self.assertEqual(ordem.status, 'aberta')

    def test_transicao_invalida_e_um_value_error(self):
        self.assertTrue(issubclass(TransicaoInvalida, ValueError))

    def test_ficar_pronta_preenche_a_data_de_conclusao(self):
        ordem = OrdemServico(status='em_andamento')
        ordem.mudar_status('pronta')
        self.assertEqual(ordem.status, 'pronta')
        self.assertIsNotNone(ordem.data_conclusao)

    def test_voltar_para_em_andamento_limpa_a_data_de_conclusao(self):
        ordem = OrdemServico(status='pronta', data_conclusao=timezone.now())
        ordem.mudar_status('em_andamento')
        self.assertIsNone(ordem.data_conclusao)

    def test_entregar_mantem_a_data_em_que_ficou_pronta(self):
        concluida = timezone.now() - timezone.timedelta(days=2)
        ordem = OrdemServico(status='pronta', data_conclusao=concluida)
        ordem.mudar_status('entregue')
        self.assertEqual(ordem.data_conclusao, concluida)

    def test_os_nova_so_comeca_em_estado_inicial(self):
        self.assertEqual(
            [e.codigo for e in estados_iniciais()],
            ['aberta', 'em_andamento', 'aguardando_peca'],
        )


class StatusOSViewTests(TestCase):
    def setUp(self):
        self.empresa = Empresa.objects.create(codigo='EST', nome='Estados')
        self.cliente = Cliente.objects.create(empresa=self.empresa, nome='Cliente')
        user = User.objects.create_user('admin-est', password='senha')
        PerfilUsuario.objects.create(user=user, empresa=self.empresa, perfil='admin')
        self.client.login(username='admin-est', password='senha')

    def _ordem(self, status='aberta'):
        return OrdemServico.objects.create(
            empresa=self.empresa, cliente=self.cliente, status=status,
            equipamento='Carro', defeito_reclamado='Revisão',
        )

    def test_transicao_valida_muda_o_status(self):
        ordem = self._ordem()
        self.client.post(reverse('ordens:status', args=[ordem.pk]), {'status': 'em_andamento'})
        ordem.refresh_from_db()
        self.assertEqual(ordem.status, 'em_andamento')

    def test_transicao_invalida_avisa_e_nao_muda(self):
        ordem = self._ordem('entregue')
        response = self.client.post(
            reverse('ordens:status', args=[ordem.pk]), {'status': 'aberta'}, follow=True,
        )
        ordem.refresh_from_db()
        self.assertEqual(ordem.status, 'entregue')
        self.assertContains(response, 'não pode')

    def test_detalhe_oferece_so_as_transicoes_validas(self):
        ordem = self._ordem('aguardando_peca')
        response = self.client.get(reverse('ordens:detalhe', args=[ordem.pk]))
        self.assertContains(response, 'value="em_andamento"')
        self.assertContains(response, 'value="cancelada"')
        self.assertNotContains(response, 'value="pronta"')
        self.assertNotContains(response, 'value="entregue"')

    def test_detalhe_de_os_finalizada_nao_tem_formulario_de_status(self):
        ordem = self._ordem('cancelada')
        response = self.client.get(reverse('ordens:detalhe', args=[ordem.pk]))
        self.assertNotContains(response, reverse('ordens:status', args=[ordem.pk]))
        self.assertContains(response, 'Status final')

    def test_formulario_de_nova_os_oferece_so_estados_iniciais(self):
        response = self.client.get(reverse('ordens:nova'))
        self.assertContains(response, 'value="aguardando_peca"')
        self.assertNotContains(response, 'value="entregue"')

    def test_os_nao_pode_ser_criada_ja_entregue(self):
        self.client.post(reverse('ordens:nova'), {
            'cliente': self.cliente.pk, 'status': 'entregue', 'prioridade': 'normal',
            'equipamento': 'Carro', 'defeito_reclamado': 'Revisão', 'garantia_dias': 30, 'desconto': 0,
        })
        self.assertFalse(OrdemServico.objects.filter(empresa=self.empresa).exists())
