#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Модуль отслеживания активности на Minecraft сервере
Интегрируется с базой данных Notion "Сотрудники"
"""

import os
import time
import logging
from datetime import datetime
from typing import Optional, List, Dict, Set
import pytz
from mcrcon import MCRcon
from notion_client import Client
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/minecraft_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Часовой пояс Москвы (UTC+3)
MOSCOW_TZ = pytz.timezone('Europe/Moscow')

# Константы для Minecraft
MC_HOST = os.getenv('MC_HOST', '213.152.43.224')
MC_PORT = int(os.getenv('MC_PORT', 25575))
MC_PASSWORD = os.getenv('MC_PASSWORD')
if not MC_PASSWORD:
    raise ValueError("MC_PASSWORD не установлен в переменных окружения")

# Константы для Notion
NOTION_API_KEY = os.getenv('NOTION_API_KEY')
if not NOTION_API_KEY:
    raise ValueError("NOTION_API_KEY не установлен в переменных окружения")
EMPLOYEES_DB_ID = os.getenv('EMPLOYEES_DB_ID')

# Интервал проверки (в секундах)
CHECK_INTERVAL = int(os.getenv('MC_CHECK_INTERVAL', 300))  # 5 минут по умолчанию

MAX_RETRIES = 3
RETRY_DELAY = 5


class MinecraftActivityTracker:
    """Класс для отслеживания активности на Minecraft сервере"""

    def __init__(self, mc_host: str, mc_port: int, mc_password: str,
                 notion_api_key: str, database_id: str):
        """
        Инициализация трекера

        Args:
            mc_host: IP адрес Minecraft сервера
            mc_port: RCON порт
            mc_password: RCON пароль
            notion_api_key: API ключ Notion
            database_id: ID базы данных "Сотрудники"
        """
        self.mc_host = mc_host
        self.mc_port = mc_port
        self.mc_password = mc_password
        self.notion_client = Client(auth=notion_api_key)
        self.database_id = database_id

        # Кеш для отслеживания игроков онлайн
        self.previous_online_players: Set[str] = set()

    def get_moscow_now(self) -> datetime:
        """Получить текущее время в часовом поясе Москвы"""
        return datetime.now(MOSCOW_TZ)

    def get_moscow_date(self, dt: datetime = None) -> datetime:
        """
        Получить дату в часовом поясе Москвы (начало дня 00:00)

        Args:
            dt: datetime объект (если None, используется текущее время)

        Returns:
            datetime объект с датой в московском времени
        """
        if dt is None:
            dt = self.get_moscow_now()
        elif dt.tzinfo is None:
            dt = MOSCOW_TZ.localize(dt)
        else:
            dt = dt.astimezone(MOSCOW_TZ)

        return dt.replace(hour=0, minute=0, second=0, microsecond=0)

    def get_online_players(self) -> List[str]:
        """
        Получить список онлайн игроков с Minecraft сервера через RCON

        Returns:
            Список никнеймов игроков онлайн
        """
        retries = 0
        while retries < MAX_RETRIES:
            try:
                with MCRcon(self.mc_host, self.mc_password, self.mc_port, timeout=10) as mcr:
                    response = mcr.command("list")
                    logger.debug(f"RCON ответ: {response}")

                    # Парсим ответ формата:
                    # "There are 3 of a max of 20 players online: Player1, Player2, Player3"
                    # или
                    # "There are 0 of a max of 20 players online:"

                    if ":" not in response:
                        logger.warning(f"Неожиданный формат ответа от сервера: {response}")
                        return []

                    players_part = response.split(":", 1)[1].strip()

                    if not players_part:
                        return []

                    # Разбиваем по запятым и очищаем от пробелов
                    players = [p.strip() for p in players_part.split(",") if p.strip()]
                    return players

            except ConnectionRefusedError:
                logger.error(f"Не удалось подключиться к серверу {self.mc_host}:{self.mc_port}")
                retries += 1
                if retries < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * retries)
            except Exception as e:
                retries += 1
                logger.error(f"Ошибка получения списка игроков (попытка {retries}/{MAX_RETRIES}): {e}")
                if retries < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * retries)
                else:
                    raise

        return []

    def get_employees_with_minecraft(self) -> Dict[str, Dict]:
        """
        Получить сотрудников с привязанными Minecraft никнеймами

        Returns:
            Словарь {minecraft_name: employee_data}
        """
        try:
            logger.info("Получение сотрудников с Minecraft никнеймами...")
            results = {}
            has_more = True
            start_cursor = None

            while has_more:
                response = self.notion_client.databases.query(
                    database_id=self.database_id,
                    start_cursor=start_cursor
                )

                for page in response.get('results', []):
                    properties = page.get('properties', {})

                    # Получаем Minecraft никнейм
                    mc_name_prop = properties.get('minecraft name', {})
                    if mc_name_prop.get('type') == 'rich_text':
                        mc_name_list = mc_name_prop.get('rich_text', [])
                        if mc_name_list:
                            mc_name = mc_name_list[0].get('text', {}).get('content', '').strip()
                            if mc_name:
                                results[mc_name] = page

                has_more = response.get('has_more', False)
                start_cursor = response.get('next_cursor')

            logger.info(f"Найдено {len(results)} сотрудников с Minecraft никнеймами")
            return results

        except Exception as e:
            logger.error(f"Ошибка получения сотрудников: {e}")
            return {}

    def parse_notion_date(self, date_prop: dict) -> Optional[datetime]:
        """
        Парсинг даты из Notion

        Args:
            date_prop: Свойство даты из Notion

        Returns:
            datetime объект или None
        """
        if not date_prop or date_prop.get('type') != 'date':
            return None

        date_value = date_prop.get('date')
        if not date_value or not date_value.get('start'):
            return None

        try:
            date_str = date_value['start']
            if 'T' not in date_str:
                date_str += 'T00:00:00'

            dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            return dt.astimezone(MOSCOW_TZ)
        except (ValueError, AttributeError) as e:
            logger.error(f"Ошибка парсинга даты {date_value}: {e}")
            return None

    def calculate_mc_streak(self, last_server_visit: Optional[datetime], current_streak: int) -> tuple[int, datetime]:
        """
        Рассчитать streak для Minecraft активности

        Args:
            last_server_visit: Дата последнего захода на сервер
            current_streak: Текущее значение streak

        Returns:
            Tuple (новый streak, дата обновления)
        """
        today = self.get_moscow_date()

        if last_server_visit is None:
            logger.info("Первый заход на сервер")
            return 1, today

        last_visit_date = self.get_moscow_date(last_server_visit)
        days_diff = (today - last_visit_date).days

        logger.debug(f"Дней с последнего захода на сервер: {days_diff}")

        if days_diff == 0:
            # Заход в тот же день
            logger.info(f"Заход на сервер в тот же день. Streak: {current_streak}")
            return current_streak, today
        elif days_diff == 1:
            # Заход на следующий день
            new_streak = current_streak + 1
            logger.info(f"Заход на сервер на следующий день. Streak: {current_streak} -> {new_streak}")
            return new_streak, today
        else:
            # Пропущен день(и)
            logger.info(f"Пропущено дней на сервере: {days_diff}. Streak сброшен до 1")
            return 1, today

    def update_minecraft_activity(self, player_name: str, employee_page: Dict) -> bool:
        """
        Обновить активность на Minecraft сервере для сотрудника

        Args:
            player_name: Никнейм игрока в Minecraft
            employee_page: Страница сотрудника в Notion

        Returns:
            True если обновление успешно
        """
        try:
            properties = employee_page.get('properties', {})
            employee_name = properties.get('Имя', {}).get('title', [{}])[0].get('text', {}).get('content', 'Неизвестно')

            # Получаем текущие значения
            last_server_visit_prop = properties.get('Заходил на сервер', {})
            mc_streak_prop = properties.get('Дней на сервере', {})

            last_server_visit = self.parse_notion_date(last_server_visit_prop)
            current_mc_streak = mc_streak_prop.get('number', 0) if mc_streak_prop else 0

            # Проверяем, нужно ли обновлять (не обновляем в тот же день повторно)
            today = self.get_moscow_date()
            if last_server_visit:
                last_visit_date = self.get_moscow_date(last_server_visit)
                if last_visit_date == today:
                    logger.info(f"  {employee_name} ({player_name}) уже отмечен на сервере сегодня")
                    return False

            # Рассчитываем новый streak
            new_mc_streak, update_date = self.calculate_mc_streak(last_server_visit, current_mc_streak)

            # Обновляем данные
            update_data = {
                'Заходил на сервер': {
                    'date': {
                        'start': update_date.date().isoformat()
                    }
                },
                'Дней на сервере': {
                    'number': new_mc_streak
                }
            }

            self.notion_client.pages.update(
                page_id=employee_page['id'],
                properties=update_data
            )

            logger.info(f"✅ Обновлена активность на сервере для {employee_name} ({player_name}): streak={new_mc_streak}")
            return True

        except Exception as e:
            logger.error(f"Ошибка обновления Minecraft активности: {e}")
            return False

    def check_and_update_minecraft_activity(self):
        """
        Основной метод: проверка и обновление активности на Minecraft сервере
        """
        try:
            logger.info("=" * 60)
            logger.info("Проверка активности на Minecraft сервере")
            logger.info("=" * 60)

            # Получаем список игроков онлайн
            online_players = self.get_online_players()
            logger.info(f"Игроков онлайн: {len(online_players)}")

            if online_players:
                logger.info(f"Список: {', '.join(online_players)}")

            # Получаем сотрудников с Minecraft никнеймами
            employees_map = self.get_employees_with_minecraft()

            if not employees_map:
                logger.warning("Нет сотрудников с привязанными Minecraft никнеймами")
                return

            # Обновляем активность для игроков онлайн
            updated_count = 0

            for player_name in online_players:
                if player_name in employees_map:
                    logger.info(f"\nОбработка игрока: {player_name}")
                    if self.update_minecraft_activity(player_name, employees_map[player_name]):
                        updated_count += 1
                else:
                    logger.debug(f"Игрок {player_name} не найден в базе сотрудников")

            # Обновляем кеш онлайн игроков
            self.previous_online_players = set(online_players)

            logger.info("=" * 60)
            logger.info(f"Проверка завершена. Обновлено записей: {updated_count}")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(f"Критическая ошибка в check_and_update_minecraft_activity: {e}")
            raise


def main():
    """Основная функция"""
    logger.info("Запуск Minecraft Activity Tracker")

    # Проверяем наличие необходимых переменных
    if not EMPLOYEES_DB_ID:
        logger.error("EMPLOYEES_DB_ID не установлен!")
        return

    # Создаем экземпляр трекера
    tracker = MinecraftActivityTracker(
        MC_HOST, MC_PORT, MC_PASSWORD,
        NOTION_API_KEY, EMPLOYEES_DB_ID
    )

    # Основной цикл
    while True:
        try:
            tracker.check_and_update_minecraft_activity()
            logger.info(f"Следующая проверка через {CHECK_INTERVAL} секунд ({CHECK_INTERVAL // 60} минут)")
            time.sleep(CHECK_INTERVAL)

        except KeyboardInterrupt:
            logger.info("Получен сигнал остановки. Завершение работы...")
            break
        except Exception as e:
            logger.error(f"Необработанная ошибка: {e}")
            logger.info(f"Повторная попытка через {RETRY_DELAY} секунд...")
            time.sleep(RETRY_DELAY)


if __name__ == "__main__":
    main()
