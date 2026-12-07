public class Editor {
    private String conteudo;
    private Historico historico;

    public Editor() {
        this.conteudo = "";
        this.historico = new Historico();
    }

    public void escrever(String texto) {
        historico.adicionarMemento(new Memento(conteudo));
        conteudo += texto;
    }

    public void desfazer() {
        Memento memento = historico.obterUltimoMemento();
        if (memento != null) {
            conteudo = memento.getConteudo();
        }
    }

    public String getConteudo() {
        return conteudo;
    }
}
