"""Bounded real inference traffic. No artificial CPU work in the service."""
from concurrent.futures import ThreadPoolExecutor
import json,time,urllib.parse,threading,os,http.client
duration=int(os.environ.get('LOAD_SECONDS','180'))
workers=int(os.environ.get('LOAD_WORKERS','24'))
base=os.environ.get('SERVICE_URL','http://127.0.0.1:8088')
text=('This wonderful movie has excellent acting and beautiful music but the plot is not good. '*40)
address=urllib.parse.urlsplit(base)
path='/api/sentiment?'+urllib.parse.urlencode({'text':text})
end=time.monotonic()+duration
lock=threading.Lock(); counts={}; errors={}; latency=[]; examples=[]
def worker():
    connection=None
    completed=0
    while time.monotonic()<end:
        started=time.monotonic()
        try:
            if connection is None: connection=http.client.HTTPConnection(address.hostname,address.port,timeout=10)
            connection.request('GET',path)
            response=connection.getresponse()
            raw=response.read()
            if response.status!=200: raise RuntimeError('HTTP '+str(response.status))
            result=json.loads(raw)
            completed+=1
            with lock:
                counts[result['pod']]=counts.get(result['pod'],0)+1
                latency.append((time.monotonic()-started)*1000)
            if completed%50==0:
                connection.close();connection=None
        except Exception as error:
            with lock:
                errors[type(error).__name__]=errors.get(type(error).__name__,0)+1
                if len(examples)<3: examples.append(repr(error))
            if connection: connection.close();connection=None
            time.sleep(.02)
    if connection: connection.close()
with ThreadPoolExecutor(max_workers=workers) as pool:
    list(pool.map(lambda _:worker(),range(workers)))
latency.sort()
result={'durationSeconds':duration,'concurrency':workers,'textCharacters':len(text),
        'requests':sum(counts.values()),'requestsByPod':counts,'errors':errors,'errorExamples':examples,
        'connectionReuse':'One connection per worker, renewed after 50 requests',
        'p50Milliseconds':latency[int(len(latency)*.50)] if latency else None,
        'p95Milliseconds':latency[int(len(latency)*.95)] if latency else None}
print(json.dumps(result),flush=True)
