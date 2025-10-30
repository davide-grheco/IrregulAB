from django.urls import path
from . import views

urlpatterns = [
    path("", views.index),
    # New standardized API endpoints
    path("api/v1/panels/", views.api_panel_lots, name="api_panel_lots"),
    path("api/v1/panels/<str:lot>/", views.api_panel_detail, name="api_panel_detail"),
    path("upload-pdf/", views.upload_pdf, name="upload_pdf"),
    path("api/v1/analyze/", views.api_analyze, name="api_analyze"),
]
