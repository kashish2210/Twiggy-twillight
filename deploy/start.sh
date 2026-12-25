#!/bin/sh
# Start or update Twiggy on a public server. The first run asks for an API key and writes deploy/.env.
# Run it as: sudo sh deploy/start.sh
# To replace the API key:                  sudo sh deploy/start.sh key
# To add or replace Login with Amazon:     sudo sh deploy/start.sh amazon
set -eu
cd "$(dirname "$0")"
umask 077

if [ ! -f ../dataset/dishes.json ]; then
  echo "The challenge files are missing. Copy the dataset folder to $(cd .. && pwd)/dataset first." >&2
  exit 1
fi

# Ask for a value without showing it, and keep it in $answer. Refuse characters that a settings file could misread.
ask_hidden() {
  printf '%s and press Enter. It stays hidden: ' "$1"
  trap 'stty echo 2>/dev/null || true' EXIT
  stty -echo 2>/dev/null || true
  read -r answer
  stty echo 2>/dev/null || true
  echo
  case $answer in
    '' | *[!A-Za-z0-9._~+/=:-]*) echo "That does not look right. Nothing was saved." >&2; exit 1 ;;
  esac
  echo "Received ${#answer} characters."
}

# Replace one setting in deploy/.env and keep all others.
put() {
  { grep -v "^$1=" .env || true; echo "$1=$2"; } > .env.new
  mv .env.new .env
}

case ${1:-} in '' | key | amazon) ;; *) echo "Use: start.sh, start.sh key or start.sh amazon" >&2; exit 1 ;; esac

if [ ! -f .env ] || [ "${1:-}" = key ]; then
  ask_hidden 'Paste the OpenRouter or Bedrock API key'
  if [ ! -f .env ]; then
    # sslip.io answers with the address inside the name, so HTTPS works without buying a domain.
    address=${SITE_ADDRESS:-$(curl -fsS --max-time 20 https://checkip.amazonaws.com | tr . -).sslip.io}
    cat > .env.new <<END
SITE_ADDRESS=$address
DATABASE_PASSWORD=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
BEDROCK_REGION=${BEDROCK_REGION:-ap-south-1}
TWIGGY_DEMO_CHATS=3
END
    mv .env.new .env
  fi
  # The start of the key shows where it belongs. OpenRouter allows a free account 50 model requests a day, and one
  # message needs about two.
  case $answer in
    sk-or-*)
      put OPENROUTER_API_KEY "$answer"
      put GENIE_MODEL nvidia/nemotron-3.5-super-vl:free
      put GENIE_CHOICES nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free,nvidia/nemotron-3.5-lightning:free
      put TWIGGY_DAILY_CHATS 25
      put TWIGGY_DAILY_CHATS_EACH 10 ;;
    *)
      put BEDROCK_API_KEY "$answer"
      put GENIE_MODEL bedrock/global.anthropic.claude-haiku-5-5
      put GENIE_CHOICES bedrock/global.openai.gpt-6-luna,bedrock/global.amazon.nova-2-lite-v1:0
      put TWIGGY_DAILY_CHATS 150
      put TWIGGY_DAILY_CHATS_EACH 40 ;;
  esac
  echo "Saved deploy/.env."
fi

if [ "${1:-}" = amazon ]; then
  ask_hidden 'Paste the Client ID of your Amazon security profile'
  id=$answer
  ask_hidden 'Paste its Client Secret'
  put AMAZON_CLIENT_ID "$id"
  put AMAZON_CLIENT_SECRET "$answer"
  echo "At Amazon, allow this return address, with the last slash: https://$(sed -n 's/^SITE_ADDRESS=//p' .env)/"
fi

# Each part waits for the one before it, so this returns once the site has started.
docker compose up --build --detach
echo "Twiggy is running at https://$(sed -n 's/^SITE_ADDRESS=//p' .env)"
