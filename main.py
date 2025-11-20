#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Главный модуль для запуска обоих трекеров (Notion и Minecraft)
Использует многопоточность для параллельной работы
"""

import os
import sys
import logging
import threading
import signal
from dotenv import load_dotenv

# Импортируем наши трекеры
from notion_tracker import NotionActivityTracker
from minecraft_tracker import MinecraftActivityTracker

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/activity_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Константы
NOTION_API_KEY = os.getenv('NOTION_API_KEY')
EMPLOYEES_DB_ID = os.getenv('EMPLOYEES_DB_ID')
MC_HOST = os.getenv('MC_HOST', '213.152.43.224')
MC_PORT = int(os.getenv('MC_PORT', 25575))
MC_PASSWORD = os.getenv('MC_PASSWORD')

# Глобальный флаг для graceful shutdown
shutdown_flag = threading.Event()


def signal_handler(signum, frame):
    """Обработчик сигналов для graceful shutdown"""
    logger.info(f"Получен сигнал {signum}. Инициирую остановку...")
    shutdown_flag.set()


def run_notion_tracker():
    """Функция для запуска Notion трекера в отдельном потоке"""
    try:
        logger.info("Запуск Notion Activity Tracker...")
        tracker = NotionActivityTracker(NOTION_API_KEY, EMPLOYEES_DB_ID)

        while not shutdown_flag.is_set():
            try:
                tracker.check_and_update_activity()
                # Ждем с проверкой флага shutdown
                shutdown_flag.wait(timeout=int(os.getenv('CHECK_INTERVAL', 900)))
            except Exception as e:
                logger.error(f"Ошибка в Notion трекере: {e}")
                if not shutdown_flag.is_set():
                    shutdown_flag.wait(timeout=5)

        logger.info("Notion трекер остановлен")

    except Exception as e:
        logger.critical(f"Критическая ошибка в Notion трекере: {e}")
        shutdown_flag.set()


def run_minecraft_tracker():
    """Функция для запуска Minecraft трекера в отдельном потоке"""
    try:
        logger.info("Запуск Minecraft Activity Tracker...")
        tracker = MinecraftActivityTracker(
            MC_HOST, MC_PORT, MC_PASSWORD,
            NOTION_API_KEY, EMPLOYEES_DB_ID
        )

        while not shutdown_flag.is_set():
            try:
                tracker.check_and_update_minecraft_activity()
                # Ждем с проверкой флага shutdown
                shutdown_flag.wait(timeout=int(os.getenv('MC_CHECK_INTERVAL', 300)))
            except Exception as e:
                logger.error(f"Ошибка в Minecraft трекере: {e}")
                if not shutdown_flag.is_set():
                    shutdown_flag.wait(timeout=5)

        logger.info("Minecraft трекер остановлен")

    except Exception as e:
        logger.critical(f"Критическая ошибка в Minecraft трекере: {e}")
        shutdown_flag.set()


def main():
    """Главная функция"""
    logger.info("=" * 70)
    logger.info("Запуск системы отслеживания активности сотрудников")
    logger.info("=" * 70)

    # Проверяем наличие необходимых переменных
    if not EMPLOYEES_DB_ID:
        logger.error("❌ EMPLOYEES_DB_ID не установлен!")
        logger.error("Укажите ID базы данных в файле .env")
        sys.exit(1)

    # Регистрируем обработчики сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Создаем и запускаем потоки
    notion_thread = threading.Thread(target=run_notion_tracker, name="NotionTracker")
    minecraft_thread = threading.Thread(target=run_minecraft_tracker, name="MinecraftTracker")

    notion_thread.start()
    minecraft_thread.start()

    logger.info("✅ Оба трекера запущены")
    logger.info("Для остановки нажмите Ctrl+C")

    # Ждем завершения обоих потоков
    notion_thread.join()
    minecraft_thread.join()

    logger.info("=" * 70)
    logger.info("Система отслеживания активности остановлена")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
