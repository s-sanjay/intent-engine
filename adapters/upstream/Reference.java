import java.io.BufferedReader;
import java.io.InputStreamReader;
import org.apache.lucene.search.FuzzyQuery;
import org.apache.kafka.common.utils.Utils;

class Reference {
    public static void main(String[] args) throws Exception {
        // upstream.py translates JSON into pairs of decimal integers.
        var rows = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = rows.readLine()) != null; ) {
            String[] parts = line.split(" ");
            int a = Integer.parseInt(parts[0]), b = Integer.parseInt(parts[1]);
            int value = switch (args[0]) {
                case "lucene" -> FuzzyQuery.floatToEdits(a / 4.0f, b);
                case "kafka" -> Utils.toPositive(a) % b;
                default -> throw new IllegalArgumentException(args[0]);
            };
            System.out.println(value);
        }
    }
}
