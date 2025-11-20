#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Система отслеживания активности сотрудников в Notion
Автоматически обновляет streak (дни подряд) на основе активности пользователей
"""

import os
import time
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import pytz
from notion_client import Client
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/notion_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Часовой пояс Москвы (UTC+3)
MOSCOW_TZ = pytz.timezone('Europe/Moscow')

# Константы
NOTION_API_KEY = os.getenv('NOTION_API_KEY')
if not NOTION_API_KEY:
    raise ValueError("NOTION_API_KEY не установлен в переменных окружения")
EMPLOYEES_DB_ID = os.getenv('EMPLOYEES_DB_ID')  # ID базы данных "Сотрудники"
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL', 900))  # 15 минут по умолчанию
MAX_RETRIES = 3
RETRY_DELAY = 5  # секунд


class NotionActivityTracker:
    """Класс для отслеживания активности сотрудников в Notion"""

    def __init__(self, api_key: str, database_id: str):
        """
        Инициализация трекера

        Args:
            api_key: API ключ Notion
            database_id: ID базы данных "Сотрудники"
        """
        self.client = Client(auth=api_key)
        self.database_id = database_id
        self.last_check_cache = {}  # Кеш последних проверок для каждого пользователя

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

        # Возвращаем начало дня (00:00)
        return dt.replace(hour=0, minute=0, second=0, microsecond=0)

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
            # Notion возвращает даты в формате ISO 8601
            date_str = date_value['start']
            # Если это только дата без времени
            if 'T' not in date_str:
                date_str += 'T00:00:00'

            dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
            return dt.astimezone(MOSCOW_TZ)
        except (ValueError, AttributeError) as e:
            logger.error(f"Ошибка парсинга даты {date_value}: {e}")
            return None

    def get_employees(self) -> List[Dict]:
        """
        Получить список всех сотрудников из базы данных

        Returns:
            Список словарей с информацией о сотрудниках
        """
        retries = 0
        while retries < MAX_RETRIES:
            try:
                logger.info("Получение списка сотрудников...")
                results = []
                has_more = True
                start_cursor = None

                while has_more:
                    response = self.client.databases.query(
                        database_id=self.database_id,
                        start_cursor=start_cursor
                    )
                    results.extend(response.get('results', []))
                    has_more = response.get('has_more', False)
                    start_cursor = response.get('next_cursor')

                logger.info(f"Получено {len(results)} сотрудников")
                return results

            except Exception as e:
                retries += 1
                logger.error(f"Ошибка получения сотрудников (попытка {retries}/{MAX_RETRIES}): {e}")
                if retries < MAX_RETRIES:
                    time.sleep(RETRY_DELAY * retries)
                else:
                    raise

        return []

    def get_employee_tasks(self, employee_page_id: str) -> List[Dict]:
        """
        Получить задачи сотрудника через свойство "Все задачи" (Relation)

        Args:
            employee_page_id: ID страницы сотрудника

        Returns:
            Список задач сотрудника
        """
        try:
            # Получаем страницу сотрудника
            page = self.client.pages.retrieve(page_id=employee_page_id)
            properties = page.get('properties', {})

            # Получаем связанные задачи
            tasks_relation = properties.get('Все задачи', {})
            if tasks_relation.get('type') != 'relation':
                return []

            task_ids = [rel['id'] for rel in tasks_relation.get('relation', [])]

            # Получаем полную информацию о задачах
            tasks = []
            for task_id in task_ids:
                try:
                    task = self.client.pages.retrieve(page_id=task_id)
                    tasks.append(task)
                except Exception as e:
                    logger.warning(f"Не удалось получить задачу {task_id}: {e}")
                    continue

            return tasks

        except Exception as e:
            logger.error(f"Ошибка получения задач сотрудника {employee_page_id}: {e}")
            return []

    def get_latest_activity(self, employee_page: Dict) -> Optional[datetime]:
        """
        Определить последнюю активность сотрудника
        Проверяет:
        1. Last edited time страницы сотрудника
        2. Last edited time связанных задач (если редактировал сам сотрудник)

        Args:
            employee_page: Страница сотрудника из Notion

        Returns:
            datetime последней активности или None
        """
        try:
            latest_activity = None

            # 1. Проверяем last_edited_time самой страницы сотрудника
            page_edited = employee_page.get('last_edited_time')
            if page_edited:
                page_edited_dt = datetime.fromisoformat(page_edited.replace('Z', '+00:00'))
                page_edited_dt = page_edited_dt.astimezone(MOSCOW_TZ)
                latest_activity = page_edited_dt

            # 2. Получаем ID пользователя Notion из свойства "Person"
            properties = employee_page.get('properties', {})
            person_prop = properties.get('Person', {})

            if person_prop.get('type') != 'people' or not person_prop.get('people'):
                logger.debug(f"У сотрудника {employee_page['id']} нет связанного профиля Person")
                return latest_activity

            notion_user_id = person_prop['people'][0]['id']

            # 3. Проверяем активность в связанных задачах
            tasks = self.get_employee_tasks(employee_page['id'])

            for task in tasks:
                # Проверяем, был ли этот сотрудник последним редактором
                last_editor = task.get('last_edited_by', {})
                if last_editor.get('id') == notion_user_id:
                    task_edited = task.get('last_edited_time')
                    if task_edited:
                        task_edited_dt = datetime.fromisoformat(task_edited.replace('Z', '+00:00'))
                        task_edited_dt = task_edited_dt.astimezone(MOSCOW_TZ)

                        if latest_activity is None or task_edited_dt > latest_activity:
                            latest_activity = task_edited_dt

            return latest_activity

        except Exception as e:
            logger.error(f"Ошибка определения последней активности: {e}")
            return None

    def calculate_streak(self, last_login: Optional[datetime], current_streak: int) -> tuple[int, datetime]:
        """
        Рассчитать streak (дни подряд) с учетом часового пояса UTC+3

        Args:
            last_login: Дата последнего захода
            current_streak: Текущее значение streak

        Returns:
            Tuple (новый streak, дата обновления)
        """
        now = self.get_moscow_now()
        today = self.get_moscow_date()

        # Если последнего захода нет, это первый заход
        if last_login is None:
            logger.info("Первый заход пользователя")
            return 1, today

        # Преобразуем last_login в московское время и получаем дату
        last_login_date = self.get_moscow_date(last_login)

        # Вычисляем разницу в днях
        days_diff = (today - last_login_date).days

        logger.debug(f"Дней с последнего захода: {days_diff}")
        logger.debug(f"Последний заход: {last_login_date}, Сегодня: {today}")

        if days_diff == 0:
            # Заход в тот же день - не меняем streak
            logger.info(f"Заход в тот же день. Streak остается: {current_streak}")
            return current_streak, today
        elif days_diff == 1:
            # Заход на следующий день - увеличиваем streak
            new_streak = current_streak + 1
            logger.info(f"Заход на следующий день. Streak увеличен: {current_streak} -> {new_streak}")
            return new_streak, today
        else:
            # Пропущен день(и) - сбрасываем streak
            logger.info(f"Пропущено дней: {days_diff}. Streak сброшен до 1")
            return 1, today

    def update_employee_activity(self, employee_page: Dict, activity_time: datetime) -> bool:
        """
        Обновить активность сотрудника в базе данных

        Args:
            employee_page: Страница сотрудника
            activity_time: Время активности

        Returns:
            True если обновление успешно, False иначе
        """
        try:
            properties = employee_page.get('properties', {})

            # Получаем текущие значения
            last_login_prop = properties.get('Последний раз заходил', {})
            current_streak_prop = properties.get('Заходит дней подряд', {})

            last_login = self.parse_notion_date(last_login_prop)
            current_streak = current_streak_prop.get('number', 0) if current_streak_prop else 0

            # Рассчитываем новый streak
            new_streak, update_date = self.calculate_streak(last_login, current_streak)

            # Подготавливаем обновление
            update_data = {
                'Последний раз заходил': {
                    'date': {
                        'start': update_date.date().isoformat()
                    }
                },
                'Заходит дней подряд': {
                    'number': new_streak
                }
            }

            # Обновляем страницу
            self.client.pages.update(
                page_id=employee_page['id'],
                properties=update_data
            )

            employee_name = properties.get('Имя', {}).get('title', [{}])[0].get('text', {}).get('content', 'Неизвестно')
            logger.info(f"✅ Обновлена активность для {employee_name}: streak={new_streak}, дата={update_date.date()}")

            return True

        except Exception as e:
            logger.error(f"Ошибка обновления активности сотрудника: {e}")
            return False

    def check_and_update_activity(self):
        """
        Основной метод: проверка и обновление активности всех сотрудников
        """
        try:
            logger.info("=" * 60)
            logger.info("Начало проверки активности сотрудников")
            logger.info("=" * 60)

            employees = self.get_employees()

            if not employees:
                logger.warning("Нет сотрудников для проверки")
                return

            updated_count = 0

            for employee in employees:
                try:
                    properties = employee.get('properties', {})
                    employee_name = properties.get('Имя', {}).get('title', [{}])[0].get('text', {}).get('content', 'Неизвестно')

                    logger.info(f"\nПроверка сотрудника: {employee_name}")

                    # Получаем последнюю активность
                    latest_activity = self.get_latest_activity(employee)

                    if latest_activity is None:
                        logger.info(f"  Активность не обнаружена для {employee_name}")
                        continue

                    logger.info(f"  Последняя активность: {latest_activity}")

                    # Получаем дату последнего учтенного захода
                    last_login_prop = properties.get('Последний раз заходил', {})
                    last_login = self.parse_notion_date(last_login_prop)

                    # Проверяем, нужно ли обновлять
                    # Обновляем, если:
                    # 1. Нет записи о последнем заходе
                    # 2. Активность была после последнего учтенного захода
                    should_update = False

                    if last_login is None:
                        logger.info(f"  Первая запись активности для {employee_name}")
                        should_update = True
                    else:
                        # Сравниваем даты (без времени)
                        latest_activity_date = self.get_moscow_date(latest_activity)
                        last_login_date = self.get_moscow_date(last_login)

                        if latest_activity_date > last_login_date:
                            logger.info(f"  Обнаружена новая активность (последний учет: {last_login_date.date()})")
                            should_update = True
                        else:
                            logger.info(f"  Активность уже учтена")

                    if should_update:
                        if self.update_employee_activity(employee, latest_activity):
                            updated_count += 1

                    # Небольшая пауза между запросами для соблюдения rate limits
                    time.sleep(0.5)

                except Exception as e:
                    logger.error(f"Ошибка обработки сотрудника: {e}")
                    continue

            logger.info("=" * 60)
            logger.info(f"Проверка завершена. Обновлено записей: {updated_count}")
            logger.info("=" * 60)

        except Exception as e:
            logger.error(f"Критическая ошибка в check_and_update_activity: {e}")
            raise


def main():
    """Основная функция"""
    logger.info("Запуск Notion Activity Tracker")

    # Проверяем наличие необходимых переменных
    if not EMPLOYEES_DB_ID:
        logger.error("EMPLOYEES_DB_ID не установлен! Укажите ID базы данных в .env файле")
        return

    # Создаем экземпляр трекера
    tracker = NotionActivityTracker(NOTION_API_KEY, EMPLOYEES_DB_ID)

    # Основной цикл
    while True:
        try:
            tracker.check_and_update_activity()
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
