from django import forms
from django.utils import timezone

from users.permissions import ALL_DATA_ROLES
from workers.forms import TailwindFormMixin
from workers.models import TradeUnion

from .models import UnionSurvey

SECTIONS = [
    ("A. General information", [
        "trade_union", "round_label", "interview_date", "province", "respondent_name", "respondent_position",
    ]),
    ("B. Union membership", [
        "total_members", "male_members", "female_members",
        "pwd_members", "male_pwd_members", "female_pwd_members",
        "youth_members", "male_youth_members", "female_youth_members", "youth_pwd_members",
        "records_pwd", "pwd_records_collection", "has_disaggregated_database", "database_regularly_updated",
    ]),
    ("C. Representation and leadership (PWDs in leadership positions)", [
        "leaders_national_executive", "leaders_provincial", "leaders_branch",
        "leaders_shop_stewards", "leaders_committees",
        "has_disability_committee", "has_focal_person", "has_disability_policy", "has_action_plan",
    ]),
    ("D. Workplace inclusion", ["monitors_accessibility", "issues_reported", "issues_addressed"]),
    ("E. Recommendations", ["main_barriers", "support_required", "recommendations", "additional_notes"]),
]


class UnionSurveyForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = UnionSurvey
        fields = [name for _title, names in SECTIONS for name in names]
        widgets = {
            "interview_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "pwd_records_collection": forms.Textarea(attrs={"rows": 3}),
            "issues_reported": forms.Textarea(attrs={"rows": 3}),
            "issues_addressed": forms.Textarea(attrs={"rows": 3}),
            "main_barriers": forms.Textarea(attrs={"rows": 3}),
            "support_required": forms.Textarea(attrs={"rows": 3}),
            "recommendations": forms.Textarea(attrs={"rows": 3}),
            "additional_notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        unions = TradeUnion.objects.filter(is_active=True)
        if user is not None and not (user.is_superuser or user.role in ALL_DATA_ROLES) and user.assigned_union:
            unions = unions.filter(name__iexact=user.assigned_union)
        if self.instance.pk:
            unions = TradeUnion.objects.filter(pk=self.instance.trade_union_id) | unions
        self.fields["trade_union"].queryset = unions.distinct()
        self.apply_tailwind()

    def sections(self):
        for title, names in SECTIONS:
            yield title, [self[name] for name in names]

    def clean_interview_date(self):
        value = self.cleaned_data.get("interview_date")
        if value and value > timezone.localdate():
            raise forms.ValidationError("The interview date cannot be in the future.")
        return value

    def clean(self):
        data = super().clean()
        total, pwd = data.get("total_members"), data.get("pwd_members")
        youth, youth_pwd = data.get("youth_members"), data.get("youth_pwd_members")
        if total is not None and pwd is not None and pwd > total:
            self.add_error("pwd_members", "PWDs cannot be more than total members.")
        if total is not None and youth is not None and youth > total:
            self.add_error("youth_members", "Youth members cannot be more than total members.")
        if youth is not None and youth_pwd is not None and youth_pwd > youth:
            self.add_error("youth_pwd_members", "Youth with disabilities cannot be more than youth members.")
        if pwd is not None and youth_pwd is not None and youth_pwd > pwd:
            self.add_error("youth_pwd_members", "Youth with disabilities cannot be more than total PWDs.")
        union, label = data.get("trade_union"), data.get("round_label")
        if union and label:
            clash = UnionSurvey.objects.filter(trade_union=union, round_label__iexact=label.strip())
            if self.instance.pk:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                self.add_error("round_label", "This union already has a return for this survey round. Edit that one instead.")
        return data
