public interface Greeter {
    void greet(String name);
}

class Polite implements Greeter {
    public void greet(String name) {
        System.out.println("Good day, " + name);
    }
}
