package student.sentiment;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import java.util.Map;
@RestController
public class SentimentController {
    private final SentimentModel model;
    private final MeterRegistry metrics;
    private final String pod=System.getenv().getOrDefault("HOSTNAME","local");
    public SentimentController(SentimentModel model,MeterRegistry metrics) {this.model=model;this.metrics=metrics;}
    @GetMapping("/api/sentiment")
    public Map<String,Object> sentiment(@RequestParam String text) {
        if(text.isBlank()||text.length()>20000)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"text must contain 1..20000 characters");
        Timer.Sample sample=Timer.start(metrics);
        var result=model.predict(text);
        sample.stop(metrics.timer("sentiment.inference","model",result.model()));
        metrics.counter("sentiment.predictions","sentiment",result.sentiment()).increment();
        return Map.of("sentiment",result.sentiment(),"positiveProbability",result.positiveProbability(),
                      "matchedFeatures",result.matchedFeatures(),"model",result.model(),"pod",pod);
    }
}
