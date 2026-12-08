import csv

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from users.permissions import ALL_DATA_ROLES, require_edit_permission

from .forms import UnionSurveyForm
from .models import UnionSurvey


def filter_surveys_for_user(queryset, user):
    if not user or not user.is_authenticated:
        return queryset.none()
    if user.is_superuser or user.role in ALL_DATA_ROLES:
        return queryset
    own = Q(created_by=user)
    if user.assigned_union:
        return queryset.filter(Q(trade_union__name__iexact=user.assigned_union) | own)
    return queryset.filter(own)


class SurveyQuerysetMixin(LoginRequiredMixin):
    def surveys(self):
        qs = UnionSurvey.objects.select_related("trade_union")
        return filter_surveys_for_user(qs, self.request.user)


class SurveyListView(SurveyQuerysetMixin, ListView):
    template_name = "unionsurvey/list.html"
    context_object_name = "surveys"
    paginate_by = 25

    def get_queryset(self):
        qs = self.surveys()
        round_label = self.request.GET.get("round")
        if round_label:
            qs = qs.filter(round_label=round_label)
        q = self.request.GET.get("q")
        if q:
            qs = qs.filter(Q(trade_union__name__icontains=q) | Q(trade_union__full_name__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["rounds"] = self.surveys().order_by("round_label").values_list("round_label", flat=True).distinct()
        context["selected_round"] = self.request.GET.get("round", "")
        return context


class SurveyDetailView(SurveyQuerysetMixin, View):
    def get(self, request, pk):
        survey = get_object_or_404(self.surveys(), pk=pk)
        return render(request, "unionsurvey/detail.html", {"survey": survey, "warnings": survey.data_warnings()})


class SurveyUpsertView(SurveyQuerysetMixin, View):
    template_name = "unionsurvey/form.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            require_edit_permission(request.user)
        return super().dispatch(request, *args, **kwargs)

    def get_instance(self, pk):
        return get_object_or_404(self.surveys(), pk=pk) if pk else None

    def get(self, request, pk=None):
        instance = self.get_instance(pk)
        form = UnionSurveyForm(instance=instance, user=request.user)
        return render(request, self.template_name, {"form": form, "survey": instance})

    def post(self, request, pk=None):
        instance = self.get_instance(pk)
        form = UnionSurveyForm(request.POST, instance=instance, user=request.user)
        if form.is_valid():
            survey = form.save(commit=False)
            if not survey.pk:
                survey.created_by = request.user
            survey.updated_by = request.user
            survey.round_label = survey.round_label.strip()
            survey.save()
            warnings = survey.data_warnings()
            if warnings:
                messages.warning(request, "Saved, but please check: " + " ".join(warnings))
            else:
                messages.success(request, "Union return saved.")
            return redirect("unionsurvey:detail", pk=survey.pk)
        return render(request, self.template_name, {"form": form, "survey": instance}, status=400)


YES_FIELDS = [
    ("records_pwd", "Keep records of members with disabilities"),
    ("has_disaggregated_database", "Have a disability-disaggregated database"),
    ("database_regularly_updated", "Database regularly updated"),
    ("has_disability_committee", "Have a Disability Committee"),
    ("has_focal_person", "Have a Disability Focal Person"),
    ("has_disability_policy", "Have a Disability Policy"),
    ("has_action_plan", "Have a Disability Action Plan"),
    ("monitors_accessibility", "Monitor workplace accessibility"),
]

SUM_FIELDS = [
    "total_members", "male_members", "female_members", "pwd_members", "male_pwd_members",
    "female_pwd_members", "youth_members", "youth_pwd_members",
    "leaders_national_executive", "leaders_provincial", "leaders_branch", "leaders_shop_stewards", "leaders_committees",
]


def build_summary(queryset):
    sums = queryset.aggregate(unions=Count("id"), **{f: Sum(f) for f in SUM_FIELDS})
    totals = {key: value or 0 for key, value in sums.items()}
    total_members = totals["total_members"]
    totals["pwd_percentage"] = round(totals["pwd_members"] * 100 / total_members, 2) if total_members else None
    totals["leaders_total"] = sum(
        totals[f] for f in ["leaders_national_executive", "leaders_provincial", "leaders_branch", "leaders_shop_stewards", "leaders_committees"]
    )
    practices = []
    for field, label in YES_FIELDS:
        yes = queryset.filter(**{field: "yes"}).count()
        no = queryset.filter(**{field: "no"}).count()
        practices.append({"label": label, "yes": yes, "no": no, "blank": totals["unions"] - yes - no})
    return totals, practices


class SurveySummaryView(SurveyQuerysetMixin, View):
    def get(self, request):
        qs = self.surveys()
        rounds = list(qs.order_by("round_label").values_list("round_label", flat=True).distinct())
        selected = request.GET.get("round") or (rounds[-1] if rounds else "")
        if selected:
            qs = qs.filter(round_label=selected)
        totals, practices = build_summary(qs)
        if request.GET.get("export") == "csv":
            return export_csv(qs, selected)
        return render(request, "unionsurvey/summary.html", {
            "totals": totals, "practices": practices, "rounds": rounds, "selected_round": selected, "surveys": qs,
        })


def export_csv(queryset, label):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="union-statistics-{label or "all"}.csv"'
    response.write("﻿")
    writer = csv.writer(response)
    fields = [f for f in UnionSurvey._meta.fields if f.name not in {"id", "created_by", "updated_by", "created_at", "updated_at"}]
    writer.writerow([f.verbose_name for f in fields])
    for survey in queryset:
        row = []
        for f in fields:
            value = getattr(survey, f.name)
            if f.name == "trade_union":
                value = survey.trade_union.full_name or survey.trade_union.name
            elif f.choices:
                value = survey._get_FIELD_display(f) if value else ""
            row.append("" if value is None else value)
        writer.writerow(row)
    return response
