from django.urls import path
from . import views

urlpatterns = [
    path("", views.index),
    path("api/v1/panels/", views.PanelLotsAPI.as_view(), name="api_panel_lots"),
    path("api/v1/panels/<str:lot>/", views.PanelDetailAPI.as_view(), name="api_panel_detail"),
    path("api/v1/upload-pdf/", views.UploadPDFAPI.as_view(), name="api_upload_pdf"),
    path("api/v1/analyze/", views.AnalyzeAPI.as_view(), name="api_analyze"),
]
