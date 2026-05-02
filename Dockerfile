FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir "python-telegram-bot[job-queue]==20.7" aiohttp==3.9.1 python-dotenv==1.0.0

COPY auth_news_bot.py .

CMD ["python", "auth_news_bot.py"]
