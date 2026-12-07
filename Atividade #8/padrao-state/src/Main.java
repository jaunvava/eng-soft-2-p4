public class Main {

    public static void main(String[] args) {
        Pedido pedido = new Pedido();

        pedido.avancar(); // AguardandoPagamento -> Pago
        pedido.avancar(); // Pago -> Enviar
        pedido.avancar(); // Enviar (estado final)
    }
}
