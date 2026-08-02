# ---- build stage: cài dependency vào /install (tách khỏi image chạy) --------
FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- runtime stage: image gọn, chỉ mang thứ cần để chạy ---------------------
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# copy dependency đã build sẵn từ stage trên
COPY --from=builder /install /usr/local
COPY . .

# không chạy bằng root (bảo mật)
RUN useradd -m appuser
USER appuser

EXPOSE 8000

# healthcheck dùng python cho khỏi phải cài curl -> image gọn hơn
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
