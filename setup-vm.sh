#!/usr/bin/env bash
# Разворачивает весь стек (PostgreSQL + DRF + React/nginx) на Ubuntu VM в Azure.
#
# Вариант А (без GitHub): папки backendAz1 и FrontendAzure уже скопированы в ~/app
#   bash ~/app/backendAz1/setup-vm.sh
#
# Вариант Б (из git):
#   bash setup-vm.sh <URL_backend> <URL_frontend>
#
# Публичный IP определяется сам; при необходимости:  PUBLIC_IP=1.2.3.4 bash setup-vm.sh
#
# Скрипт можно запускать повторно: пересоберёт контейнеры, не трогая .env и данные БД.
set -euo pipefail

BACKEND_URL="${1:-}"
FRONTEND_URL="${2:-}"
PUBLIC_IP="${PUBLIC_IP:-${3:-}}"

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
get_code() { # $1 = папка, $2 = git URL (может быть пустым)
  if [ -d "$1" ]; then
    if [ -n "$2" ] && [ -d "$1/.git" ]; then
      git -C "$1" pull --ff-only
    else
      echo "    $1 — использую файлы, которые уже на VM"
    fi
  elif [ -n "$2" ]; then
    git clone "$2" "$1"
  else
    echo "Нет папки $1 и не задан git URL. Скопируйте проект на VM или передайте URL." >&2
    exit 1
  fi
}
get_code "$BACKEND_DIR" "$BACKEND_URL"
get_code "$FRONTEND_DIR" "$FRONTEND_URL"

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
  echo "Не удалось определить публичный IP. Запустите так: PUBLIC_IP=1.2.3.4 bash setup-vm.sh" >&2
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
# Впишите строку подключения и перезапустите скрипт
AZURE_STORAGE_CONNECTION_STRING=
AZURE_STORAGE_CONTAINER=uploads
MAX_UPLOAD_MB=25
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
