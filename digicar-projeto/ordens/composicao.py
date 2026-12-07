from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Iterator


class ComponenteOS(ABC):

    def __init__(self, descricao: str):
        self.descricao = descricao

    @abstractmethod
    def total(self) -> Decimal:
        ...

    @abstractmethod
    def folhas(self) -> Iterator['ItemOS']:
        ...

    def quantidade_itens(self) -> int:
        return sum(1 for _ in self.folhas())


class ItemOS(ComponenteOS):

    def __init__(self, descricao, quantidade, preco_unitario, tipo='servico', item=None):
        super().__init__(descricao)
        self.quantidade = Decimal(quantidade)
        self.preco_unitario = Decimal(preco_unitario)
        self.tipo = tipo
        self.item = item

    @classmethod
    def do_item(cls, item):
        return cls(item.descricao, item.quantidade, item.preco_unitario, item.tipo, item)

    def total(self):
        return self.quantidade * self.preco_unitario

    def folhas(self):
        yield self


class GrupoItensOS(ComponenteOS):

    def __init__(self, descricao: str):
        super().__init__(descricao)
        self._filhos = []

    def adicionar(self, componente: ComponenteOS) -> ComponenteOS:
        self._filhos.append(componente)
        return componente

    def remover(self, componente: ComponenteOS) -> None:
        self._filhos.remove(componente)

    @property
    def filhos(self):
        return tuple(self._filhos)

    def total(self):
        return sum((filho.total() for filho in self._filhos), Decimal('0'))

    def folhas(self):
        for filho in self._filhos:
            yield from filho.folhas()


class ComposicaoOS(GrupoItensOS):

    def __init__(self):
        super().__init__('Ordem de Serviço')
        self.servicos = self.adicionar(GrupoItensOS('Serviços'))
        self.pecas = self.adicionar(GrupoItensOS('Peças'))

    @classmethod
    def da_ordem(cls, ordem) -> 'ComposicaoOS':
        composicao = cls()
        for item in ordem.itens.order_by('pk'):
            composicao.adicionar_item(item)
        return composicao

    def adicionar_item(self, item) -> ItemOS:
        grupo = self.pecas if item.tipo == 'peca' else self.servicos
        return grupo.adicionar(ItemOS.do_item(item))

    def grupos(self) -> list:
        return [grupo for grupo in self.filhos if grupo.quantidade_itens()]
