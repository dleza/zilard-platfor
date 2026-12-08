"""Load the baseline returns received so far (transcribed from the completed questionnaires).

Safe to run more than once: existing returns for the same union and round are left untouched
unless --update is given.
"""
import datetime

from django.core.management.base import BaseCommand
from django.db.models import Q

from unionsurvey.models import UnionSurvey
from workers.models import TradeUnion

ROUND = "Baseline 2026"

RETURNS = [
    dict(
        union=("ZUNMO", "Zambia Union of Nurses and Midwives Organisation"),
        interview_date=None, province="",
        total_members=16869, male_members=2698, female_members=4050,
        youth_members=10121,
        records_pwd="no", has_disaggregated_database="no", database_regularly_updated="no",
        pwd_records_collection="",
        leaders_national_executive=0, leaders_provincial=0, leaders_branch=0, leaders_shop_stewards=0, leaders_committees=0,
        has_disability_committee="no", has_focal_person="no", has_disability_policy="no", has_action_plan="no",
        monitors_accessibility="no",
        issues_reported="No data", issues_addressed="Not applicable",
        main_barriers="No noted barrier",
        support_required="More information on disability disaggregated will be of help.",
        recommendations="People to be employed according to their capabilities.",
        additional_notes="It's nice that the survey has been done and this will help identify issues related to persons with disabilities and how best they can be addressed in the workplace.",
    ),
    dict(
        union=("NUCW", "National Union of Communication Workers"),
        interview_date=datetime.date(2026, 8, 5), province="Copperbelt",
        total_members=789, male_members=522, female_members=263,
        pwd_members=5, male_pwd_members=3, female_pwd_members=3,
        youth_members=47, youth_pwd_members=2,
        records_pwd="yes",
        pwd_records_collection="Information is usually collected from every Human Capital Department of each individual Company and this is usually shared every month through a report that is generated.",
        has_disaggregated_database="yes", database_regularly_updated="yes",
        leaders_national_executive=0, leaders_provincial=0, leaders_branch=0, leaders_shop_stewards=0, leaders_committees=1,
        has_disability_committee="no", has_focal_person="no", has_disability_policy="yes", has_action_plan="no",
        monitors_accessibility="yes",
        issues_reported="Marginalized and not being recognised",
        issues_addressed="Through the Union representative and then escalated to top management",
        main_barriers=("a) The sector has not created office spaces that can be used by people living with disability.\n"
                       "b) The sector does not have furniture and tools which can create a conducive environment for people living with disabilities.\n"
                       "c) The sector seems to segregate when offering employment."),
        support_required="Financial support to allow the union go round offices so as to sensitize employees and management on the importance of including people living with disabilities.",
        recommendations="More sensitization to the general membership across the country, work with the labour office to enforce laws that speak into the inclusion of disabled people in employment.",
        additional_notes="The sector has not been so inclusive when it comes to recruitment of staff. We hope with the help of institutions like yours in trying to sensitize general membership, perception will change and everyone will be given equal opportunity.",
    ),
    dict(
        union=("ZRAAWU", "Zambia Revenue Authority and Allied Workers Union"),
        interview_date=datetime.date(2026, 7, 16), province="Lusaka",
        total_members=2191, male_members=1215, female_members=976,
        pwd_members=6, male_pwd_members=6, female_pwd_members=0,
        youth_members=1114, youth_pwd_members=2,
        records_pwd="yes", pwd_records_collection="Through the HR Department",
        has_disaggregated_database="no", database_regularly_updated="no",
        leaders_national_executive=0, leaders_provincial=0, leaders_branch=0, leaders_shop_stewards=0, leaders_committees=0,
        has_disability_committee="no", has_focal_person="no", has_disability_policy="no", has_action_plan="no",
        monitors_accessibility="yes",
        issues_reported="Access to some office spaces and issues to do with convenience rooms",
        issues_addressed="Through engagements with Human Resources and Administration departments, these provisions are put in place",
        main_barriers="",
        support_required="Financial support so that all offices are easily accessible for them. Such financial support can help put in place infrastructure such as automated lifts in offices with more than one floor.",
        recommendations="Setting up job profiles that can be done by PWDs without struggling. For those doing physical inspection, purchasing of machinery and equipment that can allow them to carry out such functions with ease.",
    ),
    dict(
        union=("AAWUZA", "Airways and Allied Workers Union of Zambia"),
        interview_date=datetime.date(2026, 8, 5), province="Lusaka",
        total_members=350, male_members=250, female_members=100,
        pwd_members=2, male_pwd_members=1, female_pwd_members=1,
        youth_members=245,
        records_pwd="", has_disaggregated_database="no", database_regularly_updated="no",
        leaders_national_executive=9, leaders_provincial=0, leaders_branch=23, leaders_shop_stewards=8, leaders_committees=6,
        has_disability_committee="", has_focal_person="no", has_disability_policy="no", has_action_plan="no",
        monitors_accessibility="no",
    ),
    dict(
        union=("UTDAWUZ", "United Truck Drivers and Allied Workers Union of Zambia"),
        interview_date=datetime.date(2026, 7, 24), province="Lusaka",
        total_members=1600, male_members=1400, female_members=200,
        pwd_members=0, male_pwd_members=0, female_pwd_members=0,
        youth_members=1100, youth_pwd_members=0,
        records_pwd="yes", pwd_records_collection="The information is collected through our branch committees.",
        has_disaggregated_database="yes", database_regularly_updated="yes",
        leaders_national_executive=0, leaders_provincial=0, leaders_branch=0, leaders_shop_stewards=0, leaders_committees=0,
        has_disability_committee="no", has_focal_person="no", has_disability_policy="no", has_action_plan="no",
        monitors_accessibility="yes",
        issues_reported="None",
        issues_addressed="We have not addressed any because we don't have any disabled person in the transport industry.",
        main_barriers=("1. The transport industry needs physically fit persons.\n"
                       "2. A disabled person cannot climb on top of a high load to tie the tarpaulins.\n"
                       "3. A disabled person cannot climb into a heavy duty vehicle."),
        support_required="None", recommendations="In this industry there is none.",
    ),
]


class Command(BaseCommand):
    help = "Load the union baseline returns received so far."

    def add_arguments(self, parser):
        parser.add_argument("--update", action="store_true", help="Overwrite returns that already exist.")

    def handle(self, *args, **options):
        for data in RETURNS:
            data = dict(data)
            short, full = data.pop("union")
            union = TradeUnion.objects.filter(Q(name__iexact=short) | Q(name__iexact=full) | Q(full_name__iexact=full)).first()
            if not union:
                union = TradeUnion.objects.create(name=short, full_name=full)
                self.stdout.write(f"Created trade union {short}")
            survey, created = UnionSurvey.objects.get_or_create(trade_union=union, round_label=ROUND, defaults=data)
            if not created and options["update"]:
                for key, value in data.items():
                    setattr(survey, key, value)
                survey.save()
            state = "created" if created else ("updated" if options["update"] else "already present")
            self.stdout.write(f"{union.name}: {state}")
            for warning in survey.data_warnings():
                self.stdout.write(self.style.WARNING(f"   check: {warning}"))
