from django.contrib import admin

from .models import UnionSurvey


@admin.register(UnionSurvey)
class UnionSurveyAdmin(admin.ModelAdmin):
    list_display = ("trade_union", "round_label", "interview_date", "total_members", "pwd_members")
    list_filter = ("round_label", "province")
    search_fields = ("trade_union__name", "respondent_name")
