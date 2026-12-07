public final class Participante {
    private final String nome;
    private final Chat chat;

    public Participante(String nome, Chat chat) {
        this.nome = nome;
        this.chat = chat;
        chat.entra(this);
    }

    public String getNome() {
        return nome;
    }

    public void enviaMensagem(String mensagem) {
        System.out.println(nome + " enviou: " + mensagem);
        chat.enviaMensagem(mensagem, this);
    }

    public void recebeMensagem(String mensagem, Participante remetente) {
        System.out.println(nome + " recebeu de " + remetente.getNome() + ": " + mensagem);
    }
}
