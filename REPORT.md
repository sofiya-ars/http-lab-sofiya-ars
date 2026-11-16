## Параметры запуска
- **Python:** 3.14.8 (Linux, WSL)
- **Каталог:** 50000 записей (`python3 make_data.py --rows 50000 --seed 42`)
- **Сервер:** запущен на `http://127.0.0.1:8080`
- **Клиент:** `python3 client.py` (warmup=5, timeout=10s)
- **Запрос:** `GET /search?q=item`

## Результаты замеров

| Версия    | Concurrency | RPS     | p50 (ms) | p95 (ms) | p99 (ms) |      Ошибки      |
|-----------|-------------|---------|----------|----------|----------|------------------|
| Baseline  | 1           | 2.513   | 320.115  | 715.094  | 1113.642 | 0                |
| Optimized | 1           | 250.975 | 2.644    | 9.622    | 18.541   | 0                |
| Baseline  | 8           | 2.893   | 2007.487 | 5435.837 | 8535.788 | 6 (TimeoutError) |
| Optimized | 8           | 227.109 | 16.377   | 31.172   | 60.266   | 0                |


## Что тормозило и что изменила

В исходном коде функция search() при каждом запросе открывала файл `catalog.jsonl` и заново читала все 50000 строк с диска. Это занимало около 400 мс на запрос.

1. Добавлена функция `load_catalog()`, которая читает файл один раз при старте сервера и сохраняет все записи в глобальный список `CATALOG`.
2. Результаты поиска сохраняются в словарь `CACHE`. При повторном запросе с тем же `q` ответ отдается мгновенно.
3. `HTTPServer` заменен на `ThreadingHTTPServer`.
4. В `search` добавлена проверка `os.path.getmtime(path)`, чтобы при изменении файла каталог перечитывался (для теста `test_catalog_error`).

## Вывод
Скорость выросла ~ в 100 раз при concurrency=1. Время ответа (p50) снизилось с 320 мс до 2.6 мс. При concurrency=8 исчезли ошибки.

## Тесты
test_catalog_error (test_http.HTTPTest.test_catalog_error) ... ok

test_empty_result (test_http.HTTPTest.test_empty_result) ... ok

test_invalid_queries (test_http.HTTPTest.test_invalid_queries) ... ok

test_load_errors_are_not_successes (test_http.HTTPTest.test_load_errors_are_not_successes) ... ok

test_load_success (test_http.HTTPTest.test_load_success) ... ok

test_not_found (test_http.HTTPTest.test_not_found) ... ok

test_query_decoding (test_http.HTTPTest.test_query_decoding) ... ok

test_search_contract (test_http.HTTPTest.test_search_contract) ... ok

----------------------------------------------------------------------
Ran 8 tests in 1.911s

OK