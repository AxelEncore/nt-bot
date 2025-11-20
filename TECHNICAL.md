# Техническая документация

## Архитектура системы

### Обзор компонентов

```
┌─────────────────────────────────────────────────────────────┐
│                      main.py                                │
│           (Orchestrator с многопоточностью)                 │
└───────────────────┬─────────────────────────┬───────────────┘
                    │                         │
        ┌───────────▼──────────┐  ┌──────────▼────────────┐
        │  notion_tracker.py   │  │ minecraft_tracker.py  │
        │  (Thread 1)          │  │  (Thread 2)           │
        └───────────┬──────────┘  └──────────┬────────────┘
                    │                        │
         ┌──────────▼────────────┐ ┌────────▼──────────────┐
         │   Notion API          │ │  Minecraft RCON       │
         │   (REST API)          │ │  (TCP Socket)         │
         └──────────┬────────────┘ └────────┬──────────────┘
                    │                       │
                    └───────────┬───────────┘
                                │
                    ┌───────────▼────────────┐
                    │   Notion Database      │
                    │   "Сотрудники"         │
                    └────────────────────────┘
```

### Потоки выполнения

**Main Thread**:
- Инициализация конфигурации
- Создание рабочих потоков
- Обработка сигналов (SIGINT, SIGTERM)
- Graceful shutdown

**Notion Tracker Thread**:
- Периодический опрос базы данных "Сотрудники"
- Проверка активности через Last Edited Time
- Расчет и обновление streak
- Обработка ошибок с retry логикой

**Minecraft Tracker Thread**:
- Периодическое подключение к RCON
- Получение списка онлайн игроков
- Сопоставление с базой данных
- Обновление streak для Minecraft

## Детали реализации

### Отслеживание активности в Notion

#### Алгоритм определения активности

```python
def get_latest_activity(employee_page):
    """
    1. Получить last_edited_time страницы сотрудника
    2. Получить ID пользователя Notion из свойства Person
    3. Получить список связанных задач через свойство "Все задачи"
    4. Для каждой задачи:
       - Проверить, был ли сотрудник последним редактором (last_edited_by)
       - Если да, учесть last_edited_time этой задачи
    5. Вернуть самое позднее время активности
    """
```

**Ключевые поля для отслеживания**:

```python
# Страница сотрудника
employee_page = {
    "id": "page_id",
    "last_edited_time": "2025-11-20T15:30:00.000Z",
    "last_edited_by": {"id": "user_id"},
    "properties": {
        "Person": {
            "type": "people",
            "people": [{"id": "notion_user_id"}]
        },
        "Все задачи": {
            "type": "relation",
            "relation": [
                {"id": "task_id_1"},
                {"id": "task_id_2"}
            ]
        }
    }
}

# Задача
task_page = {
    "id": "task_id",
    "last_edited_time": "2025-11-20T16:45:00.000Z",
    "last_edited_by": {"id": "user_id"}
}
```

#### Логика streak

```python
def calculate_streak(last_login, current_streak):
    """
    Часовой пояс: UTC+3 (Москва)
    Новый день: 00:00

    Входные данные:
    - last_login: datetime последнего учтенного захода
    - current_streak: текущее значение streak

    Логика:
    1. Преобразовать даты в московское время
    2. Получить начало дня (00:00) для обеих дат
    3. Вычислить разницу в днях:
       - 0 дней: заход в тот же день → streak не меняется
       - 1 день: заход на следующий день → streak + 1
       - >1 дня: пропуск дня(ей) → streak = 1

    Возвращает: (новый streak, дата обновления)
    """
```

**Примеры расчета**:

| Последний заход | Текущая дата | Текущий streak | Новый streak | Объяснение |
|----------------|--------------|----------------|--------------|------------|
| 2025-11-19 | 2025-11-19 | 5 | 5 | Тот же день, не меняем |
| 2025-11-19 | 2025-11-20 | 5 | 6 | След. день, увеличиваем |
| 2025-11-18 | 2025-11-20 | 5 | 1 | Пропущен день, сбрасываем |
| null | 2025-11-20 | 0 | 1 | Первый заход |

### Обработка часовых поясов

```python
import pytz
from datetime import datetime

MOSCOW_TZ = pytz.timezone('Europe/Moscow')

# Получение текущего времени в Москве
now = datetime.now(MOSCOW_TZ)

# Преобразование UTC времени из Notion в московское
utc_time = datetime.fromisoformat('2025-11-20T15:30:00.000Z')
moscow_time = utc_time.astimezone(MOSCOW_TZ)

# Получение начала дня (00:00)
day_start = moscow_time.replace(hour=0, minute=0, second=0, microsecond=0)
```

### Интеграция с Minecraft через RCON

#### Протокол RCON

RCON (Remote Console) - протокол для удаленного управления Minecraft сервером.

**Конфигурация server.properties**:
```properties
enable-rcon=true
rcon.port=25575
rcon.password=your_secure_password
broadcast-rcon-to-ops=true
```

#### Получение списка игроков

```python
from mcrcon import MCRcon

with MCRcon(host, password, port) as mcr:
    response = mcr.command("list")
    # Ответ: "There are 3 of a max of 20 players online: Player1, Player2, Player3"
```

**Парсинг ответа**:
```python
# Формат: "There are N of a max of M players online: Player1, Player2, ..."

parts = response.split(":", 1)
if len(parts) == 2:
    players_str = parts[1].strip()
    if players_str:
        players = [p.strip() for p in players_str.split(",")]
    else:
        players = []
```

#### Сопоставление с базой данных

```python
# 1. Получить всех сотрудников с Minecraft никнеймами
employees_map = {
    "player1": employee_page_1,
    "player2": employee_page_2,
}

# 2. Получить онлайн игроков
online_players = ["player1", "player3"]

# 3. Обновить streak для игроков из базы
for player in online_players:
    if player in employees_map:
        update_minecraft_activity(player, employees_map[player])
```

## Обработка ошибок

### Retry механизм

```python
MAX_RETRIES = 3
RETRY_DELAY = 5  # секунд

retries = 0
while retries < MAX_RETRIES:
    try:
        # Выполнить операцию
        result = api_call()
        break
    except Exception as e:
        retries += 1
        logger.error(f"Ошибка (попытка {retries}/{MAX_RETRIES}): {e}")
        if retries < MAX_RETRIES:
            time.sleep(RETRY_DELAY * retries)  # Экспоненциальная задержка
        else:
            raise
```

### Типы ошибок и обработка

| Тип ошибки | Причина | Обработка |
|-----------|---------|-----------|
| `APIResponseError` | Неверный запрос к Notion API | Логирование + retry |
| `ConnectionError` | Нет соединения с интернетом | Retry с увеличенной задержкой |
| `Unauthorized` | Неверный API ключ | Критическая ошибка, остановка |
| `ObjectNotFound` | База данных не найдена | Критическая ошибка, остановка |
| `RateLimitError` | Превышен лимит запросов | Увеличение интервала, retry |
| `MCRcon timeout` | Minecraft сервер не отвечает | Логирование, продолжение работы |

### Graceful Shutdown

```python
import signal
import threading

shutdown_flag = threading.Event()

def signal_handler(signum, frame):
    logger.info(f"Получен сигнал {signum}")
    shutdown_flag.set()

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# В рабочем цикле
while not shutdown_flag.is_set():
    process_data()
    shutdown_flag.wait(timeout=CHECK_INTERVAL)
```

## Rate Limits и оптимизация

### Notion API Limits

**Официальные лимиты**:
- 3 запроса в секунду (burst)
- ~1000 запросов в 5 минут (sustained)

**Наш подход**:
- Периодические проверки каждые 15 минут
- Пауза 0.5 секунды между обработкой сотрудников
- Batch запросы при возможности

**Расчет нагрузки**:
```
Сотрудников: 50
Проверка одного сотрудника: ~3-5 запросов
  - 1 запрос: получить страницу сотрудника
  - 1 запрос: обновить свойства
  - 1-3 запроса: получить связанные задачи

Итого: 50 * 4 = 200 запросов
Время: 200 * 0.5s = 100 секунд (~2 минуты)
Частота: каждые 15 минут
Запросов в час: 200 * 4 = 800 (в пределах лимита)
```

### RCON оптимизация

```python
# Используем контекстный менеджер для автоматического закрытия
with MCRcon(host, password, port, timeout=10) as mcr:
    response = mcr.command("list")
    # Соединение автоматически закроется

# Timeout для предотвращения зависания
timeout=10  # секунд
```

## Логирование

### Конфигурация

```python
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/activity_tracker.log'),
        logging.StreamHandler()  # Для systemd journal
    ]
)
```

### Уровни логирования

| Уровень | Использование | Примеры |
|---------|--------------|---------|
| DEBUG | Детальная отладка | "Дней с последнего захода: 1" |
| INFO | Нормальная работа | "✅ Обновлена активность для Иван" |
| WARNING | Потенциальные проблемы | "Активность не обнаружена для Петр" |
| ERROR | Ошибки с retry | "Ошибка получения задач (попытка 2/3)" |
| CRITICAL | Критические ошибки | "EMPLOYEES_DB_ID не установлен" |

### Формат сообщений

```python
# Успешные операции
logger.info(f"✅ Обновлена активность для {name}: streak={streak}, дата={date}")

# Начало/конец цикла
logger.info("=" * 60)
logger.info("Начало проверки активности")
logger.info("=" * 60)

# Ошибки
logger.error(f"❌ Ошибка: {e}")

# Отладка
logger.debug(f"Получено {len(tasks)} задач для сотрудника")
```

## Безопасность

### Хранение секретов

**Используем python-dotenv**:
```python
from dotenv import load_dotenv
load_dotenv()

api_key = os.getenv('NOTION_API_KEY')
```

**Права доступа**:
```bash
chmod 600 .env  # Только владелец может читать/писать
chown root:root .env  # Владелец - root
```

### Валидация входных данных

```python
# Проверка обязательных переменных
if not EMPLOYEES_DB_ID:
    logger.error("EMPLOYEES_DB_ID не установлен!")
    sys.exit(1)

# Валидация формата ID
import re
uuid_pattern = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
if not uuid_pattern.match(EMPLOYEES_DB_ID):
    logger.error("Неверный формат EMPLOYEES_DB_ID")
    sys.exit(1)
```

### SQL Injection защита

Не применимо - используем Notion API (REST), а не SQL.

### Защита от переполнения логов

```python
# Ограничение вывода больших структур
logger.debug(f"Response: {str(response)[:200]}...")  # Первые 200 символов

# Ротация логов через logrotate
/var/log/*_tracker.log {
    daily
    rotate 7
    compress
}
```

## Тестирование

### Unit тесты

```python
import unittest
from datetime import datetime
from notion_tracker import NotionActivityTracker

class TestStreakCalculation(unittest.TestCase):
    def setUp(self):
        self.tracker = NotionActivityTracker(api_key="test", database_id="test")

    def test_same_day_login(self):
        last_login = datetime(2025, 11, 20, 10, 0)
        current_streak = 5
        new_streak, _ = self.tracker.calculate_streak(last_login, current_streak)
        self.assertEqual(new_streak, 5)

    def test_next_day_login(self):
        last_login = datetime(2025, 11, 19, 23, 0)
        current_streak = 5
        new_streak, _ = self.tracker.calculate_streak(last_login, current_streak)
        self.assertEqual(new_streak, 6)

    def test_skipped_day(self):
        last_login = datetime(2025, 11, 18, 10, 0)
        current_streak = 5
        new_streak, _ = self.tracker.calculate_streak(last_login, current_streak)
        self.assertEqual(new_streak, 1)
```

### Интеграционные тесты

```bash
# Запуск test_connection.py
python3 scripts/test_connection.py

# Ожидаемые проверки:
# 1. Подключение к Notion API
# 2. Доступ к базе данных
# 3. Получение списка сотрудников
# 4. Подключение к Minecraft RCON
# 5. Работа с часовым поясом
```

### Нагрузочное тестирование

```python
# Симуляция большого количества сотрудников
import time

start = time.time()
tracker.check_and_update_activity()
duration = time.time() - start

print(f"Время обработки {num_employees} сотрудников: {duration:.2f}s")
print(f"Среднее время на сотрудника: {duration/num_employees:.2f}s")
```

## Мониторинг и метрики

### Системные метрики

```bash
# CPU и память
top -b -n 1 | grep python3

# Использование диска (логи)
du -sh /var/log/*_tracker.log

# Сетевая активность
sudo netstat -tupn | grep python3
```

### Application метрики

**Добавить в код**:
```python
# Счетчики
processed_count = 0
error_count = 0
api_call_count = 0

# Время выполнения
import time
start_time = time.time()
process()
duration = time.time() - start_time

logger.info(f"Обработано: {processed_count}, Ошибок: {error_count}, Время: {duration:.2f}s")
```

### Healthcheck endpoint

Для продакшн развертывания добавить HTTP healthcheck:

```python
from flask import Flask

app = Flask(__name__)

@app.route('/health')
def health():
    # Проверить работоспособность
    return {"status": "ok", "timestamp": datetime.now().isoformat()}
```

## Масштабирование

### Горизонтальное масштабирование

Для больших команд (>100 сотрудников):

```python
# Разделить сотрудников по группам
def get_employees_batch(start_cursor=None):
    return client.databases.query(
        database_id=EMPLOYEES_DB_ID,
        start_cursor=start_cursor,
        page_size=50  # Обрабатывать по 50
    )

# Запустить несколько инстансов с разными фильтрами
```

### Кэширование

```python
from functools import lru_cache
from datetime import timedelta

@lru_cache(maxsize=128)
def get_employee_tasks_cached(employee_id, cache_key):
    # cache_key меняется каждые 15 минут
    return get_employee_tasks(employee_id)

# Использование
cache_key = int(time.time() // 900)  # 15 минут
tasks = get_employee_tasks_cached(emp_id, cache_key)
```

## FAQ для разработчиков

**Q: Почему не используем webhooks?**
A: Notion webhooks доступны не во всех планах и требуют публичного endpoint. Polling проще в развертывании.

**Q: Почему многопоточность, а не multiprocessing?**
A: Задачи I/O-bound (сеть), многопоточность достаточна. GIL не проблема.

**Q: Как добавить поддержку других игр?**
A: Создайте новый модуль аналогичный minecraft_tracker.py с протоколом вашей игры.

**Q: Можно ли использовать async/await?**
A: Да, можно переписать на aiohttp + asyncio для лучшей производительности.

**Q: Как тестировать без реального Notion API?**
A: Используйте моки:
```python
from unittest.mock import Mock, patch

with patch('notion_client.Client') as mock_client:
    mock_client.databases.query.return_value = {"results": []}
    tracker = NotionActivityTracker("test", "test")
```

## Дальнейшее развитие

### Roadmap

1. **v2.0** - Webhooks вместо polling
2. **v2.1** - Dashboard для просмотра статистики
3. **v2.2** - Telegram bot для ручной отметки
4. **v3.0** - Поддержка множества баз данных
5. **v3.1** - Gamification (achievements, leaderboard)

### Вклад в проект

Приветствуются PR с:
- Улучшениями производительности
- Дополнительными тестами
- Документацией
- Багфиксами

---

Для вопросов по разработке создавайте Issues в репозитории.
