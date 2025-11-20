#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт тестирования подключения к Notion и Minecraft серверу
Запускать перед развертыванием для проверки корректности настроек
"""

import os
import sys
from dotenv import load_dotenv
from notion_client import Client
from mcrcon import MCRcon
import pytz

# Загружаем переменные окружения
load_dotenv()

MOSCOW_TZ = pytz.timezone('Europe/Moscow')


def test_notion_connection():
    """Тест подключения к Notion API"""
    print("\n" + "=" * 60)
    print("Тест подключения к Notion API")
    print("=" * 60)

    api_key = os.getenv('NOTION_API_KEY')
    db_id = os.getenv('EMPLOYEES_DB_ID')

    if not api_key:
        print("❌ NOTION_API_KEY не установлен в .env файле")
        return False

    if not db_id:
        print("❌ EMPLOYEES_DB_ID не установлен в .env файле")
        print("   Используйте скрипт get_database_id.py для получения ID")
        return False

    try:
        print(f"🔗 Подключение к Notion...")
        client = Client(auth=api_key)

        # Проверяем доступ к базе данных
        print(f"📊 Проверка доступа к базе данных...")
        response = client.databases.retrieve(database_id=db_id)

        db_title = response.get("title", [{}])[0].get("text", {}).get("content", "Без названия")
        print(f"✅ Подключение успешно!")
        print(f"   База данных: {db_title}")

        # Получаем список сотрудников
        print(f"\n👥 Получение списка сотрудников...")
        query_response = client.databases.query(database_id=db_id)
        employees = query_response.get("results", [])

        print(f"✅ Найдено сотрудников: {len(employees)}")

        # Показываем первых 5 сотрудников
        if employees:
            print("\nПримеры сотрудников:")
            for i, emp in enumerate(employees[:5], 1):
                props = emp.get("properties", {})
                name = props.get("Имя", {}).get("title", [{}])[0].get("text", {}).get("content", "Неизвестно")
                streak = props.get("Заходит дней подряд", {}).get("number", 0)
                mc_name = props.get("minecraft name", {}).get("rich_text", [{}])
                mc_name = mc_name[0].get("text", {}).get("content", "-") if mc_name else "-"

                print(f"  {i}. {name}")
                print(f"     Streak: {streak} дней")
                print(f"     Minecraft: {mc_name}")

        return True

    except Exception as e:
        print(f"❌ Ошибка подключения к Notion: {e}")
        return False


def test_minecraft_connection():
    """Тест подключения к Minecraft серверу"""
    print("\n" + "=" * 60)
    print("Тест подключения к Minecraft серверу")
    print("=" * 60)

    host = os.getenv('MC_HOST', '213.152.43.224')
    port = int(os.getenv('MC_PORT', 25575))
    password = os.getenv('MC_PASSWORD')

    if not password:
        print("❌ MC_PASSWORD не установлен в .env файле")
        return False

    try:
        print(f"🔗 Подключение к {host}:{port}...")

        with MCRcon(host, password, port, timeout=10) as mcr:
            response = mcr.command("list")
            print(f"✅ Подключение успешно!")
            print(f"   Ответ сервера: {response}")

        return True

    except ConnectionRefusedError:
        print(f"❌ Не удалось подключиться к серверу")
        print(f"   Проверьте, что сервер запущен и доступен")
        return False
    except Exception as e:
        print(f"❌ Ошибка подключения: {e}")
        return False


def test_timezone():
    """Тест работы с часовым поясом"""
    print("\n" + "=" * 60)
    print("Тест работы с часовым поясом UTC+3")
    print("=" * 60)

    try:
        from datetime import datetime
        now = datetime.now(MOSCOW_TZ)
        print(f"✅ Текущее время (Москва, UTC+3): {now.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   Начало текущего дня: {now.replace(hour=0, minute=0, second=0).strftime('%Y-%m-%d %H:%M:%S')}")
        return True
    except Exception as e:
        print(f"❌ Ошибка работы с часовым поясом: {e}")
        return False


def main():
    """Главная функция"""
    print("\n" + "=" * 70)
    print("ТЕСТИРОВАНИЕ ПОДКЛЮЧЕНИЙ")
    print("=" * 70)

    results = {
        "Notion API": test_notion_connection(),
        "Minecraft Server": test_minecraft_connection(),
        "Timezone": test_timezone()
    }

    print("\n" + "=" * 70)
    print("РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ")
    print("=" * 70)

    all_passed = True
    for test_name, result in results.items():
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:.<50} {status}")
        if not result:
            all_passed = False

    print("=" * 70)

    if all_passed:
        print("\n✅ Все тесты пройдены! Система готова к работе.")
        return 0
    else:
        print("\n❌ Некоторые тесты не прошли. Проверьте конфигурацию.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
