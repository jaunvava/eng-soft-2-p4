public class Main {
    public static void main(String[] args) {
        Editor editor = new Editor();

        editor.escrever("Olá, ");
        editor.escrever("mundo!");
        System.out.println(editor.getConteudo()); // Saída: Olá, mundo!

        editor.desfazer();
        System.out.println(editor.getConteudo()); // Saída: Olá,

        editor.desfazer();
        System.out.println(editor.getConteudo()); // Saída:
    }
}
