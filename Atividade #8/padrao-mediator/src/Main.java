public class Main {
    public static void main(String[] args) {
        Mediator mediator = new Sala();
        Chat chat = new Chat(mediator);
        Participante user1 = new Participante("Alice", chat);
        Participante user2 = new Participante("Bob", chat);
        user1.enviaMensagem("Hello, Bob!");
    }
}
