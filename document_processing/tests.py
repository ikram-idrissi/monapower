import json
import os
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from .forms import DocumentReviewForm
from .models import DocumentRecord
from .pipeline import _parse_ai_response, _parse_local_text, process_pdf_blob


class ExtractionValidationTests(SimpleTestCase):
    def test_local_invoice_extraction_keeps_labeled_values_and_evidence(self):
        text = (
            'Facture\nN° facture: FAC-2026-18\nDate facture: 12/01/2026\n'
            'Fournisseur: Atlas BTP\nMontant HT: 1000 MAD\nTVA: 200 MAD\n'
            'Montant TTC: 1200 MAD'
        )
        result = _parse_local_text(text)
        self.assertEqual(result['document_type'], 'invoice')
        self.assertEqual(result['fields']['invoice_number']['value'], 'FAC-2026-18')
        self.assertEqual(result['fields']['supplier']['value'], 'Atlas BTP')
        self.assertEqual(result['fields']['amount_inc_vat']['value'], '1200 MAD')
        self.assertTrue(result['requires_human_review'])
        self.assertEqual(result['extractor'], 'local_label_matcher')

    def test_value_with_verbatim_evidence_is_kept_for_review(self):
        raw = json.dumps({
            'document_type': 'invoice',
            'fields': {
                'supplier': {'value': 'Atlas BTP', 'evidence': 'Fournisseur: Atlas BTP'},
                'amount_inc_vat': {'value': '1200.00', 'evidence': 'TTC 1 200,00 MAD'},
            },
        })
        result = _parse_ai_response(
            raw, 'Facture\nFournisseur: Atlas BTP\nTTC 1 200,00 MAD'
        )
        self.assertEqual(result['document_type'], 'invoice')
        self.assertEqual(result['fields']['supplier']['value'], 'Atlas BTP')
        self.assertTrue(result['requires_human_review'])

    def test_value_without_source_evidence_is_discarded(self):
        raw = json.dumps({
            'document_type': 'decompte',
            'fields': {
                'net_amount': {'value': '9999', 'evidence': 'Total net: 9999'},
            },
        })
        result = _parse_ai_response(raw, 'Décompte sans montant lisible')
        self.assertIsNone(result['fields']['net_amount']['value'])
        self.assertEqual(result['unsupported_fields'], ['net_amount'])

    def test_unknown_document_does_not_accept_guessed_fields(self):
        result = _parse_ai_response(
            json.dumps({'document_type': 'other', 'fields': {'total': {'value': '100', 'evidence': '100'}}}),
            '100',
        )
        self.assertEqual(result['document_type'], 'unknown')
        self.assertEqual(result['fields'], {})


class HumanReviewFormTests(SimpleTestCase):
    def test_review_requires_explicit_decision(self):
        document = SimpleNamespace(
            data_for_display={'fields': {}},
            review_status=DocumentRecord.REVIEW_PENDING,
        )
        form = DocumentReviewForm(
            data={'reviewed_data': '{"fields": {}}'}, document=document
        )
        self.assertFalse(form.is_valid())
        self.assertIn('decision', form.errors)

    def test_review_rejects_non_object_json(self):
        document = SimpleNamespace(
            data_for_display={}, review_status=DocumentRecord.REVIEW_PENDING
        )
        form = DocumentReviewForm(
            data={
                'reviewed_data': '[]',
                'decision': DocumentRecord.REVIEW_APPROVED,
            },
            document=document,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('reviewed_data', form.errors)


class DocumentFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='reviewer', password='unit-test-only'
        )
        self.client = Client()

    def test_document_pages_require_login(self):
        response = self.client.get(reverse('document_processing:list'))
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_save_human_decision(self):
        document = DocumentRecord.objects.create(
            file='documents/incoming/test-review.pdf',
            extracted_data={'document_type': 'invoice', 'fields': {}},
            processing_status=DocumentRecord.STATUS_COMPLETED,
        )
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('document_processing:review', args=[document.pk]),
            {
                'reviewed_data': '{"document_type":"invoice","fields":{}}',
                'decision': DocumentRecord.REVIEW_APPROVED,
            },
        )
        self.assertRedirects(
            response, reverse('document_processing:detail', args=[document.pk]),
            fetch_redirect_response=False,
        )
        document.refresh_from_db()
        self.assertEqual(document.review_status, DocumentRecord.REVIEW_APPROVED)
        self.assertEqual(document.reviewed_by_id, self.user.pk)
        self.assertEqual(document.reviewed_data['document_type'], 'invoice')

    @patch('azure.identity.DefaultAzureCredential')
    @patch('openai.OpenAI')
    @patch('azure.ai.documentintelligence.DocumentIntelligenceClient')
    def test_blob_processing_is_idempotent_and_requires_human_review(
        self, document_client_cls, openai_client_cls, credential_cls
    ):
        test_settings = {
            'PDF_AI_REMOTE_ENABLED': 'true',
            'DOCUMENTINTELLIGENCE_ENDPOINT': 'https://example.invalid',
            'FOUNDRY_OPENAI_ENDPOINT': 'https://example.invalid',
            'AZURE_AI_MODEL_DEPLOYMENT_NAME': 'test-model',
            'FOUNDRY_REGION': 'francecentral',
            'DOCUMENTINTELLIGENCE_REGION': 'francecentral',
            'FOUNDRY_DEPLOYMENT_TYPE': 'standard',
        }
        previous = {key: os.environ.get(key) for key in test_settings}
        def restore_environment():
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.addCleanup(restore_environment)
        os.environ.update(test_settings)

        document_client = document_client_cls.return_value
        document_client.begin_analyze_document.return_value.result.return_value = SimpleNamespace(
            content='Invoice\nSupplier: Atlas BTP\nTotal 1200 MAD'
        )
        openai_client_cls.return_value.responses.create.return_value = SimpleNamespace(
            output_text=json.dumps({
                'document_type': 'invoice',
                'fields': {
                    'supplier': {'value': 'Atlas BTP', 'evidence': 'Supplier: Atlas BTP'},
                    'amount_inc_vat': {'value': '1200 MAD', 'evidence': 'Total 1200 MAD'},
                },
            })
        )

        body = b'%PDF-1.7 fake test bytes'
        record_id = process_pdf_blob(
            'documents/incoming/test-invoice.pdf', body, 'etag-test-1'
        )
        record = DocumentRecord.objects.get(pk=record_id)
        self.assertEqual(record.processing_status, DocumentRecord.STATUS_COMPLETED)
        self.assertEqual(record.review_status, DocumentRecord.REVIEW_PENDING)
        self.assertEqual(record.extracted_data['fields']['supplier']['value'], 'Atlas BTP')

        process_pdf_blob('documents/incoming/test-invoice.pdf', body, 'etag-test-1')
        self.assertEqual(document_client.begin_analyze_document.call_count, 1)
        self.assertEqual(openai_client_cls.return_value.responses.create.call_count, 1)

    @patch('azure.identity.DefaultAzureCredential')
    @patch('openai.OpenAI')
    @patch('azure.ai.documentintelligence.DocumentIntelligenceClient')
    @patch('document_processing.pipeline._extract_local_pdf_text', return_value=('Facture\nFournisseur: Exemple SARL', False))
    def test_remote_ai_is_blocked_by_default_for_residency(
        self, extract_local, document_client_cls, openai_client_cls, credential_cls
    ):
        with patch.dict(os.environ, {'PDF_AI_REMOTE_ENABLED': 'false'}):
            record_id = process_pdf_blob(
                'documents/incoming/residency-test.pdf', b'%PDF-1.7 test', 'etag-residency'
            )
        record = DocumentRecord.objects.get(pk=record_id)
        self.assertEqual(record.processing_status, DocumentRecord.STATUS_COMPLETED)
        self.assertEqual(record.extracted_data['extractor'], 'local_label_matcher')
        credential_cls.assert_not_called()
        document_client_cls.assert_not_called()
        openai_client_cls.assert_not_called()

    @patch('azure.identity.DefaultAzureCredential')
    @patch('openai.OpenAI')
    @patch('azure.ai.documentintelligence.DocumentIntelligenceClient')
    @patch('document_processing.pipeline._extract_local_pdf_text', return_value=('Facture\nFournisseur: Exemple SARL', False))
    def test_global_region_is_blocked_even_if_remote_flag_is_on(
        self, extract_local, document_client_cls, openai_client_cls, credential_cls
    ):
        with patch.dict(os.environ, {
            'PDF_AI_REMOTE_ENABLED': 'true',
            'FOUNDRY_REGION': 'francecentral',
            'DOCUMENTINTELLIGENCE_REGION': 'francecentral',
            'FOUNDRY_DEPLOYMENT_TYPE': 'globalstandard',
        }):
            record_id = process_pdf_blob(
                'documents/incoming/region-guard.pdf', b'%PDF-1.7 test', 'etag-region-guard'
            )
        record = DocumentRecord.objects.get(pk=record_id)
        self.assertEqual(record.processing_status, DocumentRecord.STATUS_COMPLETED)
        self.assertEqual(record.extracted_data['extractor'], 'local_label_matcher')
        credential_cls.assert_not_called()
        document_client_cls.assert_not_called()
        openai_client_cls.assert_not_called()

    def test_invalid_blob_is_recorded_without_calling_ai(self):
        record_id = process_pdf_blob(
            'documents/incoming/not-a-pdf.pdf', b'not a pdf', 'etag-invalid'
        )
        record = DocumentRecord.objects.get(pk=record_id)
        self.assertEqual(record.processing_status, DocumentRecord.STATUS_ERROR)
        self.assertEqual(record.error_code, 'InvalidPdf')
