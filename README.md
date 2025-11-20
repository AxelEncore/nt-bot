# Система отслеживания активности сотрудников

Автоматизированная система для отслеживания активности сотрудников в Notion и на Minecraft сервере с механикой streak (дни подряд), аналогичной Duolingo.

## 📋 Содержание

- [Описание](#описание)
- [Возможности](#возможности)
- [Технические ограничения](#технические-ограничения)
- [Требования](#требования)
- [Быстрый старт](#быстрый-старт)
- [Детальная установка](#детальная-установка)
- [Конфигурация](#конфигурация)
- [Использование](#использование)
- [Мониторинг](#мониторинг)
- [Устранение неполадок](#устранение-неполадок)
- [Безопасность](#безопасность)

## 📖 Описание

Система состоит из двух независимых трекеров, работающих параллельно:

1. **Notion Activity Tracker** - отслеживает активность пользователей в Notion
2. **Minecraft Activity Tracker** - отслеживает заходы на Minecraft сервер

Оба трекера обновляют базу данных "Сотрудники" в Notion, поддерживая механику streak для мотивации регулярной активности.

## ✨ Возможности

- ✅ Автоматическое отслеживание активности в Notion через API
- ✅ Отслеживание игроков на Minecraft сервере через RCON
- ✅ Подсчет последовательных дней активности (streak)
- ✅ Автоматический сброс streak при пропуске дня
- ✅ Работа с часовым поясом UTC+3 (Москва)
- ✅ Автоматический перезапуск при сбоях через systemd
- ✅ Подробное логирование для мониторинга
- ✅ Соблюдение rate limits Notion API
- ✅ Graceful shutdown при остановке

## ⚠️ Технические ограничения

### Отслеживание активности в Notion

**ВАЖНО**: Notion API не предоставляет прямые события входа пользователей в рабочее пространство.

**Текущий подход**: Система отслеживает активность через:
- Изменения в связанных задачах (свойство "Все задачи")
- Поле "Last edited time" для определения последнего редактирования
- Проверка, что сотрудник сам редактировал свои задачи

**Что это означает**:
- ✅ Фиксируется активность при создании/редактировании задач
- ❌ НЕ фиксируется простое открытие рабочего пространства без действий
- ✅ Система работает автоматически без действий пользователей
- ✅ Streak обновляется при любой активности в течение дня

**Альтернативные решения** (для полной автоматизации):
1. Использовать Notion webhooks (если доступны в вашем плане)
2. Создать простую веб-страницу для быстрой отметки присутствия
3. Интегрировать с другими системами аутентификации

## 🔧 Требования

### Системные требования

- Ubuntu 20.04 LTS или новее
- Python 3.8+
- Доступ к интернету
- Права root для установки systemd service

### Notion требования

- Notion API ключ (Integration Token)
- ID базы данных "Сотрудники"
- База данных должна быть shared с интеграцией

### Структура базы данных "Сотрудники"

Обязательные поля:
- `Имя` (Title) - имя сотрудника
- `Person` (Person) - ссылка на профиль пользователя Notion
- `Все задачи` (Relation) - связь с базой задач
- `Заходит дней подряд` (Number) - счетчик streak для Notion
- `Последний раз заходил` (Date) - дата последней активности в Notion
- `minecraft name` (Text) - никнейм в Minecraft (опционально)
- `Дней на сервере` (Number) - счетчик streak для Minecraft (опционально)
- `Заходил на сервер` (Date) - дата последнего захода на сервер (опционально)

## 🚀 Быстрый старт

### 1. Клонирование репозитория

```bash
git clone <repository-url>
cd nt-bot
```

### 2. Получение ID базы данных

```bash
# Установите зависимости для скрипта
pip3 install notion-client

# Запустите утилиту
python3 scripts/get_database_id.py

# Введите API ключ и название базы данных
```

### 3. Настройка конфигурации

```bash
# Скопируйте пример конфигурации
cp .env.example .env

# Отредактируйте .env и укажите полученный EMPLOYEES_DB_ID
nano .env
```

### 4. Тестирование подключений

```bash
# Установите зависимости
pip3 install -r requirements.txt

# Запустите тесты
python3 scripts/test_connection.py
```

### 5. Установка и запуск

```bash
# Запустите скрипт установки
sudo bash scripts/install.sh

# Система автоматически запустится как systemd service
```

## 📦 Детальная установка

### Шаг 1: Подготовка сервера

```bash
# Обновите систему
sudo apt-get update && sudo apt-get upgrade -y

# Установите необходимые пакеты
sudo apt-get install -y python3 python3-pip python3-venv git
```

### Шаг 2: Создание Notion Integration

1. Перейдите на https://www.notion.so/my-integrations
2. Нажмите "New integration"
3. Дайте название (например, "Activity Tracker")
4. Выберите workspace
5. Скопируйте "Internal Integration Token" - это ваш API ключ

### Шаг 3: Подключение интеграции к базе данных

1. Откройте базу данных "Сотрудники" в Notion
2. Нажмите "..." (три точки) в правом верхнем углу
3. Выберите "Add connections"
4. Найдите и выберите вашу интеграцию "Activity Tracker"

### Шаг 4: Получение ID базы данных

**Вариант А: Через утилиту**

```bash
python3 scripts/get_database_id.py
```

**Вариант Б: Вручную из URL**

URL базы данных выглядит так:
```
https://www.notion.so/workspace/1234567890abcdef1234567890abcdef?v=...
                              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                              Это ID базы данных
```

Добавьте дефисы: `12345678-90ab-cdef-1234-567890abcdef`

### Шаг 5: Настройка .env файла

```bash
cp .env.example .env
nano .env
```

Заполните:
```env
NOTION_API_KEY=ntn_ваш_ключ_здесь
EMPLOYEES_DB_ID=12345678-90ab-cdef-1234-567890abcdef

# Опционально: настройте интервалы
CHECK_INTERVAL=900          # 15 минут для Notion
MC_CHECK_INTERVAL=300       # 5 минут для Minecraft
```

### Шаг 6: Тестирование

```bash
# Создайте виртуальное окружение
python3 -m venv venv
source venv/bin/activate

# Установите зависимости
pip install -r requirements.txt

# Запустите тесты
python3 scripts/test_connection.py
```

Ожидаемый вывод:
```
✅ Все тесты пройдены! Система готова к работе.
```

### Шаг 7: Автоматическая установка

```bash
sudo bash scripts/install.sh
```

Скрипт выполнит:
- Установку зависимостей
- Создание виртуального окружения
- Копирование файлов в `/opt/activity-tracker`
- Настройку systemd service
- Запуск сервиса

### Шаг 8: Ручная установка (альтернатива)

```bash
# Создайте директорию
sudo mkdir -p /opt/activity-tracker
sudo cp -r * /opt/activity-tracker/
cd /opt/activity-tracker

# Создайте виртуальное окружение
sudo python3 -m venv venv
sudo venv/bin/pip install -r requirements.txt

# Настройте права
sudo chmod 600 .env
sudo chmod +x *.py

# Установите systemd service
sudo cp systemd/activity-tracker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable activity-tracker
sudo systemctl start activity-tracker
```

## ⚙️ Конфигурация

### Переменные окружения (.env)

```env
# === NOTION API ===
NOTION_API_KEY=ntn_ваш_api_ключ_здесь
EMPLOYEES_DB_ID=your_database_id_here

# === ИНТЕРВАЛЫ ПРОВЕРКИ (секунды) ===
CHECK_INTERVAL=900          # Notion: 15 минут (рекомендуется)
MC_CHECK_INTERVAL=300       # Minecraft: 5 минут (рекомендуется)

# === MINECRAFT SERVER ===
MC_HOST=213.152.43.224
MC_PORT=25575
MC_PASSWORD=your_rcon_password_here
```

### Оптимальные интервалы проверок

**Notion API**:
- Лимит: ~3 запроса в секунду
- Рекомендуемый интервал: **15-30 минут** (900-1800 секунд)
- Минимальный интервал: 5 минут (300 секунд)

**Minecraft Server**:
- Лимит: зависит от настроек RCON
- Рекомендуемый интервал: **5-10 минут** (300-600 секунд)
- Минимальный интервал: 1 минута (60 секунд)

### Логика streak

**Увеличение streak**:
- Пользователь заходит на следующий день → streak + 1

**Сохранение streak**:
- Пользователь заходит в тот же день повторно → streak не меняется

**Сброс streak**:
- Пользователь пропускает день (разница > 1 день) → streak = 1

**Часовой пояс**:
- Используется UTC+3 (Москва)
- Новый день начинается в 00:00 по московскому времени

## 📊 Использование

### Управление сервисом

```bash
# Статус
sudo systemctl status activity-tracker

# Запуск
sudo systemctl start activity-tracker

# Остановка
sudo systemctl stop activity-tracker

# Перезапуск
sudo systemctl restart activity-tracker

# Автозапуск при старте системы
sudo systemctl enable activity-tracker

# Отключить автозапуск
sudo systemctl disable activity-tracker
```

### Просмотр логов

```bash
# Логи systemd (в реальном времени)
sudo journalctl -u activity-tracker -f

# Логи systemd (последние 100 строк)
sudo journalctl -u activity-tracker -n 100

# Файлы логов
tail -f /var/log/activity_tracker.log
tail -f /var/log/notion_tracker.log
tail -f /var/log/minecraft_tracker.log
```

### Ручной запуск (для тестирования)

```bash
cd /opt/activity-tracker
source venv/bin/activate

# Запустить оба трекера
python3 main.py

# Запустить только Notion трекер
python3 notion_tracker.py

# Запустить только Minecraft трекер
python3 minecraft_tracker.py
```

## 🔍 Мониторинг

### Проверка работоспособности

```bash
# Проверить, что сервис запущен
sudo systemctl is-active activity-tracker

# Проверить последние логи
sudo journalctl -u activity-tracker --since "10 minutes ago"

# Проверить наличие ошибок
sudo journalctl -u activity-tracker --priority=err --since "1 hour ago"
```

### Ключевые индикаторы в логах

**Успешная работа**:
```
✅ Обновлена активность для Иван Иванов: streak=5, дата=2025-11-20
✅ Обновлена активность на сервере для Петр Петров (player123): streak=3
Проверка завершена. Обновлено записей: 2
```

**Проблемы**:
```
❌ EMPLOYEES_DB_ID не установлен!
❌ Ошибка подключения к Notion: Unauthorized
❌ Не удалось подключиться к серверу 213.152.43.224:25575
```

### Автоматические алерты

Для настройки алертов при сбоях используйте systemd email alerts:

```bash
# Установите postfix для email
sudo apt-get install postfix

# Настройте systemd OnFailure
sudo systemctl edit activity-tracker

# Добавьте:
[Unit]
OnFailure=status-email@%n.service
```

## 🐛 Устранение неполадок

### Проблема: "EMPLOYEES_DB_ID не установлен"

**Решение**:
```bash
# Проверьте .env файл
cat /opt/activity-tracker/.env

# Убедитесь, что есть строка:
EMPLOYEES_DB_ID=12345678-90ab-cdef-1234-567890abcdef

# Получите ID заново
python3 scripts/get_database_id.py
```

### Проблема: "Notion API: Unauthorized"

**Причины**:
1. Неверный API ключ
2. Интеграция не подключена к базе данных

**Решение**:
1. Проверьте API ключ в .env
2. Откройте базу данных в Notion → "..." → "Add connections" → выберите интеграцию

### Проблема: "Не удалось подключиться к Minecraft серверу"

**Причины**:
1. Сервер выключен
2. Неверный пароль RCON
3. Порт RCON закрыт firewall

**Решение**:
```bash
# Проверьте доступность порта
telnet 213.152.43.224 25575

# Проверьте настройки firewall на сервере Minecraft
# В server.properties должно быть:
enable-rcon=true
rcon.port=25575
rcon.password=ваш_пароль
```

### Проблема: Streak не обновляется для некоторых пользователей

**Причины**:
1. У сотрудника нет связанного профиля Person
2. Нет связанных задач в свойстве "Все задачи"
3. Сотрудник не редактировал задачи

**Решение**:
1. Убедитесь, что в базе заполнено поле "Person"
2. Свяжите задачи с сотрудником через свойство "Все задачи"
3. Попросите сотрудника отредактировать любую свою задачу

### Проблема: Высокая нагрузка / Rate Limit

**Решение**:
```bash
# Увеличьте интервал проверок
nano /opt/activity-tracker/.env

# Установите:
CHECK_INTERVAL=1800  # 30 минут вместо 15

# Перезапустите сервис
sudo systemctl restart activity-tracker
```

### Проблема: Сервис не запускается после перезагрузки

**Решение**:
```bash
# Включите автозапуск
sudo systemctl enable activity-tracker

# Проверьте статус
sudo systemctl status activity-tracker

# Проверьте логи
sudo journalctl -u activity-tracker -n 50
```

## 🔒 Безопасность

### Хранение секретов

```bash
# Убедитесь, что .env имеет правильные права
sudo chmod 600 /opt/activity-tracker/.env

# Владелец должен быть root
sudo chown root:root /opt/activity-tracker/.env
```

### Firewall

```bash
# Ограничьте доступ к VDS (Ubuntu UFW)
sudo ufw enable
sudo ufw allow ssh
sudo ufw deny from any to any port 25575  # Блокировать RCON снаружи
```

### Регулярные обновления

```bash
# Обновляйте систему
sudo apt-get update && sudo apt-get upgrade -y

# Обновляйте Python зависимости
cd /opt/activity-tracker
source venv/bin/activate
pip install --upgrade -r requirements.txt

# Перезапустите сервис
sudo systemctl restart activity-tracker
```

### Ротация логов

```bash
# Создайте конфигурацию logrotate
sudo nano /etc/logrotate.d/activity-tracker

# Добавьте:
/var/log/*_tracker.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
}
```

## 📈 Расширенные возможности

### Добавление веб-интерфейса для ручной отметки

Для пользователей, которые хотят отметиться без активности в задачах:

```python
# web_checkin.py
from flask import Flask, request
from notion_tracker import NotionActivityTracker

app = Flask(__name__)

@app.route('/checkin', methods=['POST'])
def checkin():
    employee_id = request.form.get('employee_id')
    # Логика обновления streak
    return "Success"
```

### Интеграция с Telegram Bot

Добавьте возможность отметки через Telegram:

```python
# telegram_bot.py
from telegram.ext import Updater, CommandHandler

def checkin(update, context):
    user_id = update.effective_user.id
    # Обновить активность в Notion
    update.message.reply_text("✅ Активность зафиксирована!")
```

### Статистика и отчеты

Создайте скрипт для генерации отчетов:

```bash
python3 scripts/generate_report.py --period weekly
```

## 📞 Поддержка

При возникновении проблем:

1. Проверьте логи: `sudo journalctl -u activity-tracker -f`
2. Запустите тесты: `python3 scripts/test_connection.py`
3. Проверьте конфигурацию: `cat /opt/activity-tracker/.env`

## 📄 Лицензия

MIT License - свободное использование и модификация

## 🤝 Вклад

Pull requests приветствуются! Для больших изменений сначала откройте issue.

---

**Важно**: Помните, что Notion API не предоставляет события входа пользователей. Система отслеживает активность через редактирование задач. Для полной автоматизации рассмотрите альтернативные подходы из раздела "Технические ограничения".
