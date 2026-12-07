public interface Mediator {
    void adicionaParticipante(Participante participante);

    void enviaMensagem(String mensagem, Participante remetente);
}
