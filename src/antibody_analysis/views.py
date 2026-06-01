import tempfile
from django.conf import settings
from django.shortcuts import render
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from paneles.AntibodyPanel import AntibodyPanel
from paneles.antibody_set_finder import smallest_matching_antibody_sets
from paneles.constants import KNOWN_ANTIGENS
from paneles.io import read_panel_from_pdf, read_panel_list
from paneles.liss_procedure import apply_discard_rules
from paneles.panel_repository import list_all_panel_lots, get_panel_by_lot


def api_response(success, data=None, error=None, http_status=status.HTTP_200_OK):
    return Response({"success": success, "data": data, "error": error}, status=http_status)


def index(request):
    return render(request, "index.html", {"antigens": KNOWN_ANTIGENS, "version": settings.APP_VERSION})


class PanelLotsAPI(APIView):
    def get(self, request):
        try:
            return api_response(True, {"lots": list_all_panel_lots()})
        except Exception as e:
            return api_response(False, error=str(e), http_status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PanelDetailAPI(APIView):
    def get(self, request, lot):
        try:
            df = get_panel_by_lot(lot)
            if df is None:
                return api_response(False, error=f"Panel '{lot}' not found", http_status=status.HTTP_404_NOT_FOUND)
            return api_response(True, {"panel": {"columns": df.columns.tolist(), "rows": df.values.tolist()}})
        except Exception as e:
            return api_response(False, error=str(e), http_status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class UploadPDFAPI(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return api_response(False, error="No file uploaded", http_status=status.HTTP_400_BAD_REQUEST)
        if not file.name.lower().endswith(".pdf") or file.content_type != "application/pdf":
            return api_response(False, error="Invalid file type", http_status=status.HTTP_400_BAD_REQUEST)
        try:
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as tmp:
                for chunk in file.chunks():
                    tmp.write(chunk)
                tmp.flush()
                df = read_panel_from_pdf(tmp.name)
            if len(df) > 30:
                return api_response(
                    False,
                    error=f"PDF returned {len(df)} rows; a panel should have at most 30.",
                    http_status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                )
            return api_response(True, {"panel": {"columns": df.columns.tolist(), "rows": df.values.tolist()}})
        except Exception as e:
            return api_response(False, error=str(e), http_status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AnalyzeAPI(APIView):
    def post(self, request):
        try:
            data = request.data
            panel = AntibodyPanel.from_dataframe(
                read_panel_list(data["table"], data["antigens"], data["reactions"], data["enzyme"], data["cold"])
            )
            apply_discard_rules(panel)
            minimum_valid_combinations = (
                smallest_matching_antibody_sets(panel) if not panel.all_results_negative() else []
            )
            return api_response(True, {
                "to_assess": list(panel.antigens_to_assess),
                "suspects": list(panel.get_suspect_antigens()),
                "unassessable_antigens": list(panel.unassessable_antigens),
                "discarded": list(panel.discarded),
                "minimum_valid_combinations": minimum_valid_combinations,
            })
        except Exception as e:
            return api_response(False, error=str(e), http_status=status.HTTP_400_BAD_REQUEST)
