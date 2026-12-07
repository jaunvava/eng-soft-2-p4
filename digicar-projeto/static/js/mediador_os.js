(function (raiz, fabrica) {
  "use strict";
  var api = fabrica();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    raiz.MediadorOS = api;
    api.iniciarQuandoPronto(raiz.document);
  }
})(typeof window !== "undefined" ? window : this, function () {
  "use strict";

  function numero(texto) {
    if (texto === undefined || texto === null) return 0;
    var s = String(texto).trim();
    if (s.indexOf(",") >= 0) s = s.replace(/\./g, "").replace(",", ".");
    var n = parseFloat(s);
    return isNaN(n) ? 0 : n;
  }

  function moeda(valor) {
    return "R$ " + valor.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function FormularioOSMediator(componentes) {
    this.componentes = componentes;
    for (var nome in componentes) {
      if (Object.prototype.hasOwnProperty.call(componentes, nome)) {
        componentes[nome].mediador = this;
      }
    }
  }

  FormularioOSMediator.prototype.notificar = function (remetente, evento, dados) {
    var c = this.componentes;
    switch (evento) {
      case "cliente-selecionado":
        c.veiculos.carregar(dados);
        break;
      case "veiculo-escolhido":
        c.equipamento.sugerir(dados);
        break;
      case "produto-escolhido":
        remetente.aplicarProduto(dados);
        this.recalcular();
        break;
      case "item-adicionado":
      case "item-alterado":
      case "item-removido":
      case "desconto-alterado":
        this.recalcular();
        break;
      default:
        break;
    }
  };

  FormularioOSMediator.prototype.recalcular = function () {
    var subtotais = this.componentes.itens.subtotais();
    var desconto = this.componentes.desconto.valor();
    this.componentes.totais.mostrar({
      servicos: subtotais.servicos,
      pecas: subtotais.pecas,
      desconto: desconto,
      total: Math.max(0, subtotais.servicos + subtotais.pecas - desconto),
    });
  };

  function BuscaCliente(elemento) {
    var self = this;
    elemento.addEventListener("cliente-selecionado", function (e) {
      self.mediador.notificar(self, "cliente-selecionado", e.detail);
    });
  }

  function SeletorVeiculos(select) {
    var self = this;
    this.select = select;
    this.veiculos = {};
    this._pedido = 0;
    select.addEventListener("change", function () {
      var veiculo = self.veiculos[select.value];
      if (veiculo) self.mediador.notificar(self, "veiculo-escolhido", veiculo);
    });
  }

  SeletorVeiculos.prototype._mostrar = function (opcoes, habilitado) {
    var select = this.select;
    select.innerHTML = "";
    opcoes.forEach(function (par) {
      var opcao = document.createElement("option");
      opcao.value = par[0];
      opcao.textContent = par[1];
      select.appendChild(opcao);
    });
    select.disabled = !habilitado;
  };

  SeletorVeiculos.prototype.carregar = function (cliente) {
    var self = this;
    var pedido = ++this._pedido;
    this.veiculos = {};
    if (!cliente) {
      this._mostrar([["", "Selecione o cliente primeiro"]], false);
      return;
    }
    this._mostrar([["", "Carregando veículos…"]], false);
    fetch(this.select.dataset.url.replace("/0/", "/" + cliente.id + "/"), { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      })
      .then(function (dados) {
        if (pedido !== self._pedido) return;
        var lista = dados.resultados;
        var opcoes = [["", lista.length ? "Sem veículo vinculado" : "Cliente sem veículos cadastrados"]];
        lista.forEach(function (v) {
          self.veiculos[v.id] = v;
          opcoes.push([v.id, v.placa + " — " + v.descricao + (v.ano ? " (" + v.ano + ")" : "")]);
        });
        self._mostrar(opcoes, true);
        if (lista.length === 1) {
          self.select.value = lista[0].id;
          self.select.dispatchEvent(new Event("change"));
        }
      })
      .catch(function () {
        if (pedido === self._pedido) self._mostrar([["", "Não foi possível carregar os veículos"]], false);
      });
  };

  function CamposEquipamento(form) {
    this.form = form;
  }

  CamposEquipamento.prototype.sugerir = function (veiculo) {
    var form = this.form;
    [
      ["equipamento", veiculo.descricao],
      ["marca", veiculo.marca],
      ["modelo", veiculo.modelo],
      ["numero_serie", veiculo.placa],
    ].forEach(function (par) {
      var campo = form.querySelector('[name="' + par[0] + '"]');
      if (campo && !campo.value.trim() && par[1]) campo.value = par[1];
    });
  };

  function ListaItens(corpo, modelo, botaoAdicionar) {
    var self = this;
    this.corpo = corpo;
    this.modelo = modelo;
    this.linhas = [];
    botaoAdicionar.addEventListener("click", function () {
      self.adicionar();
    });
  }

  ListaItens.prototype.adicionar = function () {
    var tr = this.modelo.content.firstElementChild.cloneNode(true);
    this.corpo.appendChild(tr);
    if (typeof initFieldMasks === "function") initFieldMasks(tr);
    var linha = new LinhaItem(tr, this);
    this.linhas.push(linha);
    this.mediador.notificar(this, "item-adicionado", linha);
    return linha;
  };

  ListaItens.prototype.remover = function (linha) {
    this.linhas.splice(this.linhas.indexOf(linha), 1);
    linha.tr.remove();
    this.mediador.notificar(this, "item-removido", linha);
  };

  ListaItens.prototype.subtotais = function () {
    var totais = { servicos: 0, pecas: 0 };
    this.linhas.forEach(function (linha) {
      if (linha.tipo() === "peca") totais.pecas += linha.subtotal();
      else totais.servicos += linha.subtotal();
    });
    return totais;
  };

  function LinhaItem(tr, lista) {
    var self = this;
    this.tr = tr;
    this.mediador = lista.mediador;
    this.campoTipo = tr.querySelector('select[name="item_tipo"]');
    this.campoProduto = tr.querySelector(".item-produto");
    this.campoDescricao = tr.querySelector('input[name="item_descricao"]');
    this.campoQuantidade = tr.querySelector(".item-qty");
    this.campoPreco = tr.querySelector(".item-preco");
    this.rotuloSubtotal = tr.querySelector(".item-sub");

    tr.addEventListener("input", function () {
      self.atualizarSubtotal();
      self.mediador.notificar(self, "item-alterado");
    });
    this.campoTipo.addEventListener("change", function () {
      self.mediador.notificar(self, "item-alterado");
    });
    this.campoProduto.addEventListener("change", function () {
      var opcao = self.campoProduto.options[self.campoProduto.selectedIndex];
      if (!opcao.value) return;
      self.mediador.notificar(self, "produto-escolhido", {
        tipo: opcao.dataset.tipo,
        nome: opcao.dataset.nome,
        preco: numero(opcao.dataset.preco),
      });
    });
    tr.querySelector('[data-acao="remover-item"]').addEventListener("click", function () {
      lista.remover(self);
    });
  }

  LinhaItem.prototype.tipo = function () {
    return this.campoTipo.value;
  };

  LinhaItem.prototype.preco = function () {
    var oculto = this.tr.querySelector('input[type="hidden"][name="item_preco"]');
    return numero((oculto || this.campoPreco).value);
  };

  LinhaItem.prototype.subtotal = function () {
    return numero(this.campoQuantidade.value) * this.preco();
  };

  LinhaItem.prototype.atualizarSubtotal = function () {
    this.rotuloSubtotal.textContent = moeda(this.subtotal());
  };

  LinhaItem.prototype.aplicarProduto = function (produto) {
    this.campoTipo.value = produto.tipo === "produto" ? "peca" : "servico";
    this.campoDescricao.value = produto.nome;
    this.campoPreco.value = produto.preco.toFixed(2);
    this.campoPreco.dispatchEvent(new Event("input", { bubbles: true }));
    this.atualizarSubtotal();
  };

  function CampoDesconto(visivel) {
    var self = this;
    this.visivel = visivel;
    visivel.parentNode.addEventListener("input", function () {
      self.mediador.notificar(self, "desconto-alterado");
    });
  }

  CampoDesconto.prototype.valor = function () {
    var oculto = this.visivel.parentNode.querySelector('input[type="hidden"][name="desconto"]');
    return numero((oculto || this.visivel).value);
  };

  function PainelTotais(servicos, pecas, total) {
    this.servicos = servicos;
    this.pecas = pecas;
    this.total = total;
  }

  PainelTotais.prototype.mostrar = function (valores) {
    this.servicos.textContent = moeda(valores.servicos);
    this.pecas.textContent = moeda(valores.pecas);
    this.total.textContent = moeda(valores.total);
  };

  function iniciar(documento) {
    var form = documento.getElementById("osForm");
    if (!form) return null;
    var itens = new ListaItens(
      documento.getElementById("itensBody"),
      documento.getElementById("modeloItemOS"),
      form.querySelector('[data-acao="adicionar-item"]'),
    );
    var mediador = new FormularioOSMediator({
      cliente: new BuscaCliente(form.querySelector("[data-busca-cliente]")),
      veiculos: new SeletorVeiculos(documento.getElementById("os_veiculo")),
      equipamento: new CamposEquipamento(form),
      itens: itens,
      desconto: new CampoDesconto(documento.getElementById("descontoOS")),
      totais: new PainelTotais(
        documento.getElementById("totalServicos"),
        documento.getElementById("totalPecas"),
        documento.getElementById("totalOS"),
      ),
    });
    itens.adicionar();
    return mediador;
  }

  function iniciarQuandoPronto(documento) {
    if (!documento) return;
    if (documento.readyState === "loading") {
      documento.addEventListener("DOMContentLoaded", function () {
        iniciar(documento);
      });
    } else {
      iniciar(documento);
    }
  }

  return {
    FormularioOSMediator: FormularioOSMediator,
    BuscaCliente: BuscaCliente,
    SeletorVeiculos: SeletorVeiculos,
    CamposEquipamento: CamposEquipamento,
    ListaItens: ListaItens,
    LinhaItem: LinhaItem,
    CampoDesconto: CampoDesconto,
    PainelTotais: PainelTotais,
    iniciar: iniciar,
    iniciarQuandoPronto: iniciarQuandoPronto,
    numero: numero,
    moeda: moeda,
  };
});
