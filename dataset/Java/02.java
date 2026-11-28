import java.util.ArrayList;
import java.util.List;

public class Students {
    private List<String> names = new ArrayList<>();

    public void add(String name) {
        names.add(name);
    }

    public int count() {
        return names.size();
    }
}
