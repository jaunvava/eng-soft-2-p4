import java.util.ArrayList;
import java.util.List;

public class Sala implements Mediator {
    private final List<Participante> participantes = new ArrayList<>();

    @Override
    public void adicionaParticipante(Participante participante) {
        participantes.add(participante);
    }

    @Override
    public void enviaMensagem(String mensagem, Participante remetente) {
        for (Participante participante : participantes) {
            if (participante != remetente) {
                participante.recebeMensagem(mensagem, remetente);
            }
        }
    }
}
