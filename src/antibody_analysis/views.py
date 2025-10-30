import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from paneles.AntibodyPanel import AntibodyPanel
from paneles.antibody_set_finder import smallest_matching_antibody_sets
from paneles.constants import KNOWN_ANTIGENS
from paneles.io import read_panel_from_pdf, read_panel_list
from paneles.liss_procedure import apply_discard_rules
from paneles.panel_repository import list_all_panel_lots, get_panel_by_lot


# --- Standardized API helpers ---
def api_response(success, data=None, error=None, http_status=status.HTTP_200_OK):
    return Response(
        {"success": success, "data": data, "error": error}, status=http_status
    )


# --- New DRF API endpoints ---
class PanelLotsAPI(APIView):
    def get(self, request):
        try:
            lots = list_all_panel_lots()
            return api_response(True, {"lots": lots})
        except Exception as e:
            return api_response(
                False, None, str(e), status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class PanelDetailAPI(APIView):
    def get(self, request, lot):
        try:
            df = get_panel_by_lot(lot)
            if df is None:
                return api_response(
                    False, None, f"Panel '{lot}' not found", status.HTTP_404_NOT_FOUND
                )
            panel_json = {"columns": df.columns.tolist(), "rows": df.values.tolist()}
            return api_response(True, {"panel": panel_json})
        except Exception as e:
            return api_response(
                False, None, str(e), status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AnalyzeAPI(APIView):
    def post(self, request):
        try:
            data = request.data
            table_text = data["table"]
            reactions = data["reactions"]
            enzyme = data["enzyme"]
            cold = data["cold"]
            antigens = data["antigens"]
            panel = AntibodyPanel.from_dataframe(
                read_panel_list(table_text, antigens, reactions, enzyme, cold)
            )
            apply_discard_rules(panel)
            if not panel.all_results_negative():
                minimum_valid_combinations = smallest_matching_antibody_sets(panel)
            else:
                minimum_valid_combinations = []
            return api_response(
                True,
                {
                    "to_assess": list(panel.antigens_to_assess),
                    "suspects": list(panel.get_suspect_antigens()),
                    "unassessable_antigens": list(panel.unassessable_antigens),
                    "discarded": list(panel.discarded),
                    "minimum_valid_combinations": minimum_valid_combinations,
                },
            )
        except Exception as e:
            return api_response(False, None, str(e), status.HTTP_400_BAD_REQUEST)


# --- Old endpoints (for now, for compatibility) ---
def index(request):
    return render(request, "index.html", {"antigens": KNOWN_ANTIGENS})


def get_panel_lots(request):
    try:
        lots = list_all_panel_lots()
        return JsonResponse({"lots": lots})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


def get_panel(request):
    lot = request.GET.get("lot")
    if not lot:
        return JsonResponse({"error": "Missing panel lot name"}, status=400)
    try:
        df = get_panel_by_lot(lot)
        if df is None:
            return JsonResponse({"error": f"Panel '{lot}' not found"}, status=404)
        panel_json = {"columns": df.columns.tolist(), "rows": df.values.tolist()}
        return JsonResponse({"panel": panel_json})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
def analyze(request):
    import json

    try:
        data = json.loads(request.body)
        table_text = data["table"]
        reactions = data["reactions"]
        enzyme = data["enzyme"]
        cold = data["cold"]
        antigens = data["antigens"]
        panel = AntibodyPanel.from_dataframe(
            read_panel_list(table_text, antigens, reactions, enzyme, cold)
        )
        apply_discard_rules(panel)
        if not panel.all_results_negative():
            minimum_valid_combinations = smallest_matching_antibody_sets(panel)
        else:
            minimum_valid_combinations = []
        return JsonResponse(
            {
                "to_assess": list(panel.antigens_to_assess),
                "suspects": list(panel.get_suspect_antigens()),
                "unassessable_antigens": list(panel.unassessable_antigens),
                "discarded": list(panel.discarded),
                "minimum_valid_combinations": minimum_valid_combinations,
            }
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@csrf_exempt
def upload_pdf(request):
    if request.method != "POST" or "file" not in request.FILES:
        return JsonResponse({"success": False, "data": None, "error": "No file uploaded"}, status=400)
    file = request.FILES["file"]
    # Extra: check MIME type for PDF
    if not file.name.lower().endswith(".pdf") or file.content_type != "application/pdf":
        return JsonResponse({"success": False, "data": None, "error": "Invalid file type"}, status=400)
    upload_folder = os.path.join("media", "uploads")
    os.makedirs(upload_folder, exist_ok=True)
    filepath = os.path.join(upload_folder, file.name)
    with open(filepath, "wb+") as dest:
        for chunk in file.chunks():
            dest.write(chunk)
    try:
        df = read_panel_from_pdf(filepath)
        return JsonResponse({"success": True, "data": {"table": df.values.tolist()}, "error": None})
    except Exception as e:
        return JsonResponse({"success": False, "data": None, "error": str(e)}, status=500)


# --- API view aliases for urls.py ---
api_panel_lots = PanelLotsAPI.as_view()
api_panel_detail = PanelDetailAPI.as_view()
# api_panel_from_pdf = PanelFromPDFAPI.as_view()
api_analyze = AnalyzeAPI.as_view()
