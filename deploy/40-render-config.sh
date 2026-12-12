#!/bin/sh
set -eu

# Require a backend address before starting nginx.
: "${API_UPSTREAM:?API_UPSTREAM must be set}"

# The browser always calls the same website's /api endpoint.
printf 'const API_BASE = "/api";\n' \
  > /usr/share/nginx/html/config.js

# Substitute only API_UPSTREAM.
# Preserve nginx variables such as $host and $uri.
envsubst '${API_UPSTREAM}' \
  < /etc/splitpay/nginx.conf.template \
  > /etc/nginx/conf.d/default.conf

echo "SplitPay frontend and reverse proxy configured."
