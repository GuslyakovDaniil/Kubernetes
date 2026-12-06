package student.sentiment;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;
import java.io.IOException;
import java.util.*;
import java.util.regex.Pattern;
@Component
public class SentimentModel {
    private static final Pattern TOKEN=Pattern.compile("[a-z]{2,}");
    private final Map<String,Integer> vocabulary=new HashMap<>();
    private final double[] idf,weights;
    private final double intercept;
    private final String version;
    public record Prediction(String sentiment,double positiveProbability,int matchedFeatures,String model) {}
    public SentimentModel(ObjectMapper mapper) throws IOException {
        JsonNode data=mapper.readTree(new ClassPathResource("model.json").getInputStream());
        int size=data.path("terms").size(); idf=new double[size]; weights=new double[size];
        for(int i=0;i<size;i++) {
            vocabulary.put(data.path("terms").get(i).asText(),i);
            idf[i]=data.path("idf").get(i).asDouble(); weights[i]=data.path("weights").get(i).asDouble();
        }
        intercept=data.path("intercept").asDouble(); version=data.path("version").asText();
    }
    public Prediction predict(String text) {
        List<String> tokens=TOKEN.matcher(text.toLowerCase(Locale.ROOT)).results().map(r->r.group()).toList();
        Map<Integer,Integer> counts=new HashMap<>();
        for(int i=0;i<tokens.size();i++) {
            add(tokens.get(i),counts);
            if(i+1<tokens.size()) add(tokens.get(i)+" "+tokens.get(i+1),counts);
        }
        double square=0,dot=0;
        for(var item:counts.entrySet()) {
            double value=(1+Math.log(item.getValue()))*idf[item.getKey()];
            square+=value*value; dot+=value*weights[item.getKey()];
        }
        if(counts.isEmpty()) return new Prediction("unknown",0.5,0,version);
        double score=intercept+dot/Math.sqrt(square);
        double probability=score>=0 ? 1/(1+Math.exp(-score)) : Math.exp(score)/(1+Math.exp(score));
        return new Prediction(probability>=0.5?"positive":"negative",probability,counts.size(),version);
    }
    private void add(String term,Map<Integer,Integer> counts) {
        Integer index=vocabulary.get(term);
        if(index!=null) counts.merge(index,1,Integer::sum);
    }
}
