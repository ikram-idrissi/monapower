"""Guarded one-time row copy from the legacy MySQL database to Azure SQL.

Dry-run is the default. This command never edits the source database and refuses
to write to a target that already has application rows.
"""
from django.apps import apps
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction


APP_LABELS = (
    'auth', 'admin', 'projects', 'finance', 'dashboard', 'document_processing'
)
EXCLUDED_MODELS = {'auth.permission'}


def copy_models(source):
    source_tables = set(connections[source].introspection.table_names())
    candidates = [
        model for app_label in APP_LABELS
        for model in apps.get_app_config(app_label).get_models()
        if f'{model._meta.app_label}.{model._meta.model_name}' not in EXCLUDED_MODELS
    ]
    required_tables = {
        'auth_user', 'auth_group', 'projects_tender', 'projects_project',
        'finance_decompte', 'finance_expense', 'finance_chiffreaffaire',
        'dashboard_notification',
    }
    missing_required = required_tables - source_tables
    if missing_required:
        raise CommandError(
            'Source database is missing expected MONAPOWER tables; refusing copy.'
        )
    # Newly introduced tables (for example document_processing) might not yet
    # exist in the legacy MySQL deployment; those rows are created by migrations.
    return [model for model in candidates if model._meta.db_table in source_tables]


class Command(BaseCommand):
    help = 'Dry-run or copy existing MONAPOWER rows from MySQL into an empty Azure SQL database.'

    def add_arguments(self, parser):
        parser.add_argument('--source', default='legacy_mysql')
        parser.add_argument('--target', default='default')
        parser.add_argument(
            '--execute', action='store_true',
            help='Actually copy rows. Requires an empty target and verified backup.',
        )
        parser.add_argument(
            '--backup-verified', action='store_true',
            help='Explicitly attest that a restorable source backup was verified.',
        )
        parser.add_argument(
            '--verify', action='store_true',
            help='Read-only compare source and target row counts after a copy.',
        )

    def handle(self, *args, **options):
        source, target = options['source'], options['target']
        if source not in connections or target not in connections:
            raise CommandError(
                'Configure both source and target database aliases in the one-off migration environment.'
            )
        if connections[target].settings_dict['ENGINE'] != 'mssql':
            raise CommandError('The target alias must use mssql-django.')
        models = copy_models(source)
        source_counts = {
            model._meta.label: model._default_manager.using(source).count()
            for model in models
        }
        target_counts = {
            model._meta.label: model._default_manager.using(target).count()
            for model in models
        }
        self.stdout.write('Source rows: ' + ', '.join(f'{k}={v}' for k, v in source_counts.items()))
        self.stdout.write('Target rows: ' + ', '.join(f'{k}={v}' for k, v in target_counts.items()))

        if options['verify']:
            differences = {
                label: (source_counts[label], target_counts[label])
                for label in source_counts
                if source_counts[label] != target_counts[label]
            }
            if differences:
                details = ', '.join(
                    f'{label}: source={source_count}, target={target_count}'
                    for label, (source_count, target_count) in differences.items()
                )
                raise CommandError('Row-count verification failed: ' + details)
            self.stdout.write(self.style.SUCCESS(
                'Read-only row-count verification passed for all included models.'
            ))
            return

        occupied = {label: count for label, count in target_counts.items() if count}
        if occupied:
            raise CommandError(
                'Target contains application/auth rows; refusing to overwrite or merge them. '
                'Resolve conflicts in a reviewed migration plan first.'
            )
        if not options['execute']:
            self.stdout.write(self.style.WARNING(
                'Dry-run only. Review backups and counts, then pass --execute in the approved migration job.'
            ))
            return

        if not options['backup_verified']:
            raise CommandError(
                'Refusing to copy without --backup-verified. Verify that a restorable '
                'source backup exists before the approved copy window.'
            )

        if not source_counts or not any(source_counts.values()):
            raise CommandError('Source contains no rows to copy; refusing an empty cutover.')

        # Django fixtures preserve primary keys and password hashes. Blob files
        # remain in the shared private container; only their existing path names
        # are copied with the relational rows.
        with transaction.atomic(using=target):
            deferred_m2m = []
            for model in models:
                objects = model._default_manager.using(source).order_by(model._meta.pk.name).iterator()
                fixture = serializers.serialize(
                    'json', objects, use_natural_foreign_keys=True,
                    use_natural_primary_keys=True,
                )
                if fixture == '[]':
                    continue
                for item in serializers.deserialize('json', fixture, using=target):
                    # Save all rows before applying M2M relations. This handles
                    # the circular auth.User <-> auth.Group relation safely.
                    item.save(using=target, save_m2m=False)
                    if item.m2m_data:
                        deferred_m2m.append(item)

            for item in deferred_m2m:
                for accessor_name, object_list in item.m2m_data.items():
                    getattr(item.object, accessor_name).db_manager(target).set(object_list)
                item.m2m_data = None

        self.stdout.write(self.style.SUCCESS(
            'Copy completed. Run with --verify to compare row counts before any traffic cutover.'
        ))
