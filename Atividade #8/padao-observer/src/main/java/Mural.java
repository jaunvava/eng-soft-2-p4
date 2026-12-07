import java.util.ArrayList;
import java.util.List;

public class Mural {
    private final List<Observador> inscritos = new ArrayList<>();

    public void inscrever(Observador observador) {
        if (!inscritos.contains(observador)) {
            inscritos.add(observador);
        }
    }

    public void remover(Observador observador) {
        inscritos.remove(observador);
    }

    public void publicar(String mensagem) {
        for (Observador observador : new ArrayList<>(inscritos)) {
            observador.receber(mensagem);
        }
    }
}
