public class Chat {
    private final Mediator mediator;

    public Chat(Mediator mediator) {
        this.mediator = mediator;
    }

    public void entra(Participante participante) {
        mediator.adicionaParticipante(participante);
    }

    public void enviaMensagem(String mensagem, Participante remetente) {
        mediator.enviaMensagem(mensagem, remetente);
    }
}
