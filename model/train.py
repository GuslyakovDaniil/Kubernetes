from pathlib import Path
import csv, io, json, zipfile, hashlib, urllib.request
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
import sklearn
ROOT=Path(__file__).resolve().parents[1]
archive=ROOT/'model/data/SST-2.zip'
if not archive.exists():
    archive.parent.mkdir(parents=True,exist_ok=True)
    urllib.request.urlretrieve('https://dl.fbaipublicfiles.com/glue/data/SST-2.zip',archive)
def load(name):
    with zipfile.ZipFile(archive) as z:
        rows=list(csv.DictReader(io.StringIO(z.read('SST-2/'+name+'.tsv').decode()),delimiter='\t'))
    return [r['sentence'] for r in rows],np.array([int(r['label']) for r in rows])
x_train,y_train=load('train'); x_dev,y_dev=load('dev')
vec=TfidfVectorizer(token_pattern=r'[a-z]{2,}',ngram_range=(1,2),min_df=2,
                   max_features=30000,sublinear_tf=True,norm='l2')
classifier=LogisticRegression(C=4.0,max_iter=500,random_state=42,solver='liblinear')
classifier.fit(vec.fit_transform(x_train),y_train)
prediction=classifier.predict(vec.transform(x_dev))
model={'version':'sst2-tfidf-logreg-v1','language':'en','tokenPattern':'[a-z]{2,}',
       'ngramMax':2,'sublinearTf':True,'intercept':float(classifier.intercept_[0]),
       'terms':vec.get_feature_names_out().tolist(),'idf':vec.idf_.tolist(),
       'weights':classifier.coef_[0].tolist()}
target=ROOT/'app/src/main/resources/model.json'
target.parent.mkdir(parents=True,exist_ok=True)
target.write_text(json.dumps(model,separators=(',',':')),encoding='utf-8')
metrics={'model':model['version'],'dataset':'GLUE SST-2','trainRows':len(y_train),
         'validationRows':len(y_dev),'features':len(model['terms']),
         'validationAccuracy':float(accuracy_score(y_dev,prediction)),
         'validationF1':float(f1_score(y_dev,prediction)),
         'confusionMatrix':confusion_matrix(y_dev,prediction).tolist(),
         'modelBytes':target.stat().st_size,'modelSha256':hashlib.sha256(target.read_bytes()).hexdigest(),
         'datasetSha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
         'sklearnVersion':sklearn.__version__,
         'splitPolicy':'Official train for fitting; official dev for evaluation only. No tuning on dev.'}
(ROOT/'model/metrics.json').write_text(json.dumps(metrics,indent=2))
samples=['I love this excellent product','I hate this terrible service','The movie was not good',
         'A wonderful and delightful film','This is boring and disappointing']
fixture=[{'text':s,'positiveProbability':float(p)} for s,p in
         zip(samples,classifier.predict_proba(vec.transform(samples))[:,1])]
(ROOT/'model/parity-fixtures.json').write_text(json.dumps(fixture,indent=2))
print(json.dumps(metrics,indent=2))
