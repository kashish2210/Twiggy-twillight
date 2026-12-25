#!/bin/sh
# Start or update Twiggy on a public server. The first run asks for the API keys and writes deploy/.env.
# Run it as: sudo sh deploy/start.sh
# To add or replace free API keys:         sudo sh deploy/start.sh key
# To use paid Amazon Bedrock models:       sudo sh deploy/start.sh bedrock
# To add or replace Login with Amazon:     sudo sh deploy/start.sh amazon
set -eu
cd "$(dirname "$0")"
umask 077

if [ ! -f ../dataset/dishes.json ]; then
  echo "The challenge files are missing. Copy the dataset folder to $(cd .. && pwd)/dataset first." >&2
  exit 1
fi

# Ask for a value without showing it, and keep it in $answer. It may be empty if $2 is set. Refuse characters that a
# settings file could misread.
ask_hidden() {
  printf '%s and press Enter. It stays hidden: ' "$1"
  trap 'stty echo 2>/dev/null || true' EXIT
  stty -echo 2>/dev/null || true
  read -r answer
  stty echo 2>/dev/null || true
  echo
  [ -n "$answer$2" ] || { echo "Nothing was pasted. Nothing was saved." >&2; exit 1; }
  case $answer in
    '') return 0 ;;
    *[!A-Za-z0-9._~+/=:-]*) echo "That does not look right. Nothing was saved." >&2; exit 1 ;;
  esac
  echo "Received ${#answer} characters."
}

# Replace one setting in deploy/.env and keep all others.
put() {
  { grep -v "^$1=" .env || true; echo "$1=$2"; } > .env.new
  mv .env.new .env
}

case ${1:-} in '' | key | bedrock | amazon) ;; *) echo "Use: start.sh, or start.sh with key, bedrock or amazon" >&2; exit 1 ;; esac

# Ask for one key that may be skipped: setting, service, and the letters its keys start with, if they are always the same.
ask_key() {
  ask_hidden "Paste the $2 API key, or nothing to skip," optional
  [ -n "$answer" ] || { echo "Skipped."; return 0; }
  case $answer in
    "$3"*) ;;
    *) echo "A $2 key starts with $3. Nothing was saved." >&2; exit 1 ;;
  esac
  case $1:$answer in
    GEMINI_API_KEY:sk-* | GEMINI_API_KEY:gsk_*) echo "That key belongs to another service. Nothing was saved." >&2; exit 1 ;;
  esac
  keys="$keys $1=$answer"
}

if [ ! -f .env ] || [ "${1:-}" = key ] || [ "${1:-}" = bedrock ]; then
  keys=
  if [ "${1:-}" = bedrock ]; then
    ask_key BEDROCK_API_KEY 'Amazon Bedrock' ''
  else
    ask_key OPENROUTER_API_KEY OpenRouter sk-or-
    ask_key GROQ_API_KEY Groq gsk_
    ask_key GEMINI_API_KEY Gemini ''
  fi
  [ -n "$keys" ] || { echo "No key was given, so nothing was changed." >&2; exit 1; }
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
  for pair in $keys; do put "${pair%%=*}" "${pair#*=}"; done
  # A model whose key is missing is not offered, so the free list can always be complete.
  # The best comes first, because Genie goes on with the next one when one fails.
  free=groq/openai/gpt-oss-120b,nvidia/nemotron-3.5-super-vl:free,gemini/gemini-helium,groq/qwen/qwen3.8-27b
  free=$free,nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free,nvidia/nemotron-3.5-lightning:free
  if [ "${1:-}" = bedrock ]; then
    put GENIE_MODEL bedrock/global.anthropic.claude-haiku-5-5
    put GENIE_CHOICES bedrock/global.openai.gpt-6-luna,bedrock/global.amazon.nova-2-lite-v1:0
    put TWIGGY_DAILY_CHATS 150
    put TWIGGY_DAILY_CHATS_EACH 40
  else
    # The free services stop by themselves at their limits. These numbers only share them out.
    put GENIE_MODEL gemini/gemini-3.5-flash-lite
    put GENIE_CHOICES "$free"
    put TWIGGY_DAILY_CHATS 100
    put TWIGGY_DAILY_CHATS_EACH 20
  fi
  echo "Saved deploy/.env."
fi

if [ "${1:-}" = amazon ]; then
  ask_hidden 'Paste the Client ID of your Amazon security profile' ''
  id=$answer
  ask_hidden 'Paste its Client Secret' ''
  put AMAZON_CLIENT_ID "$id"
  put AMAZON_CLIENT_SECRET "$answer"
  echo "At Amazon, allow this return address, with the last slash: https://$(sed -n 's/^SITE_ADDRESS=//p' .env)/"
fi

# Build one part at a time. Building all of them at once can overload a 2 GB server and lose the build.
for part in seed api web; do docker compose build "$part"; done
# Each part waits for the one before it, so this returns once the site has started.
docker compose up --detach
echo "Twiggy is running at https://$(sed -n 's/^SITE_ADDRESS=//p' .env)"
