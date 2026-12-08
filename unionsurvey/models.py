from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from workers.choices import PROVINCE_CHOICES
from workers.models import TradeUnion

YES_NO_CHOICES = [("yes", "Yes"), ("no", "No")]


class UnionSurvey(TimeStampedModel):
    """Union-level (global) statistics collected from one trade union in one survey round."""

    trade_union = models.ForeignKey(TradeUnion, on_delete=models.PROTECT, related_name="surveys")
    round_label = models.CharField(
        max_length=60,
        default="Baseline 2026",
        help_text="Survey round, e.g. Baseline 2026 or Follow-up 2027. Each union has one return per round.",
    )
    interview_date = models.DateField(null=True, blank=True)
    province = models.CharField(max_length=40, choices=PROVINCE_CHOICES, blank=True)
    respondent_name = models.CharField(max_length=160, blank=True)
    respondent_position = models.CharField(max_length=160, blank=True)

    # Section B: membership
    total_members = models.PositiveIntegerField(null=True, blank=True)
    male_members = models.PositiveIntegerField(null=True, blank=True)
    female_members = models.PositiveIntegerField(null=True, blank=True)
    pwd_members = models.PositiveIntegerField("Persons with disabilities (PWDs)", null=True, blank=True)
    male_pwd_members = models.PositiveIntegerField("Male PWDs", null=True, blank=True)
    female_pwd_members = models.PositiveIntegerField("Female PWDs", null=True, blank=True)
    youth_members = models.PositiveIntegerField("Youth members (18-35 years)", null=True, blank=True)
    male_youth_members = models.PositiveIntegerField("Male youth (optional)", null=True, blank=True)
    female_youth_members = models.PositiveIntegerField("Female youth (optional)", null=True, blank=True)
    youth_pwd_members = models.PositiveIntegerField("Youth with disabilities", null=True, blank=True)

    records_pwd = models.CharField(
        "Does the union maintain records identifying members with disabilities?",
        max_length=3, choices=YES_NO_CHOICES, blank=True,
    )
    pwd_records_collection = models.TextField("How is this information collected?", blank=True)
    has_disaggregated_database = models.CharField(
        "Disability-disaggregated membership database?", max_length=3, choices=YES_NO_CHOICES, blank=True
    )
    database_regularly_updated = models.CharField(
        "Is the database regularly updated?", max_length=3, choices=YES_NO_CHOICES, blank=True
    )

    # Section C: representation and leadership (PWDs in leadership)
    leaders_national_executive = models.PositiveIntegerField("National Executive", null=True, blank=True)
    leaders_provincial = models.PositiveIntegerField("Provincial Leadership", null=True, blank=True)
    leaders_branch = models.PositiveIntegerField("Branch Leadership", null=True, blank=True)
    leaders_shop_stewards = models.PositiveIntegerField("Shop Stewards", null=True, blank=True)
    leaders_committees = models.PositiveIntegerField("Committees", null=True, blank=True)

    has_disability_committee = models.CharField("Disability Committee?", max_length=3, choices=YES_NO_CHOICES, blank=True)
    has_focal_person = models.CharField("Disability Focal Person?", max_length=3, choices=YES_NO_CHOICES, blank=True)
    has_disability_policy = models.CharField("Disability Policy?", max_length=3, choices=YES_NO_CHOICES, blank=True)
    has_action_plan = models.CharField("Disability Action Plan?", max_length=3, choices=YES_NO_CHOICES, blank=True)

    # Section D: workplace inclusion
    monitors_accessibility = models.CharField(
        "Does the union monitor workplace accessibility?", max_length=3, choices=YES_NO_CHOICES, blank=True
    )
    issues_reported = models.TextField("Disability-related workplace issues commonly reported", blank=True)
    issues_addressed = models.TextField("How are these issues addressed?", blank=True)

    # Section E: recommendations
    main_barriers = models.TextField("Main barriers to disability inclusion in the sector", blank=True)
    support_required = models.TextField("Support the union requires to strengthen disability inclusion", blank=True)
    recommendations = models.TextField("Recommendations to improve disability inclusion", blank=True)
    additional_notes = models.TextField("Additional notes / notes for interviewer", blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_union_surveys"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="updated_union_surveys"
    )

    class Meta:
        ordering = ["round_label", "trade_union__name"]
        constraints = [
            models.UniqueConstraint(fields=["trade_union", "round_label"], name="unique_union_survey_per_round")
        ]
        verbose_name = "Union survey return"

    def __str__(self) -> str:
        return f"{self.trade_union.name} - {self.round_label}"

    @property
    def leaders_total(self):
        values = [
            self.leaders_national_executive, self.leaders_provincial, self.leaders_branch,
            self.leaders_shop_stewards, self.leaders_committees,
        ]
        given = [v for v in values if v is not None]
        return sum(given) if given else None

    @property
    def pwd_percentage(self):
        if self.total_members and self.pwd_members is not None:
            return round(self.pwd_members * 100 / self.total_members, 2)
        return None

    def data_warnings(self) -> list[str]:
        """Consistency checks. These are advisory: unions' returns are saved as reported."""
        w = []
        if None not in (self.total_members, self.male_members, self.female_members):
            if self.male_members + self.female_members != self.total_members:
                w.append(
                    f"Male ({self.male_members:,}) + female ({self.female_members:,}) = "
                    f"{self.male_members + self.female_members:,}, which does not equal total members ({self.total_members:,})."
                )
        if None not in (self.pwd_members, self.male_pwd_members, self.female_pwd_members):
            if self.male_pwd_members + self.female_pwd_members != self.pwd_members:
                w.append(
                    f"Male PWDs ({self.male_pwd_members}) + female PWDs ({self.female_pwd_members}) does not equal "
                    f"total PWDs ({self.pwd_members})."
                )
        if None not in (self.youth_members, self.male_youth_members, self.female_youth_members):
            if self.male_youth_members + self.female_youth_members != self.youth_members:
                w.append("Male youth + female youth does not equal total youth members.")
        if self.pwd_members is not None and self.leaders_total is not None and self.leaders_total > self.pwd_members:
            w.append(
                f"PWDs in leadership positions ({self.leaders_total}) exceed the total number of PWDs ({self.pwd_members}). "
                "A person holding several positions may be counted more than once; please confirm."
            )
        if self.records_pwd == "no" and self.pwd_members:
            w.append("The union says it keeps no PWD records but reports a number of PWDs; please confirm the source.")
        return w
