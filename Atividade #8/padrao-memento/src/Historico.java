import java.util.ArrayList;
import java.util.List;

public class Historico {
    private List<Memento> mementos;

    public Historico() {
        this.mementos = new ArrayList<>();
    }

    public void adicionarMemento(Memento memento) {
        mementos.add(memento);
    }

    public Memento obterUltimoMemento() {
        if (!mementos.isEmpty()) {
            return mementos.remove(mementos.size() - 1);
        }
        return null;
    }
}
