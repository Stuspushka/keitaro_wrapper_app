# Django Keitaro Campaign Manager

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.x-green?logo=django&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-purple?logo=bootstrap&logoColor=white)
![Keitaro](https://img.shields.io/badge/Keitaro-API-red)

Приложение для управления кампаниями и офферами через Keitaro.  
Позволяет создавать кампании, привязывать офферы, управлять весами, замораживать/размораживать офферы, деактивировать и подтверждать деактивацию, с синхронизацией с Keitaro.

---

## Основные возможности

- ✅ Создание кампаний с указанием GEO и офферов
- ✅ Автоматическое создание потоков на Keitaro
- ✅ Управление офферами:
  - Заморозка/разморозка (влияние на вес)
  - Деактивация и подтверждение деактивации
  - Восстановление оффера в Keitaro после деактивации
- ✅ Визуальное отображение состояния офферов:
  - Pending деактивация (жёлтый)
  - Деактивирован (серый)
- ✅ Автодополнение при добавлении офферов

---

## Установка

```bash
git clone https://github.com/Stuspushka/keitaro_wrapper_app
cd keitaro_wrapper_app
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows
pip install -r requirements.txt
python manage.py migrate

```

## Настройте .env или settings.py с ключами Keitaro:
по примеру из .example.env

```
DJANGO_SECRET='your_django_secret_here'
KEITARO_API_URL='your_api_url_here'
KEITARO_API_KEY=your_key_here
```

---

## Запуск

```
python manage.py runserver
```

---

### Примеры использования

- Создание кампании через веб-интерфейс
- Добавление офферов с автодополнением
- Заморозка/разморозка офферов:
  - Замороженные офферы не участвуют в перерасчете веса
- Деактивация оффера:
  - Кнопка "Деактивировать" → оффер ждёт подтверждения
  - Кнопка "Подтвердить деактивацию" → оффер удаляется из Keitaro, остаётся в БД
- Восстановление оффера в Keitaro:
  - Если оффер был полностью деактивирован, кнопка "Активировать" возвращает его в Keitaro

---

## Схема базы данных

```mermaid
erDiagram
    CAMPAIGN {
        int id PK "Автоматически создаётся"
        varchar name "Название кампании"
        char(2) geo "GEO код"
        int keitaro_id "ID кампании в Keitaro, UNIQUE"
    }

    CAMPAIGN_OFFER {
        int id PK "Автоматически создаётся"
        int campaign_id FK "Внешний ключ на Campaign"
        int keitaro_offer_id "ID оффера в Keitaro"
        varchar name "Название оффера, optional"
        float weight "Вес оффера, default 0"
        boolean frozen "Заморожен или нет, default False"
        boolean active "Активен или нет, default True"
        boolean pending_deactivation "Ждёт подтверждения деактивации, default False"
    }

    CAMPAIGN ||--o{ CAMPAIGN_OFFER : "has"


