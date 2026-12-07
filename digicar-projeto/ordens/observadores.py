from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from core.formatacao import formatar_moeda
from financeiro.models import ContaReceber

from .models import HistoricoStatusOS


@dataclass
class MudancaStatusOS:
    ordem: Any
    anterior: str
    novo: str
    usuario: Any = None
    avisos: list = field(default_factory=list)


class ObservadorStatusOS(ABC):

    @abstractmethod
    def receber(self, evento: MudancaStatusOS) -> None:
        ...


class PublicadorStatusOS:

    def __init__(self):
        self._inscritos = []

    def inscrever(self, observador: ObservadorStatusOS) -> None:
        if observador not in self._inscritos:
            self._inscritos.append(observador)

    def remover(self, observador: ObservadorStatusOS) -> None:
        if observador in self._inscritos:
            self._inscritos.remove(observador)

    def publicar(self, evento: MudancaStatusOS) -> None:
        for observador in list(self._inscritos):
            observador.receber(evento)

    @property
    def inscritos(self):
        return tuple(self._inscritos)


class RegistrarHistoricoStatus(ObservadorStatusOS):

    def receber(self, evento):
        HistoricoStatusOS.objects.create(
            ordem=evento.ordem,
            status_anterior=evento.anterior or '',
            status_novo=evento.novo,
            usuario=evento.usuario,
        )


class GerarContaReceberNaEntrega(ObservadorStatusOS):

    def receber(self, evento):
        if evento.novo != 'entregue':
            return
        ordem = evento.ordem
        if ordem.total <= 0:
            return
        titulo = f'OS-{ordem.numero}'
        if ContaReceber.objects.filter(empresa=ordem.empresa, numero_titulo=titulo).exists():
            return
        ContaReceber.objects.create(
            empresa=ordem.empresa,
            cliente=ordem.cliente,
            numero_titulo=titulo,
            descricao=f'OS #{ordem.numero} - {ordem.equipamento}'[:300],
            valor=ordem.total,
            vencimento=date.today(),
            observacoes='Gerada automaticamente na entrega da OS.',
        )
        evento.avisos.append(
            f'Conta a receber de {formatar_moeda(ordem.total)} gerada (título {titulo}).'
        )


publicador_status_os = PublicadorStatusOS()
publicador_status_os.inscrever(RegistrarHistoricoStatus())
publicador_status_os.inscrever(GerarContaReceberNaEntrega())
