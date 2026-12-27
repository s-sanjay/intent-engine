import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import org.apache.kafka.common.internals.Topic;
import org.apache.kafka.common.metrics.Quota;
import org.apache.kafka.common.record.DefaultRecordBatch;
import org.apache.kafka.common.requests.ProduceRequest;
import org.apache.kafka.common.utils.ByteUtils;
import org.apache.kafka.common.utils.ExponentialBackoff;
import org.apache.lucene.analysis.standard.StandardAnalyzer;
import org.apache.lucene.document.*;
import org.apache.lucene.geo.GeoEncodingUtils;
import org.apache.lucene.index.*;
import org.apache.lucene.search.*;
import org.apache.lucene.store.ByteBuffersDirectory;
import org.apache.lucene.util.SmallFloat;
import org.apache.lucene.util.packed.PackedInts;

class MoreJava {
    // One search fixture per JVM. Only the first document has a text field.
    static void populate(ByteBuffersDirectory dir) throws Exception {
        try (var analyzer = new StandardAnalyzer();
             var writer = new IndexWriter(dir, new IndexWriterConfig(analyzer))) {
            for (int i = 0; i <= 8; ++i) {
                var doc = new Document();
                doc.add(new IntPoint("price", i));
                if (i == 0) {
                    doc.add(new TextField("body", "t0 t1 t2 t3 t4 t5 t6 t7 t8 t9", Field.Store.NO));
                }
                writer.addDocument(doc);
            }
        }
    }

    static BooleanQuery optionalTerms(int hits, int minimum) {
        var query = new BooleanQuery.Builder().setMinimumNumberShouldMatch(minimum);
        for (int i = 0; i < 4; ++i) {
            var term = new Term("body", (i < hits ? "t" : "missing") + i);
            query.add(new TermQuery(term), BooleanClause.Occur.SHOULD);
        }
        return query.build();
    }

    static Object evaluate(String[] p, IndexSearcher search) throws Exception {
        if (p[0].equals("kafka.topic-collision")) {
            return Topic.hasCollision("orders" + p[1] + "eu", "orders" + p[2] + "eu");
        }
        int a = Integer.parseInt(p[1]);
        int b = p.length > 2 ? Integer.parseInt(p[2]) : 0;
        boolean flag = p.length > 3 && Boolean.parseBoolean(p[3]);
        return switch (p[0]) {
            case "kafka.varint-size" -> ByteUtils.sizeOfVarint(a);
            case "kafka.producer-sequence" -> DefaultRecordBatch.incrementSequence(a, b);
            case "kafka.produce-format" -> ProduceRequest.requiredMagicForVersion((short) a);
            case "kafka.retry-delay" -> new ExponentialBackoff(a, 2, 1024, 0.0).backoff(b);
            case "kafka.quota" -> new Quota(a, flag).acceptable(b);
            case "lucene.minimum-should" -> search.count(optionalTerms(a, b)) > 0;
            case "lucene.phrase-slop" -> {
                String other = "t" + (a + 1);
                var query = new PhraseQuery(b, "body", flag ? other : "t0", flag ? "t0" : other);
                yield search.count(query) > 0;
            }
            case "lucene.point-range" -> search.count(IntPoint.newRangeQuery("price", a, b));
            case "lucene.latitude" -> GeoEncodingUtils.encodeLatitude(a);
            case "lucene.norm-length" -> SmallFloat.byte4ToInt(SmallFloat.intToByte4(a));
            case "lucene.packed-bytes" -> PackedInts.Format.PACKED.byteCount(PackedInts.VERSION_CURRENT, a, b);
            default -> throw new IllegalArgumentException(p[0]);
        };
    }

    public static void main(String[] args) throws Exception {
        var rows = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        try (var dir = new ByteBuffersDirectory()) {
            if (args.length != 0) populate(dir);
            try (var reader = args.length == 0 ? null : DirectoryReader.open(dir)) {
                var search = reader == null ? null : new IndexSearcher(reader);
                for (String line; (line = rows.readLine()) != null; ) {
                    System.out.println(evaluate(line.split(" "), search));
                }
            }
        }
    }
}
