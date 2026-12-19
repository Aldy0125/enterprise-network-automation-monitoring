FROM alpine:3.22

RUN apk add --no-cache iproute2

COPY bridge-init.sh /usr/local/sbin/bridge-init.sh
RUN chmod 0755 /usr/local/sbin/bridge-init.sh

ENTRYPOINT ["/usr/local/sbin/bridge-init.sh"]
