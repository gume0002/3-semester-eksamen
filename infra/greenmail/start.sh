#!/bin/sh
# Starter GreenMail med eksplicitte testpostkasser og aktiveret IMAP-login.
# Postkasserne læses fra mailboxes.txt; adgangskoden fra MAILBOX_PASSWORD.
set -eu
: "${MAILBOX_PASSWORD:?MAILBOX_PASSWORD mangler}"
USERS=""
while IFS= read -r line; do
  case "$line" in ''|'#'*) continue ;; esac
  local_part="${line%@*}"
  domain="${line#*@}"
  USERS="${USERS:+$USERS,}${local_part}:${MAILBOX_PASSWORD}@${domain}"
done < /config/mailboxes.txt
exec java -Djava.net.preferIPv4Stack=true \
  -Dgreenmail.setup.test.smtp -Dgreenmail.setup.test.imap \
  -Dgreenmail.hostname=0.0.0.0 \
  -Dgreenmail.users.login=email \
  -Dgreenmail.users="$USERS" \
  -jar /home/greenmail/greenmail-standalone.jar
