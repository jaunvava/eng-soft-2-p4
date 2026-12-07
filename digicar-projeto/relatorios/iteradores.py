TAMANHO_LOTE = 500

class IteradorLinhas:

    def __init__(self, queryset, converter, tamanho_lote):
        self._queryset = queryset
        self._converter = converter
        self._tamanho_lote = tamanho_lote
        self._inicio = 0
        self._lote = []
        self._posicao = 0
        self._acabou = False

    def __iter__(self):
        return self

    def __next__(self):
        if self._posicao >= len(self._lote):
            self._buscar_proximo_lote()
        registro = self._lote[self._posicao]
        self._posicao += 1
        return self._converter(registro)

    def _buscar_proximo_lote(self):
        if self._acabou:
            raise StopIteration
        fim = self._inicio + self._tamanho_lote
        self._lote = list(self._queryset[self._inicio:fim])
        self._inicio = fim
        self._posicao = 0
        if len(self._lote) < self._tamanho_lote:
            self._acabou = True
        if not self._lote:
            raise StopIteration


class LinhasRelatorio:

    def __init__(self, queryset, converter, tamanho_lote=TAMANHO_LOTE):
        if tamanho_lote < 1:
            raise ValueError('O tamanho do lote deve ser pelo menos 1.')
        if not queryset.ordered:
            queryset = queryset.order_by('pk')
        self._queryset = queryset
        self._converter = converter
        self._tamanho_lote = tamanho_lote

    def __iter__(self):
        return IteradorLinhas(self._queryset, self._converter, self._tamanho_lote)

    def __len__(self):
        return self._queryset.count()
