FROM postgres:15-alpine
COPY init.sql /docker-entrypoint-initdb.d/01-init.sql
EXPOSE 5432
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=5 \
    CMD pg_isready -U ${POSTGRES_USER:-taskuser} -d ${POSTGRES_DB:-taskdb} || exit 1
