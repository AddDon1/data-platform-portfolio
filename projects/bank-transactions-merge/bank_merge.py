"""Скрипт для сверки чеков с витриной данных (демо-версия).

⚠️ Дисклеймер: Это демонстрационная версия скрипта на синтетических данных.
Оригинальный код находится под NDA. Реальные названия магазинов 
заменены на обезличенные (Format_A, Format_B, Format_C).
"""
import os
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from loguru import logger

# Обезличенный словарь для нормализации 40+ вариаций названий в 3 базовых формата.
FORMAT_DICT = {
    'STORE_NAME_VARIANT_1': 'Format_A',
    'STORE_NAME_VARIANT_2': 'Format_A',
    'STORE_NAME_VARIANT_3': 'Format_A',
    'STORE_NAME_VARIANT_4': 'Format_B',
    'STORE_NAME_VARIANT_5': 'Format_B',
    'STORE_NAME_VARIANT_6': 'Format_B',
    'STORE_NAME_VARIANT_7': 'Format_C',
    'STORE_NAME_VARIANT_8': 'Format_C',
    'STORE_NAME_VARIANT_9': 'Format_C',
}

DATA_DIR = Path('data-platform-portfolio/projects/bank-transactions-merge/data')


def refresh_format(format_name: str) -> str:
    """Возвращает обновленный формат магазина по словарю."""
    if pd.isna(format_name):
        return 'Unknown_Format'
    return FORMAT_DICT.get(str(format_name).upper(), 'Unknown_Format')


def generate_mock_data(rows: int = 200):
    """Генерирует синтетические данные для демонстрации работы скрипта."""
    logger.info("Генерация синтетических данных...")
    DATA_DIR.mkdir(exist_ok=True)
    
    base_date = datetime(2026, 6, 1, 10, 0, 0)
    checks_data = []
    vitrina_data = []

    for _ in range(rows):
        # Генерируем общий RRN и сумму для обоих датасетов (они должны совпадать для мерджа)
        rrn = random.randint(10000000, 99999999)
        amount = random.randint(500, 5000)
        format_key = random.choice(list(FORMAT_DICT.keys()))
        
        # Время чека
        check_time = base_date + timedelta(days=random.randint(0, 30), minutes=random.randint(0, 5000))
        
        # Время в банке (отклонение от -2 часов до +2 часов)
        bank_time = check_time + timedelta(minutes=random.randint(-120, 120))
        
        # Добавляем данные в "витрину" (банк)
        vitrina_data.append({
            'RRN': rrn,
            'MRC_NAME': format_key,
            'SUMMA_RUR': amount,
            'OP_DATE': bank_time.strftime('%d.%m.%Y %H:%M:%S')
        })
        
        # Добавляем данные в "чеки" (внутренняя БД)
        checks_data.append({
            'RRN': rrn,
            'format_name': FORMAT_DICT[format_key],
            'payed_money_bank': amount,
            'close_date': check_time.strftime('%Y-%m-%d %H:%M:%S')
        })

    # Сохраняем в файлы
    pd.DataFrame(vitrina_data).to_excel(DATA_DIR / 'vitrina_demo.xlsx', index=False)
    pd.DataFrame(checks_data).to_csv(DATA_DIR / 'checks_demo.csv', sep=';', index=False)
    logger.info(f"Данные успешно сгенерированы в папке {DATA_DIR}/ ({rows} строк).")


def load_vitrina_data(file_path: str) -> pd.DataFrame:
    """Загружает данные витрины из Excel-файла."""
    df = pd.read_excel(file_path, sheet_name='Sheet1')
    
    # Нормализация формата
    df['MRC_NAME'] = df['MRC_NAME'].astype('str').apply(refresh_format)
    
    df = df.rename(columns={
        'MRC_NAME': 'format_name',
        'SUMMA_RUR': 'payed_money_bank',
        'OP_DATE': 'close_date',
    })
    
    df['RRN'] = df['RRN'].astype('int64')
    return df


def load_checks_data(file_path: str) -> pd.DataFrame:
    """Загружает данные чеков из CSV-файла."""
    df = pd.read_csv(file_path, sep=';')
    df['close_date'] = pd.to_datetime(df['close_date'])
    return df


def merge_data(
    checks_df: pd.DataFrame,
    vitrina_df: pd.DataFrame,
    on_columns: list,
) -> pd.DataFrame:
    """Выполняет слияние чеков и витрины по указанным колонкам."""
    merged = pd.merge(checks_df, vitrina_df, on=on_columns)
    
    # Вычисление разницы во времени в минутах
    merged['diff_date'] = merged['close_date_x'] - merged['close_date_y']
    merged['diff_date'] = merged['diff_date'].apply(
        lambda x: abs(x.total_seconds() / 60),
    )
    
    # Сортировка и удаление дублей по RRN_x (так как RRN есть в обоих датафреймах)
    merged = merged.sort_values(by='diff_date')
    merged = merged.drop_duplicates(subset=['RRN_x'])
    
    # Опционально: переименовываем обратно для красоты
    merged = merged.rename(columns={'RRN_x': 'RRN'}).drop(columns=['RRN_y'], errors='ignore')
    
    return merged


def main():
    """Основная функция для выполнения сверки данных."""
    vitrina_path = DATA_DIR / 'vitrina_demo.xlsx'
    checks_path = DATA_DIR / 'checks_demo.csv'
    
    # Проверяем наличие файлов, если нет — генерируем
    if not vitrina_path.exists() or not checks_path.exists():
        generate_mock_data()
    else:
        logger.info("Демо-данные уже существуют, используем их.")

    try:
        vitrina_df = load_vitrina_data(vitrina_path)
        checks_df = load_checks_data(checks_path)
    except Exception as e:
        logger.error(f"Ошибка при чтении файлов: {e}")
        return

    logger.info(f"Загружено чеков: {len(checks_df)}, строк витрины: {len(vitrina_df)}")

    # Приводим даты к единому формату
    vitrina_df['close_date'] = pd.to_datetime(
        vitrina_df['close_date'], dayfirst=True,
    )

    merged_df = merge_data(
        checks_df,
        vitrina_df,
        on_columns=['format_name', 'payed_money_bank'],
    )

    logger.info(f"Успешно сопоставлено (уникальных RRN): {len(merged_df)}")
    logger.info(f"Пример результата:\n{merged_df[['RRN', 'format_name', 'diff_date']].head()}")

    # Сохраняем результат
    merged_df.to_csv(
        DATA_DIR / 'sverka_result.csv',
        sep=';',
        encoding='utf-8',
        index=False,
    )
    logger.info(f"Результат сохранен в {DATA_DIR}/sverka_result.csv")


if __name__ == '__main__':
    main()