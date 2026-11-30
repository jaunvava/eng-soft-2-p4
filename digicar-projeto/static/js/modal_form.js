(function () {
  "use strict";

  var ALTURA_MINIMA = 440;
  var MARGEM_VERTICAL = 64;

  var modalEl = null;
  var modal = null;
  var iframe = null;
  var titulo = null;
  var carregando = null;
  var urlAberta = null;
  var observadores = [];
  var quadroPendente = 0;

  function comModal(url) {
    var endereco = new URL(url, window.location.href);
    endereco.searchParams.set("modal", "1");
    return endereco.toString();
  }

  function criar() {
    if (modalEl) return;
    modalEl = document.createElement("div");
    modalEl.className = "modal fade modal-form";
    modalEl.tabIndex = -1;
    modalEl.setAttribute("aria-hidden", "true");
    modalEl.setAttribute("aria-labelledby", "modalFormTitulo");
    modalEl.setAttribute("data-bs-backdrop", "static");
    modalEl.innerHTML =
      '<div class="modal-dialog modal-dialog-centered">' +
      '<div class="modal-content">' +
      '<div class="modal-header">' +
      '<h5 class="modal-title" id="modalFormTitulo"></h5>' +
      '<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Fechar"></button>' +
      "</div>" +
      '<div class="modal-body">' +
      '<div class="modal-form-carregando">' +
      '<div class="spinner-border" role="status"><span class="visually-hidden">Carregando…</span></div>' +
      "</div>" +
      '<iframe class="modal-form-iframe"></iframe>' +
      "</div>" +
      "</div>" +
      "</div>";
    document.body.appendChild(modalEl);
    modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    iframe = modalEl.querySelector("iframe");
    titulo = modalEl.querySelector(".modal-title");
    carregando = modalEl.querySelector(".modal-form-carregando");
    iframe.addEventListener("load", aoCarregar);
    modalEl.addEventListener("hidden.bs.modal", limpar);
    window.addEventListener("resize", agendarAjuste);
  }

  function documentoDoIframe() {
    try {
      return iframe.contentDocument;
    } catch (e) {
      return null;
    }
  }

  function paginaDoIframe() {
    var doc = documentoDoIframe();
    if (!doc) return null;
    return doc.getElementById("modal-pagina") || doc.body;
  }

  function aoCarregar() {
    if (!urlAberta) return;
    var doc = documentoDoIframe();
    var pagina = paginaDoIframe();
    if (!pagina) {
      var destino = urlAberta;
      urlAberta = null;
      window.location.href = destino;
      return;
    }
    var nome = doc.title.split(" | ")[0].trim();
    if (nome) {
      titulo.textContent = nome;
      iframe.title = nome;
    }
    doc.addEventListener("click", cliqueNoFormulario);
    observar(doc, pagina);
    carregando.hidden = true;
    iframe.classList.add("carregado");
    ajustarAltura();
  }

  function observar(doc, pagina) {
    desconectar();
    var janela = doc.defaultView;
    if (janela.ResizeObserver) {
      var tamanho = new janela.ResizeObserver(agendarAjuste);
      tamanho.observe(pagina);
      observadores.push(tamanho);
    }
    var mudancas = new janela.MutationObserver(agendarAjuste);
    mudancas.observe(pagina, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["class", "style", "hidden"],
    });
    observadores.push(mudancas);
    janela.addEventListener("beforeunload", function () {
      if (urlAberta) carregando.hidden = false;
    });
  }

  function desconectar() {
    observadores.forEach(function (observador) {
      observador.disconnect();
    });
    observadores = [];
  }

  function agendarAjuste() {
    if (quadroPendente) return;
    quadroPendente = window.requestAnimationFrame(function () {
      quadroPendente = 0;
      ajustarAltura();
    });
  }

  function ajustarAltura() {
    if (!urlAberta) return;
    var pagina = paginaDoIframe();
    if (!pagina) return;
    var cabecalho = modalEl.querySelector(".modal-header").offsetHeight;
    var maxima = Math.max(ALTURA_MINIMA, window.innerHeight - cabecalho - MARGEM_VERTICAL);
    var conteudo = Math.ceil(pagina.scrollHeight);
    iframe.style.height = Math.min(Math.max(conteudo, ALTURA_MINIMA), maxima) + "px";
  }

  function cliqueNoFormulario(e) {
    if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var link = e.target.closest ? e.target.closest("a[href]") : null;
    if (!link) return;
    if (link.hasAttribute("data-modal-fechar")) {
      e.preventDefault();
      fechar();
      return;
    }
    var href = link.getAttribute("href");
    if (!href || href.charAt(0) === "#" || /^javascript:/i.test(href)) return;
    if (link.target === "_blank" || link.hasAttribute("download")) return;
    e.preventDefault();
    concluir(link.href);
  }

  function limpar() {
    urlAberta = null;
    desconectar();
    iframe.src = "about:blank";
  }

  function abrir(url, opcoes) {
    criar();
    opcoes = opcoes || {};
    urlAberta = url;
    modalEl.querySelector(".modal-dialog").className =
      "modal-dialog modal-dialog-centered modal-" + (opcoes.tamanho === "lg" ? "lg" : "xl");
    titulo.textContent = opcoes.titulo || "";
    carregando.hidden = false;
    iframe.classList.remove("carregado");
    iframe.style.height = ALTURA_MINIMA + "px";
    iframe.src = comModal(url);
    modal.show();
  }

  function fechar() {
    if (modal) modal.hide();
  }

  function concluir(url) {
    urlAberta = null;
    desconectar();
    fechar();
    window.location.href = url;
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    var link = e.target.closest ? e.target.closest("a[data-modal-form]") : null;
    if (!link || typeof bootstrap === "undefined") return;
    e.preventDefault();
    abrir(link.href, {
      titulo: link.dataset.modalTitulo || link.textContent.trim(),
      tamanho: link.dataset.modalTamanho,
    });
  });

  window.ModalForm = { abrir: abrir, fechar: fechar, concluir: concluir };
})();
