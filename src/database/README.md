# Database Component

Асинхронная база данных для Telegram бота парсера-инвайтера с шифрованием и системой миграций.

## Особенности

- **Асинхронное подключение** к SQLite с использованием `aiosqlite`
- **Шифрование AES-256** для конфиденциальных данных сессий
- **Система миграций** для обновления схемы базы данных
- **Управление соединениями** с пулингом и таймаутами
- **Полный набор CRUD операций** для всех таблиц

## Структура таблиц

### Таблица `sessions`
Хранение зашифрованных сессий Telegram с отслеживанием состояния.

| Поле | Тип | Описание |
|------|-----|----------|
| id | TEXT PRIMARY KEY | Уникальный идентификатор сессии |
| encrypted_data | TEXT NOT NULL | Зашифрованные данные сессии Telegram |
| phone_masked | TEXT NOT NULL | Замаскированный номер телефона |
| created_at | TIMESTAMP NOT NULL | Время создания |
| last_used | TIMESTAMP | Время последнего использования |
| invitations_today | INTEGER DEFAULT 0 | Количество приглашений сегодня |
| is_active | BOOLEAN DEFAULT TRUE | Активна ли сессия |
| health_score | REAL DEFAULT 1.0 | Оценка здоровья (0.0-1.0) |
| max_daily_invitations | INTEGER DEFAULT 50 | Максимум приглашений в день |
| total_invitations | INTEGER DEFAULT 0 | Всего приглашений за всё время |

### Таблица `operations`
Отслеживание операций парсинга и приглашения.

| Поле | Тип | Описание |
|------|-----|----------|
| id | TEXT PRIMARY KEY | Уникальный идентификатор операции |
| user_id | INTEGER NOT NULL | ID пользователя Telegram |
| operation_type | TEXT NOT NULL | 'parse' или 'invite' |
| status | TEXT NOT NULL | 'pending', 'running', 'completed', 'failed' |
| parameters | JSON NOT NULL | Параметры операции |
| result | JSON | Результат операции |
| started_at | TIMESTAMP NOT NULL | Время начала |
| completed_at | TIMESTAMP | Время завершения |
| error_message | TEXT | Сообщение об ошибке |
| progress | REAL DEFAULT 0.0 | Прогресс (0.0-1.0) |
| total_items | INTEGER DEFAULT 0 | Всего элементов |
| completed_items | INTEGER DEFAULT 0 | Завершено элементов |

### Таблица `user_states`
Состояния пользователей для управления диалогами.

| Поле | Тип | Описание |
|------|-----|----------|
| user_id | INTEGER PRIMARY KEY | ID пользователя Telegram |
| current_state | TEXT NOT NULL | Текущее состояние |
| state_data | JSON | Данные состояния |
| last_interaction | TIMESTAMP NOT NULL | Время последнего взаимодействия |

### Таблица `error_logs`
Логирование ошибок для отладки.

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | Уникальный ID ошибки |
| error_type | TEXT NOT NULL | Тип ошибки |
| error_message | TEXT NOT NULL | Сообщение об ошибке |
| context | JSON | Контекст ошибки |
| user_id | INTEGER | ID пользователя |
| operation_id | TEXT | ID операции |
| created_at | TIMESTAMP NOT NULL | Время создания |
| resolved_at | TIMESTAMP | Время разрешения |

## Использование

### Базовая инициализация

```python
from src.database import Database

# Создание базы данных
db = Database(db_path="telegram_bot.db")

# Инициализация (создание таблиц и миграции)
await db.initialize()

# Использование контекстного менеджера
async with Database() as db:
    # Работа с базой данных
    pass

# Закрытие соединения
await db.close()
```

### Работа с сессиями

```python
# Создание зашифрованной сессии
session_data = {
    "telegram_session": "encrypted_data",
    "api_id": 12345,
    "api_hash": "abcdef123456"
}

session_id = await db.create_session(
    session_data=session_data,
    phone_number="+79001234567"
)

# Получение сессии
session_data = await db.get_session(session_id)

# Получение доступных сессий
available_sessions = await db.get_available_sessions(min_health_score=0.5)

# Отметка использования сессии
await db.mark_session_used(session_id, invitations=5)

# Обновление здоровья сессии
await db.update_session_health(session_id, success=True)
```

### Управление операциями

```python
# Создание операции
operation_id = await db.create_operation(
    user_id=123456789,
    operation_type="parse",
    parameters={
        "chat_link": "https://t.me/test_chat",
        "quantity": 500
    }
)

# Обновление статуса операции
await db.update_operation_status(
    operation_id=operation_id,
    status="completed",
    result={
        "users_parsed": 450,
        "unique_users": 445,
        "duration_seconds": 25.5
    }
)

# Получение операций пользователя
operations = await db.get_user_operations(user_id=123456789, limit=10)
```

### Управление состояниями пользователей

```python
# Установка состояния пользователя
await db.set_user_state(
    user_id=123456789,
    current_state="parsing_configuration",
    state_data={
        "selected_chat": "https://t.me/example",
        "quantity": 1000
    }
)

# Получение состояния
user_state = await db.get_user_state(123456789)

# Очистка состояния
await db.clear_user_state(123456789)
```

### Шифрование

```python
from src.database.encryption import AESEncryption

# Создание шифровальщика
encryption = AESEncryption()

# Шифрование данных
encrypted = await encryption.encrypt("secret_data")

# Дешифрование
decrypted = await encryption.decrypt(encrypted)

# Генерация нового ключа
key = AESEncryption.generate_new_key()
```

### Миграции

```python
from src.database.migrations import MigrationManager

# Создание менеджера миграций
migrations = MigrationManager(connection)

# Запуск миграций
await migrations.run_migrations()

# Получение текущей версии
version = await migrations.get_current_version()

# Откат миграции
success = await migrations.rollback_migration(version)
```

## Миграции

### Версия 1: Начальная схема
- Создание таблиц `sessions`, `operations`, `user_states`
- Создание таблицы `migrations`
- Создание индексов для производительности

### Версия 2: Ограничения сессий
- Добавление `max_daily_invitations` и `total_invitations`
- Индекс для проверки дневных лимитов

### Версия 3: Метрики операций
- Добавление полей прогресса операций
- Индекс для отслеживания прогресса

### Версия 4: Логирование ошибок
- Создание таблицы `error_logs`
- Индексы для типов ошибок и времени

## Тестирование

Запуск тестов базы данных:

```bash
python test_database.py
```

Примеры использования:

```bash
python -c "import asyncio; from src.database.examples import main; asyncio.run(main())"
```

## Зависимости

```txt
aiosqlite>=0.19.0
cryptography>=42.0.0
```

## Безопасность

1. **Шифрование сессий**: Все данные сессий Telegram шифруются с использованием AES-256
2. **Маскирование номеров**: Номера телефонов хранятся в замаскированном виде
3. **Безопасное хранение ключей**: Ключи шифрования должны храниться в переменных окружения
4. **Регулярные бэкапы**: Система поддерживает создание резервных копий

## Конфигурация

Конфигурация через переменные окружения:

```bash
# Путь к базе данных
export DB_PATH="telegram_bot.db"

# Ключ шифрования (если не указан - генерируется автоматически)
export ENCRYPTION_KEY="base64_encoded_key_here"

# Настройки соединения
export DB_CONNECTION_TIMEOUT="30.0"
export DB_MAX_CONNECTIONS="10"

# Настройки миграций
export DB_AUTO_MIGRATE="true"
export DB_BACKUP_BEFORE_MIGRATE="true"

# Настройки очистки
export CLEANUP_STATES_HOURS="24"
export CLEANUP_OPERATIONS_DAYS="30"
```

## Утилиты

Компонент включает утилиты для:
- Экспорта статистики базы данных
- Очистки старых данных
- Проверки целостности базы данных
- Сброса дневных лимитов
- Поиска неактивных сессий