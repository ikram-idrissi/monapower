from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import DocumentReviewForm, DocumentUploadForm
from .models import DocumentRecord


@login_required
def document_list(request):
    documents = DocumentRecord.objects.select_related(
        'project', 'tender', 'decompte', 'created_by'
    )
    return render(request, 'documents/document_list.html', {'documents': documents})


@login_required
def document_upload(request):
    form = DocumentUploadForm(
        request.POST or None, request.FILES or None
    )
    if request.method == 'POST' and form.is_valid():
        document = form.save(commit=False)
        document.created_by = request.user
        document.save()
        messages.success(
            request,
            'PDF enregistré. Son analyse démarre à la détection du Blob.',
        )
        return redirect('document_processing:detail', pk=document.pk)
    return render(request, 'documents/document_form.html', {'form': form})


@login_required
def document_detail(request, pk):
    document = get_object_or_404(
        DocumentRecord.objects.select_related(
            'project', 'tender', 'decompte', 'created_by', 'reviewed_by'
        ),
        pk=pk,
    )
    return render(request, 'documents/document_detail.html', {'document': document})


@login_required
def document_review(request, pk):
    document = get_object_or_404(DocumentRecord, pk=pk)
    form = DocumentReviewForm(
        request.POST or None, document=document
    )
    if request.method == 'POST' and form.is_valid():
        document.reviewed_data = form.cleaned_data['reviewed_data']
        document.review_status = form.cleaned_data['decision']
        document.reviewed_by = request.user
        document.reviewed_at = timezone.now()
        document.save(update_fields=[
            'reviewed_data', 'review_status', 'reviewed_by', 'reviewed_at', 'updated_at'
        ])
        messages.success(request, 'Décision de validation humaine enregistrée.')
        return redirect('document_processing:detail', pk=document.pk)
    return render(
        request, 'documents/document_review.html',
        {'document': document, 'form': form},
    )
