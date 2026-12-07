public class Aluno implements Observador {
    private final String nome;

    public Aluno(String nome) {
        this.nome = nome;
    }

    @Override
    public void receber(String mensagem) {
        System.out.println("Aluno " + nome + " recebeu a mensagem: " + mensagem);
    }
}