from abc import ABC, abstractmethod
from produtos.models import MovimentoEstoque
from .observadores import MudancaStatusOS, publicador_status_os


class Comando(ABC):

    @abstractmethod
    def executar(self) -> None:
        ...

    @abstractmethod
    def desfazer(self) -> None:
        ...


class BaixarPecaEstoque(Comando):

    def __init__(self, produto, quantidade, numero_os, usuario):
        self.produto = produto
        self.quantidade = quantidade
        self.numero_os = numero_os
        self.usuario = usuario

    def executar(self):
        if self.produto.estoque_atual < self.quantidade:
            raise ValueError(
                f'Estoque insuficiente para {self.produto.nome}. '
                f'Disponível: {self.produto.estoque_atual}.'
            )
        self._movimentar(-self.quantidade, 'saida', f'Utilização na OS #{self.numero_os}')

    def desfazer(self):
        self._movimentar(self.quantidade, 'entrada', f'Estorno por exclusão da OS #{self.numero_os}')

    def _movimentar(self, variacao, tipo, motivo):
        anterior = self.produto.estoque_atual
        self.produto.estoque_atual += variacao
        self.produto.save(update_fields=['estoque_atual', 'atualizado_em'])
        MovimentoEstoque.objects.create(
            produto=self.produto, tipo=tipo, quantidade=self.quantidade,
            estoque_anterior=anterior, estoque_posterior=self.produto.estoque_atual,
            motivo=motivo, usuario=self.usuario,
        )


class AlterarStatusOS(Comando):

    def __init__(self, ordem, novo_status, usuario=None, publicador=None):
        self.ordem = ordem
        self.novo_status = novo_status
        self.usuario = usuario
        self.publicador = publicador if publicador is not None else publicador_status_os
        self.evento = None
        self._status_anterior = None
        self._conclusao_anterior = None

    def executar(self):
        self._status_anterior = self.ordem.status
        self._conclusao_anterior = self.ordem.data_conclusao
        self.ordem.mudar_status(self.novo_status)
        self.ordem.save()
        self._publicar(self._status_anterior, self.ordem.status)

    def desfazer(self):
        atual = self.ordem.status
        self.ordem.status = self._status_anterior
        self.ordem.data_conclusao = self._conclusao_anterior
        self.ordem.save()
        self._publicar(atual, self._status_anterior)

    def _publicar(self, anterior, novo):
        self.evento = MudancaStatusOS(self.ordem, anterior, novo, self.usuario)
        self.publicador.publicar(self.evento)


class ExecutorComandos:

    def __init__(self):
        self._historico = []

    def executar(self, comando: Comando):
        comando.executar()
        self._historico.append(comando)

    def registrar(self, comando: Comando):
        self._historico.append(comando)

    def desfazer_todos(self):
        while self._historico:
            self._historico.pop().desfazer()

    @property
    def historico(self):
        return tuple(self._historico)
