
#!/bin/sh
set -eu

# Require a public API URL before starting the website.
: "${PUBLIC_API_ORIGIN:?PUBLIC_API_ORIGIN must be set}"

# Generate the browser configuration from the template.
envsubst '${PUBLIC_API_ORIGIN}' \
  < /etc/splitpay/config.js.template \
  > /usr/share/nginx/html/config.js

echo "SplitPay frontend API configuration generated."
