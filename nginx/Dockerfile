# syntax=docker/dockerfile:1

FROM openresty/openresty:alpine

RUN apk add --no-cache bash curl logrotate openssl \
    && (grep -q '^www-data:' /etc/group || addgroup -g 82 -S www-data) \
    && adduser -u 82 -D -S -G www-data www-data \
    && touch /var/log/messages

COPY logrotate/nginx /etc/logrotate.d/
COPY nginx.conf /usr/local/openresty/nginx/conf/nginx.conf
COPY mime.types /etc/nginx/mime.types

ARG PHP_UPSTREAM_CONTAINER=php-fpm
ARG PHP_UPSTREAM_PORT=9000

RUN printf 'upstream php-upstream { server %s:%s; }\n' "$PHP_UPSTREAM_CONTAINER" "$PHP_UPSTREAM_PORT" > /etc/nginx/conf.d/upstream.conf \
    && rm -f /etc/nginx/conf.d/default.conf

# Keep OpenResty's default CMD. The startup script is optional.
COPY --chmod=0755 startup.sh /opt/startup.sh
RUN sed -i 's/\r//g' /opt/startup.sh

EXPOSE 80 81 443
