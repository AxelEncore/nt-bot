#!/bin/bash
# Скрипт установки системы отслеживания активности на Ubuntu VDS

set -e  # Прерывать выполнение при ошибках

echo "=========================================="
echo "Установка Activity Tracker"
echo "=========================================="

# Проверка прав root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Пожалуйста, запустите скрипт с правами root (sudo)"
    exit 1
fi

# Обновление системы
echo "📦 Обновление системы..."
apt-get update
apt-get upgrade -y

# Установка Python и необходимых пакетов
echo "🐍 Установка Python и зависимостей..."
apt-get install -y python3 python3-pip python3-venv

# Создание директории приложения
INSTALL_DIR="/opt/activity-tracker"
echo "📁 Создание директории $INSTALL_DIR..."
mkdir -p $INSTALL_DIR

# Копирование файлов
echo "📄 Копирование файлов приложения..."
cp -r * $INSTALL_DIR/

# Создание виртуального окружения
echo "🔧 Создание виртуального окружения..."
cd $INSTALL_DIR
python3 -m venv venv

# Активация виртуального окружения и установка зависимостей
echo "📚 Установка Python пакетов..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Создание .env файла если его нет
if [ ! -f "$INSTALL_DIR/.env" ]; then
    echo "⚙️ Создание .env файла..."
    cp .env.example .env
    echo ""
    echo "⚠️  ВАЖНО: Отредактируйте файл $INSTALL_DIR/.env"
    echo "    Укажите правильный EMPLOYEES_DB_ID"
    echo ""
    read -p "Нажмите Enter после редактирования .env файла..."
fi

# Создание директории для логов
echo "📝 Создание директории для логов..."
mkdir -p /var/log
touch /var/log/activity_tracker.log
touch /var/log/notion_tracker.log
touch /var/log/minecraft_tracker.log
chmod 644 /var/log/*_tracker.log

# Установка прав
echo "🔒 Установка прав доступа..."
chmod 600 $INSTALL_DIR/.env
chmod +x $INSTALL_DIR/main.py
chmod +x $INSTALL_DIR/notion_tracker.py
chmod +x $INSTALL_DIR/minecraft_tracker.py

# Установка systemd service
echo "🔧 Установка systemd service..."
cp $INSTALL_DIR/systemd/activity-tracker.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable activity-tracker.service

# Запуск сервиса
echo "🚀 Запуск сервиса..."
systemctl start activity-tracker.service

# Проверка статуса
sleep 2
systemctl status activity-tracker.service --no-pager

echo ""
echo "=========================================="
echo "✅ Установка завершена!"
echo "=========================================="
echo ""
echo "Полезные команды:"
echo "  Статус:      systemctl status activity-tracker"
echo "  Логи:        journalctl -u activity-tracker -f"
echo "  Остановка:   systemctl stop activity-tracker"
echo "  Перезапуск:  systemctl restart activity-tracker"
echo "  Логи файлы:  tail -f /var/log/activity_tracker.log"
echo ""
