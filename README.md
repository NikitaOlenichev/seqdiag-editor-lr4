# Лабораторная работа № 4. Тестирование и мониторинг

Редактор диаграмм последовательности, вариант 9. Папка проекта `seqdiag-editor-lr4` содержит REST-прототип из ЛР № 3, тесты ЛР № 4, начальную миграцию и конфигурацию мониторинга.

## Тестирование в PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests/test_main.py -v
.\.venv\Scripts\python.exe -m pytest tests/test_integration.py -v
.\.venv\Scripts\python.exe -m pytest --ignore=tests/test_integration.py --cov=app --cov-report=term-missing
```

Для интеграционного прогона нужен запущенный Docker Engine с Linux-контейнерами. Фикстура запускает временный PostgreSQL 16, применяет миграцию Alembic и останавливает контейнер по завершении. Для проверки с отдельной пустой тестовой PostgreSQL можно задать `LAB4_TEST_DATABASE_URL` в формате `postgresql+psycopg://user:password@localhost:5432/test_db`.

## Стенд мониторинга

```powershell
docker compose -p seqdiag-lr4 up --build -d
docker compose -p seqdiag-lr4 ps
curl.exe http://localhost:8001/health
curl.exe -s http://localhost:8001/metrics | Select-String 'http_requests_total'
```

- [API](http://localhost:8001/docs) — маршруты редактирования, валидации, импорта и экспорта.
- [Prometheus Targets](http://localhost:9090/targets) — цель `fastapi` собирает `api:8000/metrics` раз в 15 секунд.
- [Grafana](http://localhost:3000/d/seqdiag-fastapi) — панель FastAPI Monitoring. На новом локальном стенде начальные данные входа Grafana — `admin` / `admin`.

Если путь файла экспорта содержит кириллицу, заголовок `X-Saved-To` передаёт этот путь с процентным кодированием UTF-8.

Для формирования временных рядов запустите в PowerShell серию запросов. Панели p95 и RPS используют несколько последовательных замеров Prometheus.

```powershell
1..45 | ForEach-Object {
    curl.exe -s -o NUL http://localhost:8001/projects
    curl.exe -s -o NUL http://localhost:8001/projects/999999
    Start-Sleep -Seconds 1
}
```

Остановка стенда с сохранением данных

```powershell
docker compose -p seqdiag-lr4 down
```
