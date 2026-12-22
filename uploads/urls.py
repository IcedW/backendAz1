from django.urls import path

from .views import FileOpenView, FileUploadView

urlpatterns = [
    path("files/", FileUploadView.as_view(), name="file-upload"),
    path("files/<path:blob_name>/open/", FileOpenView.as_view(), name="file-open"),
]
