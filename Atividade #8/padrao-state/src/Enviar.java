public class Enviar implements Estado {

    @Override
    public void avancar(Pedido pedido) {
        System.out.println("O pedido está sendo enviado.");
    }
}
