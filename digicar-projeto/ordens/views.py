from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.db import transaction
from decimal import Decimal, InvalidOperation
from .comandos import AlterarStatusOS, BaixarPecaEstoque, ExecutorComandos
from .composicao import ComposicaoOS
from .estados import TransicaoInvalida, estado_de, estados_iniciais
from .models import OrdemServico, ItemOrdemServico
from .observadores import MudancaStatusOS, publicador_status_os
from clientes.consultas import cliente_da_empresa
from clientes.models import Veiculo
from produtos.models import Produto
from django.contrib.auth.models import User


@login_required
def lista(request):
    empresa = request.empresa
    q       = request.GET.get('q', '')
    status  = request.GET.get('status', '')
    ordens  = OrdemServico.objects.filter(empresa=empresa).select_related('cliente', 'tecnico')
    if q:
        ordens = ordens.filter(
            Q(numero__icontains=q) | Q(cliente__nome__icontains=q) | Q(equipamento__icontains=q)
        )
    if status:
        ordens = ordens.filter(status=status)
    return render(request, 'ordens/lista.html', {
        'ordens': ordens, 'q': q, 'status': status,
        'status_choices': OrdemServico.STATUS_CHOICES,
    })


@login_required
def nova(request):
    empresa  = request.empresa
    produtos = Produto.objects.filter(empresa=empresa, ativo=True)
    tecnicos = User.objects.filter(perfil__empresa=empresa, perfil__ativo=True)
    if request.method == 'POST':
        try:
            tecnico_id    = request.POST.get('tecnico') or None
            data_prevista = request.POST.get('data_prevista') or None
            desconto      = Decimal(str(request.POST.get('desconto', '0') or '0'))
            garantia      = int(request.POST.get('garantia_dias', '30') or '30')

            cliente = cliente_da_empresa(empresa, request.POST.get('cliente'))
            veiculo = None
            if request.POST.get('veiculo'):
                veiculo = get_object_or_404(Veiculo, pk=request.POST.get('veiculo'), cliente=cliente)

            tecnico = get_object_or_404(tecnicos, pk=tecnico_id) if tecnico_id else None
            estado_inicial = estado_de(request.POST.get('status') or 'aberta')
            if not estado_inicial.inicial:
                raise TransicaoInvalida(f'Uma OS nova não pode começar como "{estado_inicial.nome}".')
            tipos = request.POST.getlist('item_tipo')
            produtos_ids = request.POST.getlist('item_produto')
            descricoes = request.POST.getlist('item_descricao')
            qtds = request.POST.getlist('item_quantidade')
            precos = request.POST.getlist('item_preco')

            with transaction.atomic():
                os = OrdemServico.objects.create(
                    empresa=empresa, cliente=cliente, veiculo=veiculo, tecnico=tecnico,
                    status=estado_inicial.codigo,
                    prioridade=request.POST.get('prioridade', 'normal'),
                    equipamento=request.POST.get('equipamento'), marca=request.POST.get('marca', ''),
                    modelo=request.POST.get('modelo', ''), numero_serie=request.POST.get('numero_serie', ''),
                    defeito_reclamado=request.POST.get('defeito_reclamado'),
                    defeito_constatado=request.POST.get('defeito_constatado', ''),
                    solucao=request.POST.get('solucao', ''), data_prevista=data_prevista,
                    desconto=desconto, observacoes=request.POST.get('observacoes', ''),
                    garantia_dias=garantia, valor_servicos=Decimal('0'), valor_pecas=Decimal('0'),
                )

                executor = ExecutorComandos()
                composicao = ComposicaoOS()
                total_itens = max(len(tipos), len(produtos_ids), len(descricoes), len(qtds), len(precos))
                for indice in range(total_itens):
                    tipo = tipos[indice] if indice < len(tipos) else 'servico'
                    produto_id = produtos_ids[indice] if indice < len(produtos_ids) else ''
                    desc = descricoes[indice].strip() if indice < len(descricoes) else ''
                    qty = Decimal(str(qtds[indice] or '1')) if indice < len(qtds) else Decimal('1')
                    preco = Decimal(str(precos[indice] or '0')) if indice < len(precos) else Decimal('0')
                    if qty <= 0 or preco < 0:
                        raise ValueError('Quantidade e preço dos itens devem ser válidos.')

                    produto = None
                    if produto_id:
                        produto = Produto.objects.select_for_update().get(pk=produto_id, empresa=empresa, ativo=True)
                        tipo = 'peca' if produto.tipo == 'produto' else 'servico'
                        desc = desc or produto.nome
                        if tipo == 'peca':
                            executor.executar(BaixarPecaEstoque(produto, qty, os.numero, request.user))
                    if not desc:
                        continue
                    item = ItemOrdemServico.objects.create(
                        ordem=os, tipo=tipo, produto=produto, descricao=desc,
                        quantidade=qty, preco_unitario=preco, subtotal=qty * preco,
                    )
                    composicao.adicionar_item(item)

                os.valor_servicos = composicao.servicos.total()
                os.valor_pecas = composicao.pecas.total()
                os.save()
                publicador_status_os.publicar(MudancaStatusOS(os, '', os.status, request.user))

            messages.success(request, f'OS #{os.numero} criada com sucesso!')
            return redirect('ordens:detalhe', pk=os.pk)
        except (InvalidOperation, ValueError, Produto.DoesNotExist) as e:
            messages.error(request, f'Erro ao criar OS: {e}')
    return render(request, 'ordens/form.html', {
        'titulo': 'Nova Ordem de Serviço',
        'produtos': produtos, 'tecnicos': tecnicos,
        'status_choices': [(e.codigo, e.nome) for e in estados_iniciais()],
        'prioridade_choices': OrdemServico.PRIORIDADE_CHOICES,
    })


@login_required
def detalhe(request, pk):
    os = get_object_or_404(OrdemServico, pk=pk, empresa=request.empresa)
    return render(request, 'ordens/detalhe.html', {
        'os': os,
        'composicao': ComposicaoOS.da_ordem(os),
        'historico': os.historico_status.select_related('usuario'),
    })


@login_required
def editar_status(request, pk):
    os = get_object_or_404(OrdemServico, pk=pk, empresa=request.empresa)
    novo_status = request.POST.get('status')
    if novo_status:
        comando = AlterarStatusOS(os, novo_status, request.user)
        try:
            with transaction.atomic():
                comando.executar()
        except TransicaoInvalida as e:
            messages.error(request, str(e))
        else:
            messages.success(request, f'Status atualizado: {os.get_status_display()}')
            for aviso in comando.evento.avisos:
                messages.info(request, aviso)
    return redirect('ordens:detalhe', pk=pk)


@login_required
@require_POST
def excluir(request, pk):
    os = get_object_or_404(OrdemServico, pk=pk, empresa=request.empresa)
    with transaction.atomic():
        executor = ExecutorComandos()
        for item in os.itens.filter(tipo='peca', produto__isnull=False).order_by('pk'):
            produto = Produto.objects.select_for_update().get(pk=item.produto_id)
            executor.registrar(BaixarPecaEstoque(produto, item.quantidade, os.numero, request.user))
        executor.desfazer_todos()
        os.delete()
    messages.success(request, 'OS excluída.')
    return redirect('ordens:lista')


@login_required
def imprimir(request, pk):
    os = get_object_or_404(OrdemServico, pk=pk, empresa=request.empresa)
    return render(request, 'ordens/imprimir.html', {'os': os, 'composicao': ComposicaoOS.da_ordem(os)})
