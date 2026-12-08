from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from users.models import User
from workers.models import TradeUnion

from .forms import UnionSurveyForm
from .models import UnionSurvey
from .views import build_summary, filter_surveys_for_user


class UnionSurveyTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="adm", password="pw", role=User.ROLE_SYSTEM_ADMIN)
        self.u1 = TradeUnion.objects.create(name="UNION ONE")
        self.u2 = TradeUnion.objects.create(name="UNION TWO")
        self.focal = User.objects.create_user(
            username="focal", password="pw", role=User.ROLE_UNION_FOCAL, assigned_union="union one"
        )

    def test_warnings_for_inconsistent_figures(self):
        s = UnionSurvey(trade_union=self.u1, total_members=100, male_members=30, female_members=30,
                        pwd_members=2, leaders_branch=5)
        text = " ".join(s.data_warnings())
        self.assertIn("does not equal total members", text)
        self.assertIn("exceed the total number of PWDs", text)

    def test_form_blocks_impossible_numbers_and_duplicates(self):
        form = UnionSurveyForm(data={"trade_union": self.u1.pk, "round_label": "Baseline 2026",
                                     "total_members": 10, "pwd_members": 11}, user=self.admin)
        self.assertFalse(form.is_valid())
        self.assertIn("pwd_members", form.errors)
        UnionSurvey.objects.create(trade_union=self.u1, round_label="Baseline 2026")
        dup = UnionSurveyForm(data={"trade_union": self.u1.pk, "round_label": "baseline 2026"}, user=self.admin)
        self.assertFalse(dup.is_valid())
        self.assertIn("round_label", dup.errors)

    def test_focal_person_only_sees_own_union(self):
        a = UnionSurvey.objects.create(trade_union=self.u1)
        b = UnionSurvey.objects.create(trade_union=self.u2, round_label="Other")
        visible = filter_surveys_for_user(UnionSurvey.objects.all(), self.focal)
        self.assertIn(a, visible)
        self.assertNotIn(b, visible)
        form = UnionSurveyForm(user=self.focal)
        self.assertEqual(list(form.fields["trade_union"].queryset), [self.u1])

    def test_summary_totals(self):
        UnionSurvey.objects.create(trade_union=self.u1, total_members=100, pwd_members=4, records_pwd="yes")
        UnionSurvey.objects.create(trade_union=self.u2, total_members=300, pwd_members=2, records_pwd="no")
        totals, practices = build_summary(UnionSurvey.objects.all())
        self.assertEqual(totals["total_members"], 400)
        self.assertEqual(totals["pwd_members"], 6)
        self.assertEqual(totals["pwd_percentage"], 1.5)
        records = next(p for p in practices if p["label"].startswith("Keep records"))
        self.assertEqual((records["yes"], records["no"]), (1, 1))

    def test_pages_render_and_export(self):
        call_command("load_union_baseline")
        call_command("load_union_baseline")  # idempotent
        self.assertEqual(UnionSurvey.objects.count(), 5)
        self.client.force_login(self.admin)
        survey = UnionSurvey.objects.get(trade_union__name="NUCW")
        for name, args in [("list", []), ("summary", []), ("create", []), ("detail", [survey.pk]), ("edit", [survey.pk])]:
            response = self.client.get(reverse(f"unionsurvey:{name}", args=args))
            self.assertEqual(response.status_code, 200, name)
        csv_response = self.client.get(reverse("unionsurvey:summary"), {"export": "csv", "round": "Baseline 2026"})
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response["Content-Type"])

    def test_read_only_cannot_create(self):
        ro = User.objects.create_user(username="ro", password="pw", role=User.ROLE_READ_ONLY)
        self.client.force_login(ro)
        self.assertEqual(self.client.get(reverse("unionsurvey:create")).status_code, 403)
