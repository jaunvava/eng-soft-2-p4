public class Main {
    public static void main(String[] args) {
        Main main = new Main();
        main.testar();
    }

    private void testar() {
        Coletanea coletanea = new Coletanea();
        coletanea.adicionar(new Texto(10));
        coletanea.adicionar(new Texto(20));
        System.out.println("Total de páginas: " + coletanea.paginas());
    }
}
