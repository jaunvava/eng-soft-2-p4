from django.utils import timezone


class TransicaoInvalida(ValueError):
    pass


class EstadoOS:
    codigo = ''
    nome = ''
    proximos: tuple = ()
    inicial = False

    @property
    def final(self) -> bool:
        return not self.proximos

    def pode_ir_para(self, codigo: str) -> bool:
        return codigo in self.proximos

    def opcoes(self) -> list:
        return [(codigo, ESTADOS[codigo].nome) for codigo in self.proximos]

    def mudar_para(self, ordem, codigo: str) -> None:
        if not self.pode_ir_para(codigo):
            destino = ESTADOS[codigo].nome if codigo in ESTADOS else codigo
            raise TransicaoInvalida(
                f'Uma OS com status "{self.nome}" não pode passar para "{destino}".'
            )
        novo = ESTADOS[codigo]
        ordem.status = novo.codigo
        novo.ao_entrar(ordem)

    def ao_entrar(self, ordem) -> None:
        pass

    def __repr__(self):
        return f'<{type(self).__name__}>'


class Aberta(EstadoOS):
    codigo, nome = 'aberta', 'Aberta'
    proximos = ('em_andamento', 'aguardando_peca', 'pronta', 'cancelada')
    inicial = True


class EmAndamento(EstadoOS):
    codigo, nome = 'em_andamento', 'Em Andamento'
    proximos = ('aguardando_peca', 'pronta', 'cancelada')
    inicial = True

    def ao_entrar(self, ordem):
        ordem.data_conclusao = None


class AguardandoPeca(EstadoOS):
    codigo, nome = 'aguardando_peca', 'Aguardando Peça'
    proximos = ('em_andamento', 'cancelada')
    inicial = True


class Pronta(EstadoOS):
    codigo, nome = 'pronta', 'Pronta'
    proximos = ('entregue', 'em_andamento', 'cancelada')

    def ao_entrar(self, ordem):
        ordem.data_conclusao = timezone.now()


class Entregue(EstadoOS):
    codigo, nome = 'entregue', 'Entregue'

    def ao_entrar(self, ordem):
        if ordem.data_conclusao is None:
            ordem.data_conclusao = timezone.now()


class Cancelada(EstadoOS):
    codigo, nome = 'cancelada', 'Cancelada'


ESTADOS = {estado.codigo: estado for estado in (
    Aberta(),
    EmAndamento(),
    AguardandoPeca(),
    Pronta(),
    Entregue(),
    Cancelada(),
)}


def estado_de(codigo: str) -> EstadoOS:
    try:
        return ESTADOS[codigo]
    except KeyError:
        raise TransicaoInvalida(f'Status desconhecido: "{codigo}".') from None


def estados_iniciais() -> list:
    return [estado for estado in ESTADOS.values() if estado.inicial]
