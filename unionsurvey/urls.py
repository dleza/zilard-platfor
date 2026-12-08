from django.urls import path

from .views import SurveyDetailView, SurveyListView, SurveySummaryView, SurveyUpsertView

app_name = "unionsurvey"

urlpatterns = [
    path("", SurveyListView.as_view(), name="list"),
    path("summary/", SurveySummaryView.as_view(), name="summary"),
    path("new/", SurveyUpsertView.as_view(), name="create"),
    path("<int:pk>/", SurveyDetailView.as_view(), name="detail"),
    path("<int:pk>/edit/", SurveyUpsertView.as_view(), name="edit"),
]
