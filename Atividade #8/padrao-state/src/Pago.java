public class Pago implements Estado {

    @Override
    public void avancar(Pedido pedido) {
        pedido.mudarPara(new Enviar());
        System.out.println("O pedido foi enviado.");
    }
}
