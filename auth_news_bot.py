#!/usr/bin/env python3
"""
Telegram бот для мониторинга новостей по продуктам аутентификации
"""

import os
import asyncio
import logging
from datetime import datetime, time, timedelta
from typing import List, Set
from email.utils import parsedate_to_datetime
import re
import xml.etree.ElementTree as ET
import aiohttp
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters
)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Ключевые слова для мониторинга аутентификации
AUTH_KEYWORDS = [
    'authentication', 'auth0', 'okta', 'azure ad', 'oauth', 'saml',
    'webauthn', 'fido2', 'passwordless', 'biometric auth', 'mfa',
    'multi-factor authentication', 'sso', 'single sign-on',
    'identity management', 'iam', 'keycloak', 'cognito',
    '2fa', 'passkeys', 'ldap', 'active directory'
]

AUTH_KEYWORDS_RU = [
    'аутентификация', 'авторизация', 'двухфакторная', 'многофакторная',
    'пароль', 'биометрия', 'идентификация', 'токен', 'сертификат',
    'единый вход', 'управление доступом', 'oauth', 'saml', 'fido',
    'keycloak', 'active directory', 'мфа', '2фа'
]

# RSS-источники: filter=True — фильтровать по ключевым словам, False — брать все статьи
RSS_FEEDS = [
    # Новостные агрегаторы (с фильтрацией)
    {'name': 'Dark Reading',        'url': 'https://www.darkreading.com/rss/all.xml',                       'filter': True,  'lang': 'en'},
    {'name': 'Krebs on Security',   'url': 'https://krebsonsecurity.com/feed/',                             'filter': True,  'lang': 'en'},
    {'name': 'The Hacker News',     'url': 'https://feeds.feedburner.com/TheHackersNews',                   'filter': True,  'lang': 'en'},
    {'name': 'Bleeping Computer',   'url': 'https://www.bleepingcomputer.com/feed/',                        'filter': True,  'lang': 'en'},
    # Блоги вендоров (без фильтрации — весь контент релевантен)
    {'name': 'Okta Blog',           'url': 'https://www.okta.com/blog/feed/',                               'filter': False, 'lang': 'en'},
    {'name': 'Auth0 Blog',          'url': 'https://auth0.com/blog/feed/',                                   'filter': False, 'lang': 'en'},
    {'name': 'Microsoft Security',  'url': 'https://www.microsoft.com/en-us/security/blog/feed/',            'filter': True,  'lang': 'en'},
    {'name': 'Duo Security',        'url': 'https://duo.com/blog/feed/rss',                                  'filter': False, 'lang': 'en'},
    {'name': 'FIDO Alliance',       'url': 'https://fidoalliance.org/feed/',                                 'filter': False, 'lang': 'en'},
    {'name': 'OWASP',               'url': 'https://owasp.org/feed.xml',                                    'filter': True,  'lang': 'en'},
    # Русскоязычные
    {'name': 'Anti-Malware.ru',     'url': 'https://www.anti-malware.ru/rss.xml',                           'filter': True,  'lang': 'ru'},
]


class AuthNewsBot:
    """Основной класс бота для мониторинга новостей"""
    
    def __init__(self, token: str):
        self.token = token
        self.application = Application.builder().token(token).build()
        self.subscribers: Set[int] = set()
        self.sent_articles: Set[str] = set()  # Для дедупликации
        
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        user = update.effective_user
        welcome_message = f"""
👋 Привет, {user.first_name}!

Я бот для мониторинга новостей по продуктам аутентификации.

📋 *Доступные команды:*

/subscribe - Подписаться на ежедневные новости
/unsubscribe - Отписаться от рассылки
/news - Получить последние новости прямо сейчас
/search - Поиск новостей за период
/keywords - Показать отслеживаемые темы
/status - Проверить статус подписки
/help - Показать эту справку

🔐 *Что я отслеживаю:*
• OAuth, SAML, WebAuthn, FIDO2, Passkeys
• Auth0, Okta, Azure AD, Keycloak
• MFA, SSO, Passwordless

📡 *Источники новостей:*
• Dark Reading, Krebs on Security
• The Hacker News, Bleeping Computer
• Okta Blog, Auth0 Blog, Duo Security
• Microsoft Security, FIDO Alliance, OWASP
• Anti-Malware.ru, Reddit, Hacker News
        """
        await update.message.reply_text(
            welcome_message,
            parse_mode='Markdown'
        )
    
    async def subscribe(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Подписка на ежедневные новости"""
        chat_id = update.effective_chat.id
        self.subscribers.add(chat_id)
        
        await update.message.reply_text(
            "✅ Вы подписались на ежедневные новости!\n\n"
            "Рассылка будет приходить каждый день в 9:00 UTC.\n"
            "Используйте /news для получения новостей прямо сейчас."
        )
        logger.info(f"User {chat_id} subscribed")
    
    async def unsubscribe(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Отписка от рассылки"""
        chat_id = update.effective_chat.id
        if chat_id in self.subscribers:
            self.subscribers.remove(chat_id)
            await update.message.reply_text("❌ Вы отписались от рассылки.")
            logger.info(f"User {chat_id} unsubscribed")
        else:
            await update.message.reply_text("Вы и так не были подписаны.")
    
    async def show_keywords(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показать отслеживаемые ключевые слова"""
        keywords_text = "🔍 *Отслеживаемые темы:*\n\n"
        keywords_text += "\n".join([f"• {kw}" for kw in sorted(AUTH_KEYWORDS)])
        
        await update.message.reply_text(keywords_text, parse_mode='Markdown')
    
    async def check_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Проверить статус подписки"""
        chat_id = update.effective_chat.id
        is_subscribed = chat_id in self.subscribers
        
        status = "✅ Подписка активна" if is_subscribed else "❌ Нет активной подписки"
        total_subs = len(self.subscribers)
        
        await update.message.reply_text(
            f"*Ваш статус:* {status}\n"
            f"*Всего подписчиков:* {total_subs}\n"
            f"*Время рассылки:* 9:00 UTC ежедневно",
            parse_mode='Markdown'
        )
    
    async def fetch_news(self) -> List[dict]:
        """Получение новостей из разных источников"""
        articles = []

        # Источник 1: NewsAPI (если есть ключ)
        newsapi_key = os.getenv('NEWSAPI_KEY')
        if newsapi_key:
            articles.extend(await self._fetch_from_newsapi(newsapi_key))

        # Источник 2: Reddit (публичный API)
        articles.extend(await self._fetch_from_reddit())

        # Источник 3: Hacker News
        articles.extend(await self._fetch_from_hackernews())

        # Источник 4: RSS-ленты (все добавленные сайты)
        articles.extend(await self._fetch_from_rss())

        return self._deduplicate_and_filter(articles)

    def _parse_date(self, date_str: str) -> str:
        """Парсинг дат из разных форматов в ISO"""
        if not date_str:
            return datetime.now().isoformat()
        try:
            return parsedate_to_datetime(date_str).isoformat()
        except Exception:
            pass
        try:
            return datetime.fromisoformat(date_str.replace('Z', '+00:00')).isoformat()
        except Exception:
            pass
        return datetime.now().isoformat()

    def _parse_rss_xml(self, text: str, feed_info: dict) -> List[dict]:
        """Парсинг RSS/Atom XML без внешних зависимостей"""
        articles = []
        keywords = AUTH_KEYWORDS_RU if feed_info['lang'] == 'ru' else AUTH_KEYWORDS
        try:
            root = ET.fromstring(text)
            ns = {'atom': 'http://www.w3.org/2005/Atom'}

            # Определяем формат: RSS или Atom
            items = root.findall('.//item') or root.findall('.//atom:entry', ns) or root.findall('.//entry')

            for item in items[:15]:
                def get(tag, alt=None):
                    el = item.find(tag) or (item.find(f'atom:{tag}', ns) if alt else None)
                    return (el.text or '').strip() if el is not None else ''

                title = get('title')
                url = get('link')
                if not url:
                    link_el = item.find('link') or item.find('atom:link', ns)
                    if link_el is not None:
                        url = link_el.get('href', link_el.text or '')
                summary = re.sub(r'<[^>]+>', '', get('description') or get('summary'))[:200]
                published = self._parse_date(get('pubDate') or get('published') or get('updated'))

                if not title or not url:
                    continue

                if feed_info['filter']:
                    if not any(kw in (title + ' ' + summary).lower() for kw in keywords):
                        continue

                articles.append({
                    'title': title,
                    'url': url,
                    'source': feed_info['name'],
                    'published': published,
                    'description': summary
                })
        except Exception as e:
            logger.error(f"XML parse error [{feed_info['name']}]: {e}")
        return articles

    async def _fetch_from_rss(self) -> List[dict]:
        """Получение новостей из RSS-лент"""
        articles = []
        headers = {'User-Agent': 'AuthNewsBot/1.0'}

        async with aiohttp.ClientSession() as session:
            for feed_info in RSS_FEEDS:
                try:
                    async with session.get(feed_info['url'], headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status == 200:
                            text = await resp.text()
                            articles.extend(self._parse_rss_xml(text, feed_info))
                        else:
                            logger.warning(f"RSS {feed_info['name']}: HTTP {resp.status}")
                except Exception as e:
                    logger.error(f"RSS fetch error [{feed_info['name']}]: {e}")

        return articles
    
    async def _fetch_from_newsapi(self, api_key: str) -> List[dict]:
        """Получение новостей из NewsAPI"""
        articles = []
        query = ' OR '.join([f'"{kw}"' for kw in AUTH_KEYWORDS[:10]])  # Ограничение на длину запроса
        
        url = 'https://newsapi.org/v2/everything'
        params = {
            'q': query,
            'language': 'en',
            'sortBy': 'publishedAt',
            'pageSize': 20,
            'apiKey': api_key
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for article in data.get('articles', []):
                            articles.append({
                                'title': article['title'],
                                'url': article['url'],
                                'source': article['source']['name'],
                                'published': article['publishedAt'],
                                'description': article.get('description', '')
                            })
        except Exception as e:
            logger.error(f"NewsAPI error: {e}")
        
        return articles
    
    async def _fetch_from_reddit(self) -> List[dict]:
        """Получение постов из Reddit"""
        articles = []
        subreddits = ['netsec', 'programming', 'technology', 'cybersecurity']
        
        try:
            async with aiohttp.ClientSession() as session:
                for subreddit in subreddits:
                    url = f'https://www.reddit.com/r/{subreddit}/new.json'
                    headers = {'User-Agent': 'AuthNewsBot/1.0'}
                    
                    async with session.get(url, headers=headers) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            for post in data['data']['children'][:10]:
                                post_data = post['data']
                                title = post_data['title'].lower()
                                
                                # Проверяем наличие ключевых слов
                                if any(kw in title for kw in AUTH_KEYWORDS):
                                    articles.append({
                                        'title': post_data['title'],
                                        'url': f"https://reddit.com{post_data['permalink']}",
                                        'source': f"r/{subreddit}",
                                        'published': datetime.fromtimestamp(post_data['created_utc']).isoformat(),
                                        'description': post_data.get('selftext', '')[:200]
                                    })
                    
                    await asyncio.sleep(2)  # Уважаем rate limits Reddit
        except Exception as e:
            logger.error(f"Reddit error: {e}")
        
        return articles
    
    async def _fetch_from_hackernews(self) -> List[dict]:
        """Получение новостей из Hacker News"""
        articles = []
        
        try:
            async with aiohttp.ClientSession() as session:
                # Получаем топ-100 новых историй
                async with session.get('https://hacker-news.firebaseio.com/v0/newstories.json') as resp:
                    if resp.status == 200:
                        story_ids = await resp.json()
                        
                        # Проверяем первые 50 историй
                        for story_id in story_ids[:50]:
                            async with session.get(
                                f'https://hacker-news.firebaseio.com/v0/item/{story_id}.json'
                            ) as story_resp:
                                if story_resp.status == 200:
                                    story = await story_resp.json()
                                    if story and 'title' in story:
                                        title = story['title'].lower()
                                        
                                        if any(kw in title for kw in AUTH_KEYWORDS):
                                            articles.append({
                                                'title': story['title'],
                                                'url': story.get('url', f"https://news.ycombinator.com/item?id={story_id}"),
                                                'source': 'Hacker News',
                                                'published': datetime.fromtimestamp(story['time']).isoformat(),
                                                'description': ''
                                            })
        except Exception as e:
            logger.error(f"Hacker News error: {e}")
        
        return articles
    
    def _deduplicate_and_filter(self, articles: List[dict]) -> List[dict]:
        """Дедупликация и фильтрация новостей"""
        seen_titles = set()
        unique_articles = []
        
        for article in articles:
            # Простая дедупликация по заголовку
            title_key = article['title'].lower().strip()
            
            if title_key not in seen_titles and article['url'] not in self.sent_articles:
                seen_titles.add(title_key)
                unique_articles.append(article)
        
        # Сортируем по дате публикации (новые первыми)
        unique_articles.sort(key=lambda x: x['published'], reverse=True)
        
        return unique_articles[:10]  # Топ-10 новостей
    
    async def _translate_to_russian(self, text: str, source_lang: str = 'en') -> str:
        """Перевод текста на русский через MyMemory (бесплатно, без ключа)"""
        if not text or source_lang == 'ru':
            return text
        try:
            url = 'https://api.mymemory.translated.net/get'
            params = {'q': text[:400], 'langpair': f'{source_lang}|ru'}
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        translated = data.get('responseData', {}).get('translatedText', '')
                        if translated and translated.lower() != text.lower():
                            return translated
        except Exception as e:
            logger.warning(f"Translation error: {e}")
        return text

    def _get_period_str(self, articles: List[dict]) -> str:
        """Определяет период, за который найдены новости"""
        dates = []
        for a in articles:
            try:
                d = datetime.fromisoformat(a['published'].replace('Z', '+00:00'))
                dates.append(d)
            except Exception:
                pass
        if not dates:
            return datetime.now().strftime('%d.%m.%Y')
        oldest = min(dates).strftime('%d.%m.%Y')
        newest = max(dates).strftime('%d.%m.%Y')
        return oldest if oldest == newest else f"{oldest} — {newest}"

    async def _build_digest(self, articles: List[dict], heading: str) -> List[str]:
        """Формирует нумерованный дайджест, разбитый на части до 4000 символов"""
        period = self._get_period_str(articles)
        header = (
            f"{heading}\n"
            f"📅 *Период поиска:* {period}\n"
            f"📰 *Найдено новостей:* {len(articles)}\n"
            f"{'─' * 28}\n\n"
        )

        items = []
        for i, article in enumerate(articles, 1):
            desc = article.get('description', '').strip()
            lang = 'ru' if article['source'] == 'Anti-Malware.ru' else 'en'
            if desc:
                desc = await self._translate_to_russian(desc[:300], lang)
                desc = desc[:250]

            try:
                pub = datetime.fromisoformat(article['published'].replace('Z', '+00:00'))
                date_str = pub.strftime('%d.%m.%Y')
            except Exception:
                date_str = article.get('published', '')[:10]

            block = (
                f"*{i}. {article['title']}*\n"
                f"🔗 {article['url']}\n"
                f"📌 {article['source']}  |  📅 {date_str}\n"
            )
            if desc:
                block += f"📝 _{desc}_\n"
            block += "\n"
            items.append(block)
            self.sent_articles.add(article['url'])

        # Разбиваем на сообщения по 4000 символов
        messages = []
        current = header
        for block in items:
            if len(current) + len(block) > 4000:
                messages.append(current)
                current = block
            else:
                current += block
        if current.strip():
            messages.append(current)

        return messages

    def _filter_by_period(self, articles: List[dict], date_from: datetime, date_to: datetime) -> List[dict]:
        """Фильтрация статей по временному периоду"""
        filtered = []
        for article in articles:
            try:
                pub = datetime.fromisoformat(article['published'].replace('Z', '+00:00'))
                pub_naive = pub.replace(tzinfo=None)
                if date_from <= pub_naive <= date_to:
                    filtered.append(article)
            except Exception:
                filtered.append(article)
        return filtered

    async def search_by_period(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Поиск новостей за указанный период"""
        args = context.args

        if not args:
            await update.message.reply_text(
                "📅 *Команда /search — поиск за период:*\n\n"
                "`/search 7` — за последние 7 дней\n"
                "`/search 25.04.2026 02.05.2026` — за конкретный период\n\n"
                "Максимальный период: 30 дней",
                parse_mode='Markdown'
            )
            return

        date_to = datetime.now()
        date_from = None

        try:
            if len(args) == 1:
                days = int(args[0])
                if not 1 <= days <= 30:
                    await update.message.reply_text("❌ Укажите период от 1 до 30 дней.")
                    return
                date_from = date_to - timedelta(days=days)
            elif len(args) == 2:
                date_from = datetime.strptime(args[0], '%d.%m.%Y')
                date_to   = datetime.strptime(args[1], '%d.%m.%Y').replace(hour=23, minute=59, second=59)
                if date_from > date_to:
                    await update.message.reply_text("❌ Начальная дата должна быть раньше конечной.")
                    return
                if (date_to - date_from).days > 30:
                    await update.message.reply_text("❌ Максимальный период поиска — 30 дней.")
                    return
            else:
                raise ValueError
        except ValueError:
            await update.message.reply_text(
                "❌ Неверный формат. Примеры:\n"
                "`/search 7`\n"
                "`/search 25.04.2026 02.05.2026`",
                parse_mode='Markdown'
            )
            return

        period_str = f"{date_from.strftime('%d.%m.%Y')} — {date_to.strftime('%d.%m.%Y')}"
        await update.message.reply_text(f"🔍 Ищу новости за период {period_str}...")

        articles = await self.fetch_news()
        filtered = self._filter_by_period(articles, date_from, date_to)

        if not filtered:
            await update.message.reply_text(
                f"😔 Новостей за период {period_str} не найдено.\n"
                "Попробуйте расширить диапазон дат."
            )
            return

        heading = f"🔎 *Поиск за период: {period_str}*"
        messages = await self._build_digest(filtered, heading)

        for msg in messages:
            try:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=msg,
                    parse_mode='Markdown',
                    disable_web_page_preview=True
                )
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.error(f"Error sending search results: {e}")

    async def send_news(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Отправка новостей по запросу"""
        chat_id = update.effective_chat.id
        await update.message.reply_text("🔍 Ищу и перевожу свежие новости...")

        articles = await self.fetch_news()

        if not articles:
            await update.message.reply_text(
                "😔 Новых новостей по аутентификации пока нет.\nПопробуйте позже!"
            )
            return

        heading = "📊 *Дайджест новостей по аутентификации*"
        messages = await self._build_digest(articles, heading)

        for msg in messages:
            try:
                await context.bot.send_message(
                    chat_id=chat_id,
                    text=msg,
                    parse_mode='Markdown',
                    disable_web_page_preview=True
                )
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.error(f"Error sending digest: {e}")

    async def daily_broadcast(self, context: ContextTypes.DEFAULT_TYPE):
        """Ежедневная рассылка новостей"""
        logger.info("Starting daily broadcast")

        articles = await self.fetch_news()

        if not articles:
            logger.info("No new articles for broadcast")
            return

        heading = (
            f"🌅 *Доброе утро!*\n\n"
            f"📊 *Дайджест новостей по аутентификации*\n"
            f"🗓 {datetime.now().strftime('%d.%m.%Y')}"
        )
        messages = await self._build_digest(articles, heading)

        for chat_id in self.subscribers:
            try:
                for msg in messages:
                    await context.bot.send_message(
                        chat_id=chat_id,
                        text=msg,
                        parse_mode='Markdown',
                        disable_web_page_preview=True
                    )
                    await asyncio.sleep(0.5)
                logger.info(f"Broadcast sent to {chat_id}")
            except Exception as e:
                logger.error(f"Error broadcasting to {chat_id}: {e}")

        logger.info("Daily broadcast completed")
    
    def run(self):
        """Запуск бота"""
        # Регистрация обработчиков команд
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CommandHandler("help", self.start))
        self.application.add_handler(CommandHandler("subscribe", self.subscribe))
        self.application.add_handler(CommandHandler("unsubscribe", self.unsubscribe))
        self.application.add_handler(CommandHandler("news", self.send_news))
        self.application.add_handler(CommandHandler("search", self.search_by_period))
        self.application.add_handler(CommandHandler("keywords", self.show_keywords))
        self.application.add_handler(CommandHandler("status", self.check_status))
        
        # Настройка ежедневной рассылки в 9:00 UTC
        job_queue = self.application.job_queue
        job_queue.run_daily(
            self.daily_broadcast,
            time=time(hour=9, minute=0),
            name='daily_news'
        )
        
        logger.info("Bot started")
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)


def main():
    """Точка входа"""
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    
    if not token:
        print("❌ Ошибка: Не установлена переменная окружения TELEGRAM_BOT_TOKEN")
        print("\nИнструкция по получению токена:")
        print("1. Откройте Telegram и найдите @BotFather")
        print("2. Отправьте команду /newbot")
        print("3. Следуйте инструкциям и получите токен")
        print("4. Установите переменную: export TELEGRAM_BOT_TOKEN='ваш_токен'")
        return
    
    bot = AuthNewsBot(token)
    bot.run()


if __name__ == '__main__':
    main()
