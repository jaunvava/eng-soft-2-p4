"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { FormularioOSMediator, numero, moeda } = require("../../static/js/mediador_os.js");

function colegas(subtotais = { servicos: 0, pecas: 0 }, desconto = 0) {
  const chamadas = [];
  return {
    chamadas,
    componentes: {
      cliente: {},
      veiculos: { carregar: (cliente) => chamadas.push(["veiculos.carregar", cliente]) },
      equipamento: { sugerir: (veiculo) => chamadas.push(["equipamento.sugerir", veiculo]) },
      itens: { subtotais: () => subtotais },
      desconto: { valor: () => desconto },
      totais: { mostrar: (valores) => chamadas.push(["totais.mostrar", valores]) },
    },
  };
}

test("cada colega passa a conhecer o mediador", () => {
  const { componentes } = colegas();
  const mediador = new FormularioOSMediator(componentes);
  for (const nome of Object.keys(componentes)) {
    assert.equal(componentes[nome].mediador, mediador, nome);
  }
});

test("cliente escolhido: o mediador manda carregar os veículos dele", () => {
  const { componentes, chamadas } = colegas();
  const mediador = new FormularioOSMediator(componentes);
  mediador.notificar(componentes.cliente, "cliente-selecionado", { id: 7, nome: "Maria" });
  assert.deepEqual(chamadas, [["veiculos.carregar", { id: 7, nome: "Maria" }]]);
});

test("veículo escolhido: o mediador manda sugerir os dados do equipamento", () => {
  const { componentes, chamadas } = colegas();
  const mediador = new FormularioOSMediator(componentes);
  mediador.notificar(componentes.veiculos, "veiculo-escolhido", { placa: "ABC1D23" });
  assert.deepEqual(chamadas, [["equipamento.sugerir", { placa: "ABC1D23" }]]);
});

test("desconto alterado: o mediador recalcula e mostra os totais", () => {
  const { componentes, chamadas } = colegas({ servicos: 100, pecas: 50 }, 10);
  const mediador = new FormularioOSMediator(componentes);
  mediador.notificar(componentes.desconto, "desconto-alterado");
  assert.deepEqual(chamadas, [
    ["totais.mostrar", { servicos: 100, pecas: 50, desconto: 10, total: 140 }],
  ]);
});

test("o total nunca fica negativo", () => {
  const { componentes, chamadas } = colegas({ servicos: 20, pecas: 0 }, 50);
  new FormularioOSMediator(componentes).recalcular();
  assert.equal(chamadas[0][1].total, 0);
});

test("item adicionado, alterado ou removido: os totais são recalculados", () => {
  for (const evento of ["item-adicionado", "item-alterado", "item-removido"]) {
    const { componentes, chamadas } = colegas({ servicos: 30, pecas: 0 });
    new FormularioOSMediator(componentes).notificar(componentes.itens, evento);
    assert.deepEqual(chamadas.map((c) => c[0]), ["totais.mostrar"], evento);
  }
});

test("produto escolhido: a linha recebe o produto e depois os totais são recalculados", () => {
  const { componentes, chamadas } = colegas({ servicos: 0, pecas: 40 });
  const mediador = new FormularioOSMediator(componentes);
  const linha = { aplicarProduto: (produto) => chamadas.push(["linha.aplicarProduto", produto.nome]) };
  mediador.notificar(linha, "produto-escolhido", { nome: "Filtro", tipo: "produto", preco: 20 });
  assert.deepEqual(chamadas.map((c) => c[0]), ["linha.aplicarProduto", "totais.mostrar"]);
});

test("evento desconhecido é ignorado", () => {
  const { componentes, chamadas } = colegas();
  new FormularioOSMediator(componentes).notificar({}, "qualquer-coisa");
  assert.deepEqual(chamadas, []);
});

test("numero() entende o valor do campo com máscara e o digitado", () => {
  assert.equal(numero("1234.56"), 1234.56);
  assert.equal(numero("1.234,56"), 1234.56);
  assert.equal(numero(""), 0);
  assert.equal(numero(undefined), 0);
});

test("moeda() formata no padrão brasileiro", () => {
  assert.equal(moeda(1234.5), "R$ 1.234,50");
});
