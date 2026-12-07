// padrão comportamental Observer
public class Main {

    public static void main(String[] args) {

        Mural mural = new Mural();
        Aluno aluno1 = new Aluno("João");
        Aluno aluno2 = new Aluno("Maria");

        mural.inscrever(aluno1);
        mural.inscrever(aluno2);

        mural.publicar("Nova mensagem para os alunos!");

        mural.remover(aluno1);

        mural.publicar("Outra mensagem para os alunos!");
    }
}