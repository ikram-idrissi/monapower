"""Insert a realistic, clearly identified and repeatable MONAPOWER demo dataset.

Safe by default: use --execute to write. Existing rows are never updated or
deleted. All demo references use the reserved DEMO-MP26 namespace.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from dashboard.models import Notification
from finance.models import ChiffreAffaire, Decompte, Expense
from projects.models import Project, Tender, add_months


PREFIX = "DEMO-MP26"
MARKER = "[DÉMONSTRATION]"

# secteur, nom, organisme/client, budget DH, durée mois, début (jours avant),
# avancement %, responsable, statut
PROJECTS = [
    ("Bâtiment", "Centre administratif Al Amal", "Commune de Salé", 8_400_000, 24, 520, 82, "Nadia El Mansouri", "en_cours"),
    ("Bâtiment", "École primaire Ibn Battouta", "Direction provinciale de l'Éducation", 3_250_000, 18, 690, 100, "Yassine Berrada", "termine"),
    ("Bâtiment", "Centre de santé Hay Riad", "Ministère de la Santé", 5_600_000, 24, 300, 48, "Salma Idrissi", "en_cours"),
    ("Routes", "Voirie et assainissement — tranche Nord", "Commune de Kénitra", 6_800_000, 12, 420, 77, "Omar Alaoui", "en_cours"),
    ("Routes", "Réhabilitation de la route provinciale RP-4021", "Conseil provincial de Khémisset", 4_750_000, 15, 720, 100, "Imane Chraibi", "termine"),
    ("Infrastructures", "Ouvrage d'art sur l'oued Sebou", "Direction régionale de l'Équipement", 12_500_000, 30, 260, 36, "Hamza Tazi", "en_cours"),
    ("Électricité", "Éclairage public LED — quartier Al Qods", "Commune de Témara", 2_150_000, 12, 340, 91, "Kawtar Lahlou", "en_cours"),
    ("Électricité", "Extension du réseau moyenne tension", "ONEE — Branche Électricité", 7_300_000, 12, 510, 68, "Rachid Benali", "en_cours"),
    ("Eau", "Renforcement de l'adduction d'eau potable", "ONEE — Branche Eau", 9_100_000, 24, 610, 86, "Meryem Fassi", "en_cours"),
    ("Assainissement", "Collecteur des eaux usées — secteur Est", "Régie autonome de distribution", 5_450_000, 18, 380, 72, "Adil Naciri", "en_cours"),
    ("Travaux publics", "Aménagement de la place centrale", "Commune de Meknès", 3_900_000, 18, 240, 42, "Hajar Amrani", "en_cours"),
    ("Travaux publics", "Protection contre les crues — secteur aval", "Agence du bassin hydraulique", 6_250_000, 24, 440, 79, "Mehdi Lahlou", "en_cours"),
    ("Rénovation", "Rénovation de la médiathèque municipale", "Commune de Rabat", 2_850_000, 12, 150, 55, "Sanae El Fadili", "en_cours"),
    ("Aménagement", "Parc urbain et espaces verts Al Wifaq", "Commune de Mohammedia", 3_450_000, 18, 90, 28, "Ayoub Kabbaj", "en_cours"),
    ("Rénovation", "Mise à niveau du marché couvert", "Commune de Fès", 4_100_000, 18, 360, 83, "Lina Benjelloun", "en_cours"),
]

EXPENSE_LINES = [
    ("main_oeuvre", "Équipe chantier"),
    ("beton", "Béton et agrégats"),
    ("materiel", "Matériaux et fournitures"),
    ("transport", "Transport et logistique"),
]


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


class Command(BaseCommand):
    help = "Crée des exemples MONAPOWER identifiés DEMO-MP26 (sans écraser de données)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--execute", action="store_true",
            help="Confirme les insertions. Sans cette option, la commande reste en lecture seule.",
        )

    def handle(self, *args, **options):
        if not options["execute"]:
            self.stdout.write(self.style.WARNING(
                "Aucune écriture effectuée. Relancez avec --execute pour insérer le jeu de démonstration."
            ))
            self.stdout.write("Références prévues : DEMO-MP26-P01 à P15, 25 appels d'offres, "
                              "dépenses, décomptes, chiffre d'affaires et notifications.")
            return

        today = date.today()
        tender_refs = [f"{PREFIX}-AO-{i:02d}" for i in range(1, 26)]
        project_refs = [f"{PREFIX}-P{i:02d}" for i in range(1, len(PROJECTS) + 1)]
        self._check_reference_collisions(tender_refs, Tender, "objet")
        self._check_reference_collisions(project_refs, Project, "objet")

        created = {"appels d'offres": 0, "projets": 0, "décomptes": 0,
                   "dépenses": 0, "notifications": 0, "chiffres d'affaires": 0}

        with transaction.atomic():
            project_by_ref = {}
            for i, row in enumerate(PROJECTS, start=1):
                sector, name, client, budget, duration, start_days, progress, leader, status = row
                tender_ref = tender_refs[i - 1]
                tender, made = Tender.objects.get_or_create(
                    reference=tender_ref,
                    defaults={
                        "entreprise": "MONAPOWER" if i % 4 else "MOURAD",
                        "objet": f"{MARKER} {sector} — {name}",
                        "organisme": client,
                        "estimation": money(budget),
                        "montant_propose": money(budget * (0.96 + (i % 4) * 0.01)),
                        "mode_selection": "moins_disant" if i % 2 else "mieux_disant",
                        "date_soumission": today - timedelta(days=start_days + 35),
                        "date_limite": today - timedelta(days=start_days + 5),
                        "caution_provisoire": money(budget * Decimal("0.01")),
                        "caution_definitive": money(budget * Decimal("0.03")),
                        "statut": "accepte",
                        "caution_definitive_preparee": True,
                        "caution_provisoire_recuperee": True,
                    },
                )
                created["appels d'offres"] += int(made)
                if not tender.objet.startswith(MARKER):
                    raise CommandError(f"Collision détectée sur la référence réservée {tender_ref}; aucune donnée n'a été modifiée.")

                project_ref = project_refs[i - 1]
                start_date = today - timedelta(days=start_days)
                project, made = Project.objects.get_or_create(
                    reference=project_ref,
                    defaults={
                        "tender": tender,
                        "objet": f"{MARKER} {sector} — {name}. Exemple fictif pour démonstration.",
                        "maitre_ouvrage": client,
                        "responsable": leader,
                        "avancement": money(progress),
                        "date_commencement": start_date,
                        "duree_mois": duration,
                        "montant_marche": money(budget),
                        "duree_decompte_mois": 3,
                        "statut": status,
                    },
                )
                created["projets"] += int(made)
                if not project.objet.startswith(MARKER):
                    raise CommandError(f"Collision détectée sur la référence réservée {project_ref}; aucune donnée n'a été modifiée.")
                project_by_ref[project_ref] = project

            # Standalone opportunities provide a varied tender pipeline.
            for i in range(16, 26):
                pending = i <= 21
                n = i - 15
                ref = tender_refs[i - 1]
                budget = 1_200_000 + n * 375_000
                tender, made = Tender.objects.get_or_create(
                    reference=ref,
                    defaults={
                        "entreprise": "MOURAD" if n % 3 == 0 else "MONAPOWER",
                        "objet": f"{MARKER} Opportunité {n:02d} — {['réseau d’eau', 'voirie communale', 'bâtiment scolaire', 'éclairage public'][n % 4]}",
                        "organisme": ["Commune de Sidi Slimane", "Direction régionale de l'Équipement", "ONEE", "Conseil provincial de Taza"][n % 4],
                        "estimation": money(budget),
                        "montant_propose": money(budget * Decimal("0.98")),
                        "mode_selection": "moins_disant" if n % 2 else "mieux_disant",
                        "date_soumission": today - timedelta(days=10 + n),
                        "date_limite": today + timedelta(days=5 + (n % 4) * 7) if pending else today - timedelta(days=60 + n),
                        "caution_provisoire": money(budget * Decimal("0.01")),
                        "caution_definitive": money(budget * Decimal("0.03")),
                        "statut": "en_attente" if pending else "refuse",
                        "caution_provisoire_recuperee": not pending,
                    },
                )
                created["appels d'offres"] += int(made)
                if not tender.objet.startswith(MARKER):
                    raise CommandError(f"Collision détectée sur la référence réservée {ref}; aucune donnée n'a été modifiée.")

            revenue_by_year = {"MONAPOWER": {}, "MOURAD": {}}
            for i, row in enumerate(PROJECTS, start=1):
                project = project_by_ref[project_refs[i - 1]]
                contract = money(project.montant_marche)
                progress = Decimal(project.avancement or 0) / Decimal("100")
                status = project.statut
                elapsed_months = max(
                    1,
                    (today.year - project.date_commencement.year) * 12
                    + today.month - project.date_commencement.month
                    - (today.day < project.date_commencement.day),
                )
                statement_count = min(3, max(1, elapsed_months // 3))
                # Cumulative certified statements remain below contract value.
                fractions = [Decimal("0.30"), Decimal("0.58"),
                             min(Decimal("0.94"), max(Decimal("0.68"), progress * Decimal("0.92")))][:statement_count]
                if statement_count == 1:
                    fractions[0] = min(Decimal("0.94"), max(Decimal("0.12"), progress * Decimal("0.90")))
                elif statement_count == 2:
                    fractions[1] = min(Decimal("0.94"), max(fractions[0], progress * Decimal("0.90")))
                for number, fraction in enumerate(fractions, start=1):
                    period_start = add_months(project.date_commencement, (number - 1) * 3)
                    period_end = min(add_months(project.date_commencement, number * 3), today)
                    statement, made = Decompte.objects.get_or_create(
                        project=project, numero=number,
                        defaults={
                            "date_debut": period_start,
                            "date_fin": period_end,
                            "montant_cumule": money(contract * fraction),
                            "revision_prix": money(contract * Decimal("0.001") if number == 3 else 0),
                            "penalite_retard": money(contract * Decimal("0.002") if status == "en_cours" and project.date_reception_provisoire < today else 0),
                            "facture_envoyee": number < statement_count or (number == statement_count and i % 2 == 0),
                        },
                    )
                    created["décomptes"] += int(made)

                latest_statement = project.decomptes.order_by("-numero").first()
                total_certified = latest_statement.montant_cumule if latest_statement else Decimal("0")
                cost_ratio = Decimal("0.42") + Decimal((i % 4) * 3) / Decimal("100")
                total_cost = money(total_certified * cost_ratio)
                for j, (category, label) in enumerate(EXPENSE_LINES):
                    description = f"{PREFIX} — {label} — tranche {j + 1}"
                    _, made = Expense.objects.get_or_create(
                        project=project, description=description,
                        defaults={
                            "categorie": category,
                            "montant": money(total_cost / Decimal("4")),
                            "date_depense": max(project.date_commencement, add_months(today, -min(j, 3))),
                        },
                    )
                    created["dépenses"] += int(made)

                entreprise = project.tender.entreprise
                annual = revenue_by_year[entreprise]
                year = latest_statement.date_fin.year if latest_statement else today.year
                annual[year] = annual.get(year, Decimal("0")) + total_certified

                latest_invoice = project.decomptes.order_by("-numero").first()
                unbilled = project.decomptes.filter(facture_envoyee=False).order_by("-numero").first()
                if unbilled:
                    self._notification(
                        created, type_notification="facture_decompte",
                        message=f"{MARKER} Facture à préparer — décompte n°{unbilled.numero} du projet {project.reference}.",
                        due=today + timedelta(days=(i % 9) - 4), project=project, decompte=unbilled,
                    )
                elif latest_invoice:
                    self._notification(
                        created, type_notification="paiement_en_attente",
                        message=f"{MARKER} Suivi de démonstration : règlement à vérifier — décompte n°{latest_invoice.numero} du projet {project.reference}.",
                        due=today + timedelta(days=(i % 9) - 4), project=project, decompte=latest_invoice,
                    )
                if project.statut == "en_cours" and project.date_reception_provisoire < today:
                    self._notification(
                        created, type_notification="retard_projet",
                        message=f"{MARKER} Échéance prévisionnelle dépassée : projet {project.reference}.",
                        due=project.date_reception_provisoire, project=project,
                    )

            for entreprise, years in revenue_by_year.items():
                for year, amount in years.items():
                    _, made = ChiffreAffaire.objects.get_or_create(
                        entreprise=entreprise, annee=year,
                        defaults={"montant": money(amount)},
                    )
                    created["chiffres d'affaires"] += int(made)

            for tender in Tender.objects.filter(reference__in=tender_refs[15:21]):
                if tender.date_limite:
                    self._notification(
                        created, type_notification="appel_offres",
                        message=f"{MARKER} Date limite de remise de l'appel d'offres {tender.reference}.",
                        due=tender.date_limite, tender=tender,
                    )

        self.stdout.write(self.style.SUCCESS(
            "Jeu de démonstration inséré sans mise à jour ni suppression : " +
            ", ".join(f"{count} {name}" for name, count in created.items())
        ))

    @staticmethod
    def _check_reference_collisions(references, model, object_field):
        for row in model.objects.filter(reference__in=references).only("reference", object_field):
            if not getattr(row, object_field).startswith(MARKER):
                raise CommandError(
                    f"La référence {row.reference} existe déjà sans marqueur de démonstration. "
                    "Aucune écriture n'a été effectuée."
                )

    @staticmethod
    def _notification(created, *, type_notification, message, due, project=None, decompte=None, tender=None):
        if Notification.objects.filter(message=message).exists():
            return
        Notification.objects.create(
            type_notification=type_notification, message=message, date_echeance=due,
            project=project, decompte=decompte, tender=tender, is_read=False,
        )
        created["notifications"] += 1
