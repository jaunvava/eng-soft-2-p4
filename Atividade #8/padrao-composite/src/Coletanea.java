import java.util.ArrayList;
import java.util.List;

public class Coletanea implements Item {
    private final List<Item> itens = new ArrayList<>();

    public void adicionar(Item item) {
        itens.add(item);
    }

    @Override
    public int paginas() {
        int total = 0;
        for (Item item : itens) {
            total += item.paginas();
        }
        return total;
    }
}
