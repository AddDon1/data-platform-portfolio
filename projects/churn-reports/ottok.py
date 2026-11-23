"""
Анализ эффективности маркетинговых кампаний (Push/Email).

⚠️ Дисклеймер: Это демонстрационная версия скрипта на синтетических данных.
Оригинальный код находится под NDA. Реальные ID кампаний, endpoints 
и структуры БД заменены на обезличенные. Логика пайплайна сохранена.
"""

import csv
import json
import logging
import os
import random
import shutil
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

# Настройка логирования
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)
log_filename = LOGS_DIR / f"campaign_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(log_filename, encoding='utf-8'), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Глобальные множества для хранения клиентов
EXCLUDE_LIST = set()
PUSH_TARGET_CLIENTS = set()
MAIL_TARGET_CLIENTS = set()


def clear_target_control_folders():
    """Очищает содержимое папок target_group и control_group перед новым запуском."""
    folders_to_clear = ['push/target_group', 'push/control_group', 'mail/target_group', 'mail/control_group']
    for folder in folders_to_clear:
        folder_path = Path(folder)
        if folder_path.exists() and folder_path.is_dir():
            for item in folder_path.iterdir():
                if item.is_dir():
                    shutil.rmtree(item)
                else:
                    item.unlink()
            logger.info(f"Содержимое папки {folder} успешно удалено.")
        else:
            folder_path.mkdir(parents=True, exist_ok=True)


def generate_mock_clients(count: int) -> set:
    """Генерирует фейковые UUID клиентов для демонстрации."""
    return {str(uuid.uuid4()).upper() for _ in range(count)}


def get_token():
    """
    Получает токен авторизации (демонстрационная заглушка).
    В реальности здесь был бы requests.post к сервису авторизации.
    """
    logger.info("Получение токена авторизации (demo mode)...")
    return "demo_access_token_12345"


def get_target_group_clients(token):
    """Получает списки клиентов для Push и Mail кампаний."""
    try:
        # Генерируем по 50 000 клиентов для каждой кампании
        push_clients = generate_mock_clients(50000)
        mail_clients = generate_mock_clients(50000)
        
        PUSH_TARGET_CLIENTS.update(push_clients)
        MAIL_TARGET_CLIENTS.update(mail_clients)
        
        logger.info(f"Сгенерировано {len(PUSH_TARGET_CLIENTS)} клиентов для Push и {len(MAIL_TARGET_CLIENTS)} для Mail.")
        
        # Добавляем всех клиентов в исключающий список
        all_target_clients = PUSH_TARGET_CLIENTS.union(MAIL_TARGET_CLIENTS)
        EXCLUDE_LIST.update(all_target_clients)
        logger.info(f"В исключающий список добавлено {len(EXCLUDE_LIST)} клиентов.")
        
    except Exception as e:
        logger.error(f"Ошибка при получении клиентов: {str(e)}")
        raise


def get_dates_of_accrued_bonuses(clients, date_end):
    """
    Получает даты начисления бонусов для клиентов (демонстрация).
    """
    logger.info(f"Запрос к OLAP кубу для {len(clients)} клиентов на дату {date_end} (demo mode)...")
    
    # Для демонстрации берем случайных 30% клиентов, которым начислили бонусы
    sampled_clients = random.sample(list(clients), k=int(len(clients) * 0.3))
    
    data = []
    for client in sampled_clients:
        # Генерируем случайную дату начисления
        acc_date = datetime.strptime(date_end, "%Y%m%d") + timedelta(days=random.randint(-5, 0))
        data.append({'person_uid': client, 'date_acc': acc_date.strftime("%Y%m%d")})
        
    return pd.DataFrame(data)


def get_transaction_data(clients_df, date_end):
    """
    Получает данные о транзакциях клиентов из ClickHouse (демонстрация).
    """
    logger.info(f"Запрос к ClickHouse для {len(clients_df)} клиентов (demo mode)...")
    
    data = []
    for _, row in clients_df.iterrows():
        data.append({
            'person_uid': row['person_uid'],
            'date_acc': row['date_acc'],
            'sum_next_7_days': random.randint(1000, 15000),
            'bp_next_7_days': random.randint(0, 500),
            'ba_next_7_days': random.randint(0, 500),
            'ch_cnt_next_7_days': random.randint(1, 10),
            'sum_next_30_days': random.randint(5000, 50000),
            'bp_next_30_days': random.randint(0, 2000),
            'ba_next_30_days': random.randint(0, 2000),
            'ch_cnt_next_30_days': random.randint(5, 40)
        })
        
    return pd.DataFrame(data)


def get_control_group_data(date_end, limit):
    """
    Формирует контрольную группу из клиентов, не участвовавших в акции (демонстрация).
    """
    logger.info(f"Формирование контрольной группы (лимит: {limit}) (demo mode)...")
    
    # Генерируем уникальные UUID, которых нет в исключающем списке
    control_clients = set()
    while len(control_clients) < limit:
        new_uuid = str(uuid.uuid4()).upper()
        if new_uuid not in EXCLUDE_LIST:
            control_clients.add(new_uuid)
            
    data = []
    for client in control_clients:
        data.append({
            'person_uid': client,
            'close_date': date_end,
            'sum_30_days': random.randint(0, 30000),
            'sum_90_days': random.randint(30000, 100000),
            'sum_next_7_days': random.randint(1000, 10000),
            'bp_next_7_days': random.randint(0, 300),
            'ba_next_7_days': random.randint(0, 300),
            'ch_cnt_next_7_days': random.randint(1, 8),
            'sum_next_30_days': random.randint(3000, 30000),
            'bp_next_30_days': random.randint(0, 1000),
            'ba_next_30_days': random.randint(0, 1000),
            'ch_cnt_next_30_days': random.randint(3, 30)
        })
        
    return pd.DataFrame(data)


def process_campaign(folder, date_end_list):
    """Обрабатывает кампанию для указанного списка дат."""
    try:
        logger.info(f"\nНачало обработки кампании: {folder.upper()}")
        
        clients = PUSH_TARGET_CLIENTS if folder == 'push' else MAIL_TARGET_CLIENTS
        clients_list = list(clients)

        for date_end in date_end_list:
            logger.info(f"Обработка даты: {date_end}")

            # 1. Получаем клиентов с бонусами
            clients_with_dates = get_dates_of_accrued_bonuses(clients_list, date_end)
            
            if not clients_with_dates.empty:
                # 2. Получаем транзакции
                target_df = get_transaction_data(clients_with_dates, date_end)
                
                # Сохраняем целевую группу
                Path(f"{folder}/target_group").mkdir(parents=True, exist_ok=True)
                target_file = f'{folder}/target_group/{folder}_target_{date_end}.csv'
                target_df.to_csv(target_file, sep=';', encoding='utf-8', index=False)

                # 3. Формируем контрольную группу (обычно 1/8 от размера целевой)
                limit = max(1, len(clients_with_dates) // 8)
                control_df = get_control_group_data(date_end, limit)
                
                # Сохраняем контрольную группу
                Path(f"{folder}/control_group").mkdir(parents=True, exist_ok=True)
                control_file = f'{folder}/control_group/{folder}_control_{date_end}.csv'
                control_df.to_csv(control_file, sep=';', encoding='utf-8', index=False)

    except Exception as e:
        logger.error(f"Ошибка при обработке кампании {folder}: {str(e)}")
        raise


def concat_csv_files(folder):
    """Объединяет все CSV-файлы из папок target и control в единые файлы."""
    for group_type in ['target_group', 'control_group']:
        path = f'{folder}/{group_type}'
        files = list(Path(path).glob("*.csv"))
        
        if files:
            df_list = [pd.read_csv(f, sep=';') for f in files]
            result_df = pd.concat(df_list, ignore_index=True)
            
            out_name = f'{folder}_{group_type}.csv'
            result_df.to_csv(out_name, index=False, sep=';', encoding='utf-8')
            logger.info(f"Объединено {len(files)} файлов в {out_name}")


def main():
    """Основная функция."""
    try:
        logger.info("="*60)
        logger.info("НАЧАЛО ОБРАБОТКИ СКРИПТА АНАЛИЗА КАМПАНИЙ")
        logger.info("="*60)

        clear_target_control_folders()
        token = get_token()
        get_target_group_clients(token)

        # Анализ за 3 дня (для демо-версии, чтобы не генерировать тонну файлов)
        date_end_list = ['20260601', '20260602', '20260603']

        process_campaign('push', date_end_list)
        process_campaign('mail', date_end_list)

        concat_csv_files('push')
        concat_csv_files('mail')
        
        logger.info("ОБРАБОТКА ЗАВЕРШЕНА УСПЕШНО")
        
    except Exception as e:
        logger.error(f"КРИТИЧЕСКАЯ ОШИБКА: {str(e)}")
        raise

if __name__ == "__main__":
    main()
