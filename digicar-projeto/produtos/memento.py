from dataclasses import dataclass, field


@dataclass(frozen=True)
class ProdutoMemento:
    produto_id: int
    _estado: tuple = field(repr=False)

    def estado_igual(self, outro: 'ProdutoMemento') -> bool:
        return self._estado == outro._estado

    def para_dict(self) -> dict:
        return {'produto_id': self.produto_id, 'estado': [list(par) for par in self._estado]}

    @classmethod
    def de_dict(cls, dados: dict) -> 'ProdutoMemento':
        return cls(dados['produto_id'], tuple(tuple(par) for par in dados['estado']))


class HistoricoEdicoes:

    CHAVE_SESSAO = 'produtos_historico_edicoes'
    LIMITE = 5

    def __init__(self, sessao):
        self._sessao = sessao

    def _pilhas(self) -> dict:
        return self._sessao.get(self.CHAVE_SESSAO, {})

    def _gravar(self, pilhas: dict) -> None:
        self._sessao[self.CHAVE_SESSAO] = pilhas

    def guardar(self, memento: ProdutoMemento) -> None:
        pilhas = self._pilhas()
        pilha = pilhas.setdefault(str(memento.produto_id), [])
        pilha.append(memento.para_dict())
        del pilha[:-self.LIMITE]
        self._gravar(pilhas)

    def desfazer(self, produto_id) -> 'ProdutoMemento | None':
        pilhas = self._pilhas()
        pilha = pilhas.get(str(produto_id))
        if not pilha:
            return None
        dados = pilha.pop()
        if not pilha:
            del pilhas[str(produto_id)]
        self._gravar(pilhas)
        return ProdutoMemento.de_dict(dados)

    def quantidade(self, produto_id) -> int:
        return len(self._pilhas().get(str(produto_id), []))

    def produtos_com_historico(self) -> set:
        return {int(pk) for pk, pilha in self._pilhas().items() if pilha}
