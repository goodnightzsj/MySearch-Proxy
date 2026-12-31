FROM python:3.11-slim
ENV MYSEARCH_PROXY_DB_PATH=/data/proxy.db \
    PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/proxy
COPY proxy/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY proxy /app/proxy
COPY mysearch /app/mysearch

# r6 C3: 容器不以 root 运行。/data 由 entrypoint 在挂载后 chown，
# 这里先建非 root 用户并把 /app /data 归属切走。
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid 10001 --home-dir /app --no-create-home app \
 && mkdir -p /data \
 && chown -R app:app /app /data
USER app

# Import the packaged entrypoint offline without starting its lifespan or probes.
RUN --network=none python -c "import os; os.environ['ADMIN_PASSWORD'] = 'container-import-smoke-only'; import server"

# 构建版本：CI 以 build-arg GIT_REVISION=<sha> 写入镜像内 BUILD_REVISION 文件，供控制台「系统与数据」显示运行版本；
# 用文件而非 ENV，重建容器沿用旧 env（watchtower / 换容器快照）时不会显示过期版本。
ARG GIT_REVISION=unknown
RUN printf '%s' "$GIT_REVISION" > /app/BUILD_REVISION

EXPOSE 9874
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "9874"]
