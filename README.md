# Sentiment API в Minikube

Java REST API с локальной моделью тональности, тремя репликами, LoadBalancer,
Ingress, CPU HPA и мониторингом Prometheus/Grafana. Модель действительно обучена
на GLUE SST-2. Внешние ИИ API и ключи не используются.

## Проверенный результат

- Minikube 1.39.0, Kubernetes 1.35.0, два узла, Docker driver и containerd.
- Spring Boot 3.5.8, Java 21, Actuator и Micrometer.
- Образ `sentiment-api:1.1`: 68 039 945 байт, пользователь 10001.
- TF-IDF (униграммы/биграммы, 30 000 признаков) и логистическая регрессия.
- Обучение: 67 349 примеров. Отдельная официальная dev-выборка: 872 примера.
- Accuracy: 80,96%, F1 положительного класса: 82,15%.
- Вероятности Python и Java на пяти контрольных фразах совпали с погрешностью
  не более 1,39e-17. Проверка не заменяет оценку качества на dev-выборке.
- При проверке LoadBalancer 60 запросов распределились между тремя подами: 16/18/26.
- Проверен автоматический цикл HPA: 3 -> 6 -> 3.
- Итоговая нагрузка внутри кластера: 422 426 ответов HTTP 200, 0 ошибок,
  24 клиента, 180 секунд. Клиентские P50/P95: 4,67/45,74 мс.

Скриншоты находятся в [docs/evidence](docs/evidence). Исходный результат нагрузки:
[hpa-test.json](docs/evidence/hpa-test.json), проверка API и балансировки:
[integration-check.json](docs/evidence/integration-check.json).

Модель рассчитана на английские тексты, преимущественно отзывы о фильмах.
Сарказм, другой язык и перенос в другую предметную область могут давать ошибки.
При отсутствии известных признаков API возвращает `unknown`. Значение
`positiveProbability` - выход классификатора, его калибровка отдельно не проверялась.

## Структура

```text
app/          Maven-проект, Dockerfile, Java-код и model.json
model/        обучение, версии Python-зависимостей, метрики, контрольные фразы
k8s/          Namespace, Deployment, Service, Ingress, HPA, ServiceMonitor, load Job
monitoring/   Helm values, дашборд Grafana и ConfigMap
scripts/      генератор ограниченной нагрузки
```

## Подготовка Windows

Нужны Docker Desktop с Linux containers, kubectl и Helm 3. Проверено при 12 CPU
и 16 ГиБ памяти Docker Desktop. Команды запускайте из корня репозитория в PowerShell.
Используется отдельный профиль `sentiment-lab`. Не применяйте команды к чужому
существующему профилю с таким именем.

```powershell
New-Item -ItemType Directory -Force .local | Out-Null
Invoke-WebRequest https://storage.googleapis.com/minikube/releases/v1.39.0/minikube-windows-amd64.exe -OutFile .local/minikube.exe
$env:MINIKUBE_HOME = Join-Path (Get-Location) '.local/minikube'
$env:KUBECONFIG = Join-Path (Get-Location) '.local/kubeconfig.yaml'
& .local/minikube.exe start -p sentiment-lab --driver=docker --container-runtime=containerd --cpus=4 --memory=8192mb --nodes=2 --kubernetes-version=v1.35.0 --addons=metrics-server
kubectl get nodes -o wide
```

Для двух узлов не задавайте одинаковые фиксированные `--ports`: Docker не может
занять один порт хоста дважды. Используйте tunnel и port-forward, как ниже.

## Образ и приложение

```powershell
docker build -t sentiment-api:1.1 app
docker image inspect sentiment-api:1.1 --format '{{.Size}}'
& .local/minikube.exe image load sentiment-api:1.1 -p sentiment-lab
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml -f k8s/ingress.yaml -f k8s/hpa.yaml
kubectl -n sentiment rollout status deployment/sentiment-api
```

## Prometheus и Grafana

Создайте локальный пароль и Secret. В команды и Git не помещайте рабочие пароли.
Для примера в PowerShell пароль можно получить через `[Guid]::NewGuid().ToString('N')`.

```powershell
kubectl create namespace monitoring
$grafanaPassword = [Guid]::NewGuid().ToString('N')
kubectl -n monitoring create secret generic grafana-credentials --from-literal=admin-user=admin --from-literal="admin-password=$grafanaPassword"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
kubectl apply -f monitoring/dashboard-configmap.yaml
helm install monitoring prometheus-community/kube-prometheus-stack --version 94.5.0 -n monitoring -f monitoring/values.yaml
kubectl apply -f k8s/servicemonitor.yaml
kubectl -n monitoring get pods,pvc
```

Minikube `standard` использует локальные каталоги узла. Поэтому Grafana и Prometheus
закреплены на `sentiment-lab`, где provisioner создает каталоги. Для другой топологии
нужен StorageClass с корректной поддержкой нескольких узлов. Если Prometheus был
создан до установки nodeSelector и остался неготовым на другом узле, удалите только
его pod, чтобы StatefulSet создал замену; PVC удалять не нужно.

## Ingress

```powershell
helm repo add traefik https://traefik.github.io/charts
helm repo update
helm install ingress traefik/traefik --version 43.1.0 -n ingress --create-namespace -f monitoring/traefik-values.yaml
kubectl -n ingress port-forward svc/ingress-traefik 8089:80
```

В отдельном терминале:

```powershell
curl.exe -G --data-urlencode "text=I hate this terrible service" -H "Host: sentiment.local" http://127.0.0.1:8089/api/sentiment
```

В chart Traefik 43.1.0 тип сервиса задается через `service.spec.type`.

## Доступ к LoadBalancer и мониторингу

Каждая длительная команда выполняется в отдельном терминале. Для Minikube сохраните
переменные `MINIKUBE_HOME` и `KUBECONFIG` в новом терминале.

```powershell
& .local/minikube.exe tunnel -p sentiment-lab
kubectl -n monitoring port-forward svc/monitoring-grafana 3100:80
kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9190:9090
```

Адреса: API http://127.0.0.1:8088/api/sentiment?text=excellent,
Grafana http://127.0.0.1:3100 (admin и локальный пароль),
Prometheus http://127.0.0.1:9190. Дашборд Grafana имеет UID `sentiment-overview`.

Пример ответа:

```json
{"sentiment":"positive","positiveProbability":0.9860832733789395,"matchedFeatures":5,"model":"sst2-tfidf-logreg-v1","pod":"имя-пода"}
```

## Нагрузка и HPA

```powershell
kubectl apply -f k8s/load-job.yaml
kubectl -n sentiment get hpa,pods -w
kubectl -n sentiment logs job/sentiment-load
```

Job делает реальные запросы анализа текста 180 секунд с 24 параллельными клиентами.
Он завершится сам. После окончания HPA должен постепенно вернуться к трем репликам.
Для повторения удалите только завершенный Job `sentiment-load` и примените файл снова.
Клиент переиспользует TCP-соединения, снижая число новых подключений, и обновляет
их после 50 запросов, чтобы трафик попадал в том числе на новые реплики.

## Повторное обучение

Готовый `model.json` уже входит в проект. Для повторного обучения создайте отдельное
Python-окружение, установите `model/requirements.txt` и выполните `python model/train.py`.
Скрипт скачает официальный SST-2, обучится только на train и оценит качество на dev.
Он сохранит веса, метрики и контрольные вероятности. После изменения весов пересоберите
образ и проверьте ответы Java. Данные SST-2 в Git и архив проекта не включены.

SST-2: https://nlp.stanford.edu/sentiment/ и
https://gluebenchmark.com/tasks . Использован архив
https://dl.fbaipublicfiles.com/glue/data/SST-2.zip .

## Особенности учебного стенда

Это два Kubernetes-узла на одном физическом компьютере, поэтому отказ самого хоста
остановит весь стенд. HPA ограничен 3-6 репликами. Он масштабирует по CPU относительно
request 100m, а не относительно CPU limit 500m. На одну реплику задан heap 192m.
JRE собран через jlink; модуль java.desktop необходим Spring для java.beans.
Сервис не сохраняет тексты запросов и не обращается к внешней модели.
