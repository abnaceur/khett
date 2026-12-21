from django.urls import path
from .views import Organizations, Dashboard, Records, Detail, EvidenceDownload, Report, CodexConnection
urlpatterns = [
    path('<uuid:org_id>/codex/',CodexConnection.as_view()),
    path('organizations/',Organizations.as_view()),
    path('<uuid:org_id>/dashboard/',Dashboard.as_view()),
    path('<uuid:org_id>/reports/<slug:report_id>.<slug:fmt>',Report.as_view()),
    path('<uuid:org_id>/evidence/<uuid:item_id>/download/',EvidenceDownload.as_view()),
    path('<uuid:org_id>/<slug:kind>/',Records.as_view()),
    path('<uuid:org_id>/<slug:kind>/<uuid:item_id>/',Detail.as_view()),
]
