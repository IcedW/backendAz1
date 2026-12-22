import logging
import mimetypes
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote

from azure.core.exceptions import AzureError, ResourceExistsError
from azure.storage.blob import (
    BlobSasPermissions,
    BlobServiceClient,
    ContentSettings,
    generate_blob_sas,
)
from django.conf import settings
from django.http import HttpResponseRedirect
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

_container_client = None


class StorageNotConfigured(Exception):
    """Не задана (или некорректна) строка подключения к Azure Storage."""


def get_container_client():
    """Клиент контейнера создаётся один раз; сам контейнер создаётся автоматически."""
    global _container_client
    if _container_client is not None:
        return _container_client

    connection_string = settings.AZURE_STORAGE_CONNECTION_STRING
    if not connection_string:
        raise StorageNotConfigured()

    try:
        service = BlobServiceClient.from_connection_string(connection_string)
    except ValueError as exc:  # битая строка подключения
        raise StorageNotConfigured() from exc

    container = service.get_container_client(settings.AZURE_STORAGE_CONTAINER)
    try:
        container.create_container()  # приватный контейнер (без публичного доступа)
    except ResourceExistsError:
        pass

    _container_client = container
    return container


def safe_filename(name: str) -> str:
    """Оставляем только имя файла: без путей и спецсимволов (кириллица сохраняется)."""
    name = os.path.basename((name or "").replace("\\", "/"))
    name = re.sub(r"[^\w.\- ]", "_", name).strip(" .")
    return (name or "file")[-120:]


class FileOpenView(APIView):
    """GET /api/files/<blob_name>/open/ — перенаправляет на временную ссылку Azure (только чтение)."""

    def get(self, request, blob_name):
        try:
            container = get_container_client()
        except StorageNotConfigured:
            return Response(
                {"detail": "Azure Storage не настроен: задайте AZURE_STORAGE_CONNECTION_STRING в .env бэкенда."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AzureError:
            logger.exception("Не удалось подключиться к Azure Storage")
            return Response(
                {"detail": "Не удалось подключиться к Azure Storage."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # для подписи ссылки нужен ключ аккаунта из строки подключения
        account_key = getattr(container.credential, "account_key", None)
        if not account_key:
            return Response(
                {"detail": "В строке подключения нет AccountKey."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        sas = generate_blob_sas(
            account_name=container.account_name,
            container_name=container.container_name,
            blob_name=blob_name,
            account_key=account_key,
            permission=BlobSasPermissions(read=True),
            expiry=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        return HttpResponseRedirect(f"{container.get_blob_client(blob_name).url}?{sas}")


class FileUploadView(APIView):
    """
    GET  /api/files/ — список файлов в контейнере, новые сверху.
    POST /api/files/ — multipart-форма с полем `file`; файл уходит в Azure Blob Storage.
    """

    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        try:
            container = get_container_client()
            # запросы к Azure выполняются во время обхода списка
            blobs = list(container.list_blobs(include=["metadata"]))
        except StorageNotConfigured:
            return Response(
                {"detail": "Azure Storage не настроен: задайте AZURE_STORAGE_CONNECTION_STRING в .env бэкенда."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AzureError:
            logger.exception("Не удалось получить список файлов из Azure Storage")
            return Response(
                {"detail": "Не удалось получить список файлов из Azure Storage."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        blobs.sort(key=lambda blob: blob.last_modified, reverse=True)
        return Response(
            [
                {
                    "name": unquote((blob.metadata or {}).get("original_name") or blob.name),
                    "blob_name": blob.name,
                    "size": blob.size,
                    "last_modified": blob.last_modified.isoformat(),
                }
                for blob in blobs
            ]
        )

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"file": ["Файл не передан."]}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size == 0:
            return Response({"file": ["Файл пустой."]}, status=status.HTTP_400_BAD_REQUEST)

        max_mb = settings.MAX_UPLOAD_MB
        if upload.size > max_mb * 1024 * 1024:
            return Response(
                {"file": [f"Файл больше {max_mb} МБ."]},
                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            )

        try:
            container = get_container_client()
        except StorageNotConfigured:
            return Response(
                {"detail": "Azure Storage не настроен: задайте AZURE_STORAGE_CONNECTION_STRING в .env бэкенда."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AzureError:
            logger.exception("Не удалось подключиться к Azure Storage")
            return Response(
                {"detail": "Не удалось подключиться к Azure Storage. Проверьте строку подключения."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        original_name = safe_filename(upload.name)
        blob_name = f"{uuid.uuid4().hex[:12]}-{original_name}"
        content_type = (
            upload.content_type
            or mimetypes.guess_type(original_name)[0]
            or "application/octet-stream"
        )

        try:
            blob = container.upload_blob(
                name=blob_name,
                data=upload,
                length=upload.size,
                overwrite=False,
                content_settings=ContentSettings(content_type=content_type),
                # в метаданных допустим только ASCII, поэтому имя кодируем
                metadata={"original_name": quote(upload.name or original_name)},
            )
        except AzureError:
            logger.exception("Ошибка загрузки файла в Azure Storage")
            return Response(
                {"detail": "Не удалось сохранить файл в Azure Storage."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "name": original_name,
                "blob_name": blob_name,
                "size": upload.size,
                "content_type": content_type,
                "container": settings.AZURE_STORAGE_CONTAINER,
                "url": blob.url,
            },
            status=status.HTTP_201_CREATED,
        )
