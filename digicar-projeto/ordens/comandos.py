from abc import ABC, abstractmethod

from django.utils import timezone

from produtos.models import MovimentoEstoque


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

    STATUS_DE_CONCLUSAO = ('pronta', 'entregue')

    def __init__(self, ordem, novo_status):
        self.ordem = ordem
        self.novo_status = novo_status
        self._status_anterior = None
        self._conclusao_anterior = None

    def executar(self):
        self._status_anterior = self.ordem.status
        self._conclusao_anterior = self.ordem.data_conclusao
        self.ordem.status = self.novo_status
        if self.novo_status in self.STATUS_DE_CONCLUSAO:
            self.ordem.data_conclusao = timezone.now()
        self.ordem.save()

    def desfazer(self):
        self.ordem.status = self._status_anterior
        self.ordem.data_conclusao = self._conclusao_anterior
        self.ordem.save()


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
