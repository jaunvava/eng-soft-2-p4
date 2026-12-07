public class Texto implements Item {
    private final int quantidade;

    public Texto(int quantidade) {
        this.quantidade = quantidade;
    }

    @Override
    public int paginas() {
        return quantidade;
    }
}
