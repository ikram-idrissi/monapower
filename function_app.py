"""Azure Functions Blob triggers for private MONAPOWER PDF uploads."""
import logging
import os
import json
from urllib.parse import quote, unquote, urlparse
from urllib.request import Request, urlopen

import azure.functions as func

app = func.FunctionApp()
logger = logging.getLogger(__name__)


def _calculation_response(request, calculation):
    """Run one stateless calculation; callers must provide a Function key."""
    try:
        payload = request.get_json()
        if not isinstance(payload, dict):
            raise ValueError("A JSON object is required.")
        from dashboard.calculation_engine import dashboard_metrics, project_metrics

        result = dashboard_metrics(payload) if calculation == 'dashboard' else project_metrics(payload)
        logger.info('Calculation completed; calculation=%s', calculation)
        return func.HttpResponse(
            json.dumps(result, ensure_ascii=False),
            status_code=200,
            mimetype='application/json',
        )
    except (ValueError, KeyError, TypeError) as exc:
        logger.warning(
            'Invalid calculation payload; calculation=%s error_type=%s',
            calculation, type(exc).__name__,
        )
        return func.HttpResponse(
            json.dumps({'error': 'Invalid calculation payload.'}),
            status_code=400,
            mimetype='application/json',
        )
    except Exception as exc:
        logger.error(
            'Calculation failed; calculation=%s error_type=%s',
            calculation, type(exc).__name__,
        )
        return func.HttpResponse(
            json.dumps({'error': 'Calculation failed.'}),
            status_code=500,
            mimetype='application/json',
        )


@app.route(
    route='monapower/calculations/dashboard',
    methods=['POST'],
    auth_level=func.AuthLevel.FUNCTION,
)
def calculate_dashboard(request: func.HttpRequest):
    return _calculation_response(request, 'dashboard')


@app.route(
    route='monapower/calculations/project',
    methods=['POST'],
    auth_level=func.AuthLevel.FUNCTION,
)
def calculate_project(request: func.HttpRequest):
    return _calculation_response(request, 'project')


def _process_document_blob(blob_name, content, etag):
    """Load the web stack only for PDF work, keeping indexing lightweight."""
    _load_key_vault_settings()
    # Flex indexes all decorated handlers when it imports this module. Django
    # and the MySQL driver are only needed by PDF processing, never by the
    # stateless calculation endpoints, so defer both imports until invocation.
    import django

    # The Functions Linux image doesn't ship libmysqlclient. PyMySQL provides
    # Django's MySQLdb-compatible API there; local web environments may use
    # mysqlclient instead.
    try:
        import pymysql
    except ModuleNotFoundError:
        pass
    else:
        pymysql.install_as_MySQLdb()

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'monapower.settings')
    django.setup()
    from document_processing.pipeline import process_pdf_blob

    return process_pdf_blob(blob_name, content, etag)


def _load_key_vault_settings():
    """Resolve required secrets with the Function's managed identity at runtime."""
    required = {
        'DJANGO_SECRET_KEY': 'django-secret-key',
        'DB_PASSWORD': 'db-password',
    }
    missing = [
        (setting, secret)
        for setting, secret in required.items()
        if not os.environ.get(setting)
        or os.environ[setting].startswith('@Microsoft.KeyVault(')
    ]
    if not missing:
        return

    from azure.identity import DefaultAzureCredential

    vault_url = os.environ.get(
        'AZURE_KEY_VAULT_URL',
        'https://monapowerkv-ae26.vault.azure.net',
    ).rstrip('/')
    credential = DefaultAzureCredential()
    try:
        token = credential.get_token('https://vault.azure.net/.default')
        for setting, secret_name in missing:
            request = Request(
                f'{vault_url}/secrets/{quote(secret_name, safe="")}?api-version=7.4',
                headers={'Authorization': f'Bearer {token.token}'},
            )
            with urlopen(request, timeout=20) as response:
                payload = json.loads(response.read())
            secret_value = payload.get('value')
            if not isinstance(secret_value, str) or not secret_value:
                raise RuntimeError('Required Key Vault secret is unavailable.')
            os.environ[setting] = secret_value
    except Exception as exc:
        # Keep credentials and response bodies out of logs and surfaced errors.
        http_status = getattr(exc, 'code', None)
        service_error_code = ''
        service_error_category = 'unknown'
        if http_status:
            try:
                error_body = json.loads(exc.read())
                service_error = error_body.get('error', {})
                service_error_code = service_error.get('code', '')
                description = str(service_error.get('message', '')).casefold()
                if any(term in description for term in (
                    'client address', 'firewall', 'network',
                    'not from an allowed', 'trusted service',
                )):
                    service_error_category = 'network'
                elif any(term in description for term in (
                    'secrets get permission', 'role assignment',
                    'not authorized to perform action',
                )):
                    service_error_category = 'rbac'
            except Exception:
                pass
        logger.error(
            'Managed identity secret retrieval failed; error_type=%s '
            'http_status=%s service_error_code=%s category=%s',
            type(exc).__name__, http_status or 'n/a',
            service_error_code or 'n/a', service_error_category,
        )
        raise RuntimeError('Required runtime configuration is unavailable.') from None


def _handle_blob(trigger_blob, path_prefix):
    container = os.environ.get('AZURE_STORAGE_CONTAINER', 'media')
    # Blob path placeholders are not separate Python parameters in the v2
    # decorator model; InputStream.name is the source of the triggering name.
    blob_file_name = trigger_blob.name.replace('\\', '/').rsplit('/', 1)[-1]
    blob_name = f'{path_prefix}/{blob_file_name}'.lstrip('/')
    content = trigger_blob.read()
    etag = ''
    try:
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobServiceClient

        account = os.environ['AZURE_STORAGE_ACCOUNT_NAME']
        service = BlobServiceClient(
            f'https://{account}.blob.core.windows.net',
            credential=DefaultAzureCredential(),
        )
        etag = service.get_blob_client(container, blob_name).get_blob_properties().etag or ''
    except Exception as exc:
        logger.error('Could not read Blob metadata; error_type=%s', type(exc).__name__)
        raise
    logger.info('Received document event; blob_path=%s', blob_name)
    _process_document_blob(blob_name, content, etag)


@app.blob_trigger(
    arg_name='trigger_blob',
    path='%AZURE_STORAGE_CONTAINER%/documents/incoming/{name}',
    connection='MONAPOWER_DOCUMENT_STORAGE',
    source='EventGrid',
)
def analyze_uploaded_document(trigger_blob: func.InputStream):
    _handle_blob(trigger_blob, 'documents/incoming')


@app.blob_trigger(
    arg_name='trigger_blob',
    path='%AZURE_STORAGE_CONTAINER%/finance/decomptes/{name}',
    connection='MONAPOWER_DOCUMENT_STORAGE',
    source='EventGrid',
)
def analyze_decompte_document(trigger_blob: func.InputStream):
    _handle_blob(trigger_blob, 'finance/decomptes')


@app.event_grid_trigger(arg_name='event')
def process_pdf_event(event: func.EventGridEvent):
    """Download matching BlobCreated events with managed identity and process them."""
    if event.event_type != 'Microsoft.Storage.BlobCreated':
        return

    payload = event.get_json()
    blob_url = payload.get('url', '') if isinstance(payload, dict) else ''
    parsed = urlparse(blob_url)
    if parsed.scheme != 'https' or not parsed.hostname or not parsed.hostname.endswith('.blob.core.windows.net'):
        logger.warning('Ignoring BlobCreated event with an unsupported storage URL.')
        return

    account_name = parsed.hostname.split('.', 1)[0]
    expected_account = os.environ.get('AZURE_STORAGE_ACCOUNT_NAME', '').strip().lower()
    path = unquote(parsed.path).lstrip('/')
    container, separator, blob_name = path.partition('/')
    expected_container = os.environ.get('AZURE_STORAGE_CONTAINER', 'media').strip()
    if (
        not separator
        or account_name.lower() != expected_account
        or container != expected_container
        or not blob_name.startswith(('documents/incoming/', 'finance/decomptes/'))
        or not blob_name.lower().endswith('.pdf')
    ):
        logger.info('Ignoring BlobCreated event outside the MONAPOWER PDF paths.')
        return

    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import BlobServiceClient

    service = BlobServiceClient(
        f'https://{account_name}.blob.core.windows.net',
        credential=DefaultAzureCredential(),
    )
    blob = service.get_blob_client(container=container, blob=blob_name)
    properties = blob.get_blob_properties()
    content = blob.download_blob().readall()
    logger.info('Received MONAPOWER PDF event; event_id=%s', event.id)
    record_id = _process_document_blob(blob_name, content, properties.etag or '')
    if record_id is not None:
        from document_processing.models import DocumentRecord

        saved_record = DocumentRecord.objects.only(
            'processing_status', 'review_status'
        ).get(pk=record_id)
        logger.info(
            'MONAPOWER PDF persistence verified; record_id=%s '
            'processing_status=%s review_status=%s',
            record_id, saved_record.processing_status, saved_record.review_status,
        )
