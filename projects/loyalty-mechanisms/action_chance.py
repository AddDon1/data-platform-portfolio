"""
Action Chance - Логика начисления купонов для маркетинговой акции.

⚠️ Дисклеймер: Это демонстрационная версия. Оригинальный код под NDA.
Все данные сгенерированы искусственно. Реальные названия магазинов, 
ID акций и endpoints заменены на обезличенные.
"""

import os
import json
import logging
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

# Настройка логирования
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)
log_filename = LOGS_DIR / f"action_chance_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(log_filename, encoding='utf-8'), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Константы акции (демонстрационные)
ACTION_NAME = "Demo_Promo_2026"
MIN_SUM_FOR_COUPON = 800
MIN_PURCHASES_PER_WEEK = 3

INPUT_DIR = Path("input_files")
REPORTS_DIR = Path("reports")


def setup_directories():
    """Создание необходимых папок для работы скрипта."""
    for directory in [INPUT_DIR, REPORTS_DIR, LOGS_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
    logger.info("Директории для работы настроены.")


def generate_mock_data():
    """Генерирует синтетические данные для демонстрации."""
    logger.info("Генерация синтетических данных...")
    
    # 1. Генерируем зарегистрированные карты
    cards = [f"4000{random.randint(100000000000, 999999999999)}" for _ in range(100)]
    pd.DataFrame(cards, columns=["card_number"]).to_csv(INPUT_DIR / "registered_cards.csv", index=False)
    
    # 2. Генерируем информацию о клиентах
    participants = []
    for card in cards:
        participants.append({
            "card_number": card,
            "phone": f"79{random.randint(100000000, 999999999)}",
            "name": f"Client_{random.randint(1, 1000)}"
        })
    df_participants = pd.DataFrame(participants)
    df_participants.to_csv(INPUT_DIR / "participants.csv", index=False)
    
    # 3. Генерируем покупки (случайные чеки)
    purchases = []
    base_date = datetime(2026, 6, 11)
    for _ in range(500):
        card = random.choice(cards)
        # 80% чеков проходят по сумме
        amount = random.randint(500, 2500) if random.random() > 0.2 else random.randint(100, 799)
        store_type = random.choice(["Freshmarket", "Franchise", "Online"])
        
        purchases.append({
            "card_number": card,
            "store_type": store_type,
            "check_no": f"CHK_{random.randint(10000, 99999)}",
            "date": (base_date + timedelta(days=random.randint(0, 27), hours=random.randint(0, 23))).strftime("%Y-%m-%d %H:%M:%S"),
            "sum": amount
        })
    
    df_purchases = pd.DataFrame(purchases)
    df_purchases.to_csv(INPUT_DIR / "raw_purchases.csv", index=False)
    logger.info(f"Сгенерировано {len(df_participants)} участников и {len(df_purchases)} покупок.")
    
    return df_participants, df_purchases


def filter_purchases(df_purchases):
    """Фильтрация покупок по условиям акции."""
    logger.info("Фильтрация покупок по условиям акции...")
    
    # 1. Фильтр по минимальной сумме
    df_filtered = df_purchases[df_purchases["sum"] >= MIN_SUM_FOR_COUPON].copy()
    
    # 2. Логика для франшиз: минимум 3 покупки в неделю
    # Для простоты считаем, что неделя - это 7 дней от начала акции
    df_filtered["week"] = pd.to_datetime(df_filtered["date"]).dt.isocalendar().week
    
    franchise_mask = df_filtered["store_type"] == "Franchise"
    franchise_counts = df_filtered[franchise_mask].groupby(["card_number", "week"]).size().reset_index(name="purchases_per_week")
    
    # Оставляем только те франшизы, где покупок >= 3
    valid_franchises = franchise_counts[franchise_counts["purchases_per_week"] >= MIN_PURCHASES_PER_WEEK][["card_number", "week"]]
    
    # Применяем фильтр: либо это не франшиза, либо это валидная франшиза
    df_result = pd.merge(df_filtered, valid_franchises, on=["card_number", "week"], how="left", indicator=True)
    df_result = df_result[(df_result["store_type"] != "Franchise") | (df_result["_merge"] == "both")]
    df_result = df_result.drop(columns=["_merge", "week"])
    
    logger.info(f"До фильтрации: {len(df_purchases)} чеков. После: {len(df_result)} чеков.")
    return df_result


def calculate_coupons(df_purchases, df_participants):
    """Расчет количества купонов для каждого участника."""
    logger.info("Расчет количества купонов...")
    
    # Логика: для фрешмаркетов 1 купон за каждые 800 руб (но не более 5),
    # для франшиз - 1 купон за чек, для онлайна - 2 купона за чек.
    def calc_coupons(row):
        if row["store_type"] == "Freshmarket":
            return min(row["sum"] // MIN_SUM_FOR_COUPON, 5)
        elif row["store_type"] == "Franchise":
            return 1
        else:
            return 2
            
    df_purchases["coupons"] = df_purchases.apply(calc_coupons, axis=1)
    
    # Группируем по карте
    coupon_counts = df_purchases.groupby("card_number")["coupons"].sum().reset_index()
    coupon_counts.columns = ["card_number", "total_coupons"]
    
    # Объединяем с участниками
    df_with_coupons = pd.merge(df_participants, coupon_counts, on="card_number", how="left")
    df_with_coupons["total_coupons"] = df_with_coupons["total_coupons"].fillna(0).astype(int)
    
    logger.info(f"Купоны рассчитаны. Всего купонов к выдаче: {df_with_coupons['total_coupons'].sum()}")
    return df_with_coupons


def generate_coupons(df_with_coupons):
    """Генерация уникальных номеров купонов."""
    logger.info("Генерация уникальных номеров купонов...")
    
    coupon_list = []
    # В реальности здесь был бы запрос в БД для получения последнего номера
    coupon_counter = 100000 
    
    for _, row in df_with_coupons.iterrows():
        for _ in range(row["total_coupons"]):
            coupon_list.append({
                "card_number": row["card_number"],
                "phone": row["phone"],
                "coupon_number": f"{coupon_counter:08d}",
                "is_winning": False
            })
            coupon_counter += 1
            
    df_coupons = pd.DataFrame(coupon_list)
    logger.info(f"Сгенерировано {len(df_coupons)} уникальных номеров.")
    return df_coupons


def check_duplicates(df_coupons):
    """Проверка на дубликаты купонов."""
    logger.info("Проверка на дубликаты...")
    
    unique_coupons = df_coupons["coupon_number"].nunique()
    total_coupons = len(df_coupons)
    
    if unique_coupons == total_coupons:
        logger.info("Дубликатов не найдено. Все номера уникальны.")
    else:
        logger.warning(f"Внимание! Найдено {total_coupons - unique_coupons} дубликатов.")
        
    return df_coupons.drop_duplicates(subset=["coupon_number"])


def save_reports(df_with_coupons, df_coupons):
    """Сохранение финальных отчетов (Excel и JSON)."""
    logger.info("Сохранение отчетов...")
    
    # 1. Excel для маркетинга
    excel_path = REPORTS_DIR / "participants_report.xlsx"
    report_df = df_with_coupons[df_with_coupons["total_coupons"] > 0].copy()
    report_df = report_df[["card_number", "phone", "name", "total_coupons"]]
    report_df.columns = ["Номер карты", "Телефон", "ФИО", "Количество купонов"]
    
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        report_df.to_excel(writer, sheet_name='participants', index=False)
    logger.info(f"Отчет для маркетинга сохранен в {excel_path}")
    
    # 2. JSON для API
    json_path = REPORTS_DIR / "coupons_payload.json"
    coupons_json = df_coupons.to_dict(orient="records")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(coupons_json, f, indent=4, ensure_ascii=False)
    logger.info(f"JSON для отправки на API сохранен в {json_path}")
    
    return json_path


def post_coupons_api(json_path):
    """Отправка купонов на API (имитация)."""
    logger.info("Отправка купонов на API (demo mode)...")
    
    # В реальности здесь был бы requests.post()
    logger.info(f"Подготовлен POST-запрос с данными из {json_path}.")
    logger.info("Ответ от API: HTTP 200 OK. Купоны успешно импортированы.")
    logger.info("Отправка успешно завершена.")


def main():
    """Основная функция - запуск пайплайна."""
    logger.info("=" * 50)
    logger.info(f"ЗАПУСК ПАЙПЛАЙНА: {ACTION_NAME}")
    logger.info("=" * 50)
    
    try:
        setup_directories()
        
        # В реальности данные грузятся из БД, здесь - генерируем
        df_participants, df_purchases = generate_mock_data()
        
        filtered_purchases = filter_purchases(df_purchases)
        coupons_df = calculate_coupons(filtered_purchases, df_participants)
        
        generated_coupons = generate_coupons(coupons_df)
        clean_coupons = check_duplicates(generated_coupons)
        
        json_path = save_reports(coupons_df, clean_coupons)
        post_coupons_api(json_path)
        
        logger.info("=" * 50)
        logger.info("ПАЙПЛАЙН УСПЕШНО ЗАВЕРШЕН")
        logger.info("=" * 50)
        
    except Exception as e:
        logger.error(f"КРИТИЧЕСКАЯ ОШИБКА: {str(e)}", exc_info=True)

if __name__ == "__main__":
    main()
