# ============ Stage 1: 构建 ============
FROM docker.1ms.run/library/python:3.11-slim AS builder

WORKDIR /app

# 编译工具（仅构建时用，之后会丢弃）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# 装依赖到虚拟环境
COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --no-cache-dir --upgrade pip && \
    /opt/venv/bin/pip install --no-cache-dir -e .


# ============ Stage 2: 运行 ============
FROM docker.1ms.run/library/python:3.11-slim

# 非 root
RUN groupadd -r app && useradd -r -g app app

WORKDIR /app

# 复制虚拟环境（不含编译工具）
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# 复制源码
COPY --chown=app:app src/ ./src/

# 创建数据与日志目录并授权给 app 用户
RUN mkdir -p /app/data /app/logs && chown -R app:app /app/data /app/logs

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/live')"

CMD ["uvicorn", "ai_assistant.api.app:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "2"]