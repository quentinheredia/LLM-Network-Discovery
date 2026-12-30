FROM quay.io/frrouting/frr:10.1.0

RUN apk add --no-cache openssh lldpd \
    && ssh-keygen -A \
    && adduser -D -s /bin/sh readonly \
    && echo "readonly:sinapse-lab" | chpasswd \
    && addgroup readonly frrvty \
    && sed -i 's/#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config \
    && echo "AllowUsers readonly" >> /etc/ssh/sshd_config

COPY entrypoint.sh /usr/local/bin/lab-entrypoint.sh
RUN chmod +x /usr/local/bin/lab-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/lab-entrypoint.sh"]
