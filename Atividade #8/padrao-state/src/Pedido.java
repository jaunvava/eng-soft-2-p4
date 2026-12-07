public class Pedido {
    private Estado estado;

    public Pedido() {
        this.estado = new AguardandoPagamento();
    }

    public void avancar() {
        estado.avancar(this);
    }

    void mudarPara(Estado novoEstado) {
        estado = novoEstado;
    }

}
