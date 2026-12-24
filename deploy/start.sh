#!/bin/sh
# Start or update Twiggy on a public server. The first run asks for the Bedrock API key and writes deploy/.env.
# Run it as: sudo sh deploy/start.sh
set -eu
cd "$(dirname "$0")"

if [ ! -f ../dataset/dishes.json ]; then
  echo "The challenge files are missing. Copy the dataset folder to $(cd .. && pwd)/dataset first." >&2
  exit 1
fi

if [ ! -f .env ]; then
  # sslip.io answers with the address inside the name, so HTTPS works without buying a domain.
  address=${SITE_ADDRESS:-$(curl -fsS --max-time 20 https://checkip.amazonaws.com | tr . -).sslip.io}
  printf 'Paste the Bedrock API key and press Enter. It stays hidden: '
  trap 'stty echo 2>/dev/null || true' EXIT
  stty -echo 2>/dev/null || true
  read -r key
  stty echo 2>/dev/null || true
  echo
  case $key in
    '' | *[!A-Za-z0-9._~+/=:-]*) echo "That does not look like a key. Nothing was saved." >&2; exit 1 ;;
  esac
  umask 077
  cat > .env.new <<END
SITE_ADDRESS=$address
DATABASE_PASSWORD=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
GENIE_MODEL=${GENIE_MODEL:-bedrock/global.anthropic.claude-haiku-5-5}
GENIE_CHOICES=${GENIE_CHOICES:-bedrock/global.openai.gpt-6-luna,bedrock/global.amazon.nova-2-lite-v1:0}
BEDROCK_API_KEY=$key
BEDROCK_REGION=${BEDROCK_REGION:-ap-south-1}
TWIGGY_DAILY_CHATS=150
TWIGGY_DAILY_CHATS_EACH=40
END
  mv .env.new .env
  echo "Received ${#key} characters. Saved deploy/.env."
fi

# Each part waits for the one before it, so this returns once the site has started.
docker compose up --build --detach
echo "Twiggy is running at https://$(sed -n 's/^SITE_ADDRESS=//p' .env)"
