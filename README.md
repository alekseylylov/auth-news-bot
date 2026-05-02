# 🤖 Auth News Bot - Telegram бот для мониторинга новостей по аутентификации

Автоматизированный бот для ежедневного мониторинга и рассылки новостей о продуктах и технологиях аутентификации.

## 🎯 Возможности

- ✅ **Ежедневная рассылка** - автоматическая отправка новостей в 9:00 UTC
- 🔍 **Множество источников** - Reddit, Hacker News, NewsAPI
- 🎯 **Умная фильтрация** - отслеживание 20+ ключевых слов по аутентификации
- 🚫 **Дедупликация** - исключение повторов
- ⚡ **Мгновенный доступ** - получение новостей по команде
- 📊 **Управление подпиской** - легкая подписка/отписка

## 📋 Отслеживаемые темы

- OAuth, SAML, WebAuthn, FIDO2
- Auth0, Okta, Azure AD, Keycloak
- MFA, 2FA, Passwordless, Biometric Auth
- SSO, Identity Management, Passkeys
- И многое другое!

## 🚀 Быстрый старт

### Шаг 1: Создание Telegram бота

1. Откройте Telegram и найдите **@BotFather**
2. Отправьте команду `/newbot`
3. Придумайте имя для бота (например, "Auth News Monitor")
4. Придумайте username (должен заканчиваться на 'bot', например: `auth_news_monitor_bot`)
5. Скопируйте полученный токен

### Шаг 2: Установка зависимостей

```bash
# Клонируйте или скопируйте файлы в директорию
cd auth_news_bot

# Установите Python зависимости
pip install -r requirements.txt

# Или с использованием pip3
pip3 install -r requirements.txt
```

### Шаг 3: Настройка

```bash
# Скопируйте шаблон конфигурации
cp .env.example .env

# Откройте файл .env и вставьте ваш токен
nano .env  # или используйте любой редактор

# В файле .env замените:
TELEGRAM_BOT_TOKEN=your_bot_token_here
# на ваш реальный токен от BotFather
```

Или установите переменную окружения напрямую:

```bash
export TELEGRAM_BOT_TOKEN='ваш_токен_от_botfather'
```

### Шаг 4: Запуск бота

```bash
# Запуск бота
python3 auth_news_bot.py

# Или в фоновом режиме (Linux/Mac)
nohup python3 auth_news_bot.py &

# Просмотр логов
tail -f nohup.out
```

## 📱 Использование бота

После запуска найдите своего бота в Telegram и отправьте команду `/start`

### Доступные команды:

| Команда | Описание |
|---------|----------|
| `/start` или `/help` | Показать справку и приветствие |
| `/subscribe` | Подписаться на ежедневные новости |
| `/unsubscribe` | Отписаться от рассылки |
| `/news` | Получить последние новости прямо сейчас |
| `/keywords` | Показать список отслеживаемых тем |
| `/status` | Проверить статус вашей подписки |

## ⚙️ Расширенная настройка

### Добавление NewsAPI (опционально)

Для получения более широкого охвата новостей можно добавить NewsAPI:

1. Зарегистрируйтесь на https://newsapi.org/ (бесплатный план - 100 запросов/день)
2. Получите API ключ
3. Добавьте в файл `.env`:
   ```
   NEWSAPI_KEY=ваш_ключ_newsapi
   ```

### Изменение времени рассылки

В файле `auth_news_bot.py` найдите строку:

```python
time=time(hour=9, minute=0),  # 9:00 UTC
```

Измените на нужное время в UTC. Например, для 12:00 UTC:

```python
time=time(hour=12, minute=0),
```

### Добавление своих ключевых слов

В файле `auth_news_bot.py` найдите список `AUTH_KEYWORDS` и добавьте свои:

```python
AUTH_KEYWORDS = [
    'authentication', 'auth0', 'okta',
    # ... существующие ключевые слова
    'ваше_новое_слово',  # добавьте здесь
]
```

## 🔧 Деплой на сервер

### Вариант 1: Screen (простой)

```bash
# Установите screen если нет
sudo apt-get install screen  # Ubuntu/Debian

# Создайте новую сессию
screen -S auth_bot

# Запустите бота
python3 auth_news_bot.py

# Отключитесь от сессии: Ctrl+A, затем D
# Вернуться: screen -r auth_bot
```

### Вариант 2: Systemd (для production)

Создайте файл `/etc/systemd/system/auth-news-bot.service`:

```ini
[Unit]
Description=Auth News Telegram Bot
After=network.target

[Service]
Type=simple
User=ваш_пользователь
WorkingDirectory=/путь/к/auth_news_bot
Environment="TELEGRAM_BOT_TOKEN=ваш_токен"
ExecStart=/usr/bin/python3 /путь/к/auth_news_bot/auth_news_bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Затем:

```bash
sudo systemctl daemon-reload
sudo systemctl start auth-news-bot
sudo systemctl enable auth-news-bot  # Автозапуск при загрузке
sudo systemctl status auth-news-bot  # Проверка статуса
```

### Вариант 3: Docker

Создайте `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY auth_news_bot.py .

CMD ["python", "auth_news_bot.py"]
```

Запуск:

```bash
docker build -t auth-news-bot .
docker run -d --name auth-bot \
  -e TELEGRAM_BOT_TOKEN='ваш_токен' \
  --restart unless-stopped \
  auth-news-bot
```

## 🐛 Решение проблем

### Бот не отвечает

1. Проверьте, что токен правильный
2. Убедитесь, что бот запущен: `ps aux | grep auth_news_bot`
3. Проверьте логи на наличие ошибок

### Не приходят новости

1. Убедитесь, что вы подписались: отправьте `/status`
2. Проверьте время рассылки (по умолчанию 9:00 UTC)
3. Возможно, просто нет новых новостей по теме

### Ошибки при установке зависимостей

```bash
# Обновите pip
pip install --upgrade pip

# Установите с правами администратора (если нужно)
sudo pip install -r requirements.txt

# Или используйте виртуальное окружение
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 📊 Архитектура

```
auth_news_bot.py
├── AuthNewsBot (основной класс)
│   ├── Обработчики команд
│   │   ├── /start, /help
│   │   ├── /subscribe, /unsubscribe
│   │   ├── /news, /status, /keywords
│   │
│   ├── Сбор новостей
│   │   ├── NewsAPI (опционально)
│   │   ├── Reddit (/r/netsec, /r/cybersecurity)
│   │   └── Hacker News
│   │
│   ├── Обработка данных
│   │   ├── Фильтрация по ключевым словам
│   │   ├── Дедупликация
│   │   └── Форматирование
│   │
│   └── Рассылка
│       ├── Ежедневная (cron job)
│       └── По запросу
```

## 🔐 Безопасность

- ❌ **Никогда** не публикуйте токен бота в открытых репозиториях
- ✅ Используйте переменные окружения или `.env` файл
- ✅ Добавьте `.env` в `.gitignore`
- ✅ Регулярно проверяйте логи на подозрительную активность

## 📈 Мониторинг и статистика

Для просмотра статистики отправьте боту команду `/status`:

- Статус вашей подписки
- Общее количество подписчиков
- Время следующей рассылки

## 🔄 Обновления

Для добавления новых функций просто отредактируйте `auth_news_bot.py` и перезапустите бота:

```bash
# Если используете screen
screen -r auth_bot
# Ctrl+C для остановки
python3 auth_news_bot.py

# Если используете systemd
sudo systemctl restart auth-news-bot
```

## 💡 Идеи для улучшения

- [ ] Добавить фильтрацию по категориям (только OAuth, только MFA и т.д.)
- [ ] Реализовать хранение подписчиков в БД (SQLite/PostgreSQL)
- [ ] Добавить веб-интерфейс для управления
- [ ] Интеграция с Twitter/X API
- [ ] Настройка частоты рассылки (раз в неделю, 2 раза в день)
- [ ] Машинное обучение для определения релевантности
- [ ] Поддержка нескольких языков

## 🤝 Поддержка

Если возникли вопросы:

1. Проверьте раздел "Решение проблем"
2. Убедитесь, что используете последнюю версию зависимостей
3. Проверьте логи на наличие ошибок

## 📝 Лицензия

Этот проект создан для образовательных целей. Используйте свободно и модифицируйте под свои нужды.

---

**Удачного мониторинга новостей! 🚀🔐**
