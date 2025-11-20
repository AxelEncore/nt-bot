#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Утилита для получения ID базы данных Notion по её названию
Использовать перед настройкой системы
"""

import sys
from notion_client import Client

def get_database_id(api_key: str, database_name: str = "Сотрудники"):
    """
    Найти ID базы данных по названию

    Args:
        api_key: API ключ Notion
        database_name: Название базы данных

    Returns:
        ID базы данных или None
    """
    try:
        client = Client(auth=api_key)

        print(f"🔍 Поиск базы данных '{database_name}'...")
        print()

        # Поиск базы данных
        response = client.search(
            query=database_name,
            filter={"property": "object", "value": "database"}
        )

        results = response.get("results", [])

        if not results:
            print(f"❌ База данных '{database_name}' не найдена")
            return None

        print(f"✅ Найдено баз данных: {len(results)}")
        print()

        for i, db in enumerate(results, 1):
            db_id = db["id"]
            title_list = db.get("title", [])
            db_title = title_list[0].get("text", {}).get("content", "Без названия") if title_list else "Без названия"

            print(f"{i}. Название: {db_title}")
            print(f"   ID: {db_id}")
            print(f"   URL: https://notion.so/{db_id.replace('-', '')}")
            print()

        # Если найдена одна база - возвращаем её ID
        if len(results) == 1:
            return results[0]["id"]

        # Если несколько - спрашиваем пользователя
        if len(results) > 1:
            choice = input(f"Выберите номер базы данных (1-{len(results)}): ")
            try:
                index = int(choice) - 1
                if 0 <= index < len(results):
                    return results[index]["id"]
            except ValueError:
                pass

        return None

    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return None


def main():
    """Главная функция"""
    print("=" * 60)
    print("Утилита получения ID базы данных Notion")
    print("=" * 60)
    print()

    # Запрашиваем API ключ
    if len(sys.argv) > 1:
        api_key = sys.argv[1]
    else:
        api_key = input("Введите Notion API ключ: ").strip()

    if not api_key:
        print("❌ API ключ не может быть пустым")
        sys.exit(1)

    # Запрашиваем название базы данных
    db_name = input("Название базы данных [Сотрудники]: ").strip()
    if not db_name:
        db_name = "Сотрудники"

    # Получаем ID
    db_id = get_database_id(api_key, db_name)

    if db_id:
        print()
        print("=" * 60)
        print("✅ ID базы данных получен!")
        print("=" * 60)
        print()
        print("Добавьте эту строку в файл .env:")
        print()
        print(f"EMPLOYEES_DB_ID={db_id}")
        print()
    else:
        print()
        print("❌ Не удалось получить ID базы данных")
        sys.exit(1)


if __name__ == "__main__":
    main()
