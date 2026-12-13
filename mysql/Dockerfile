# syntax=docker/dockerfile:1

ARG MYSQL_VERSION=latest
FROM mysql:${MYSQL_VERSION}

ARG TZ=UTC
ENV TZ=${TZ}
RUN ln -snf "/usr/share/zoneinfo/$TZ" /etc/localtime \
    && printf '%s\n' "$TZ" > /etc/timezone \
    && chown -R mysql:root /var/lib/mysql/

COPY --chmod=0444 my.cnf /etc/mysql/conf.d/my.cnf

CMD ["mysqld"]

EXPOSE 3306
