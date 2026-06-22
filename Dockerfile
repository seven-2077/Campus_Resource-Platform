FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY . .

EXPOSE 7860

CMD ["gunicorn", "server:app", "--bind", "0.0.0.0:7860", "--workers", "2", "--timeout", "120"]
