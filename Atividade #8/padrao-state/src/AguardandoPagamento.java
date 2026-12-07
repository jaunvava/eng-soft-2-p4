public class AguardandoPagamento implements Estado {

    @Override
    public void avancar(Pedido pedido) {
        pedido.mudarPara(new Pago());
        System.out.println("O pedido está aguardando pagamento.");
    }
}
