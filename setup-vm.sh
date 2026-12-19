#!/usr/bin/env bash
# Разворачивает весь стек (PostgreSQL + DRF + React/nginx) на Ubuntu VM в Azure.
#
# Использование (на VM):
#   bash setup-vm.sh <URL_репозитория_backend> <URL_репозитория_frontend> [публичный_IP]
#
# Пример:
#   bash setup-vm.sh https://github.com/USER/backendAz1.git https://github.com/USER/FrontendAzure.git
#
# Скрипт можно запускать повторно: он обновит код (git pull) и пересоберёт контейнеры.
# Существующий .env и данные БД не трогаются.
set -euo pipefail

BACKEND_URL="${1:?Укажите URL репозитория backend}"
FRONTEND_URL="${2:?Укажите URL репозитория frontend}"
PUBLIC_IP="${3:-}"

APP_DIR="$HOME/app"
# Имена папок важны: docker-compose.yml бэкенда ссылается на ../FrontendAzure
BACKEND_DIR="$APP_DIR/backendAz1"
FRONTEND_DIR="$APP_DIR/FrontendAzure"

echo "==> 1/5 Docker"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
# сразу после установки группа docker ещё не применена к текущей сессии
if docker info >/dev/null 2>&1; then DOCKER="docker"; else DOCKER="sudo docker"; fi

echo "==> 2/5 Код"
mkdir -p "$APP_DIR"
if [ -d "$BACKEND_DIR/.git" ]; then git -C "$BACKEND_DIR" pull --ff-only; else git clone "$BACKEND_URL" "$BACKEND_DIR"; fi
if [ -d "$FRONTEND_DIR/.git" ]; then git -C "$FRONTEND_DIR" pull --ff-only; else git clone "$FRONTEND_URL" "$FRONTEND_DIR"; fi

echo "==> 3/5 Публичный IP"
if [ -z "$PUBLIC_IP" ]; then
  # Azure Instance Metadata Service, запасной вариант — внешний сервис
  PUBLIC_IP="$(curl -s -m 5 -H Metadata:true \
    'http://169.254.169.254/metadata/instance/network/interface/0/ipv4/ipAddress/0/publicIpAddress?api-version=2021-02-01&format=text' || true)"
fi
if [ -z "$PUBLIC_IP" ]; then
  PUBLIC_IP="$(curl -s -m 5 https://ifconfig.me || true)"
fi
if [ -z "$PUBLIC_IP" ]; then
  echo "Не удалось определить публичный IP. Передайте его третьим аргументом." >&2
  exit 1
fi
echo "    IP: $PUBLIC_IP"

echo "==> 4/5 .env"
cd "$BACKEND_DIR"
if [ ! -f .env ]; then
  cat > .env <<EOF
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$PUBLIC_IP,localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://$PUBLIC_IP
SEED_PRODUCTS=1
DB_NAME=products
DB_USER=products
DB_PASSWORD=$(openssl rand -hex 16)
EOF
  chmod 600 .env
  echo "    .env создан (секреты сгенерированы)"
else
  echo "    .env уже есть — не меняю. Проверьте, что в DJANGO_ALLOWED_HOSTS есть $PUBLIC_IP"
fi

echo "==> 5/5 Запуск контейнеров"
$DOCKER compose up -d --build
$DOCKER compose ps

echo
echo "Готово: http://$PUBLIC_IP"
echo "Админка: http://$PUBLIC_IP/admin/  (создать пользователя: cd $BACKEND_DIR && $DOCKER compose exec backend python manage.py createsuperuser)"
