from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Tender, Project
from .forms import TenderForm, ProjectForm


# --- Appels d'offres (Tender) ---

@login_required
def tender_list(request):
    tenders = Tender.objects.all()
    return render(request, 'projects/tender_list.html', {'tenders': tenders})


@login_required
def tender_add(request):
    if request.method == 'POST':
        form = TenderForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tender_list')
    else:
        form = TenderForm()
    return render(request, 'projects/tender_form.html', {'form': form})


@login_required
def tender_edit(request, pk):
    tender = get_object_or_404(Tender, pk=pk)
    if request.method == 'POST':
        form = TenderForm(request.POST, instance=tender)
        if form.is_valid():
            form.save()
            return redirect('tender_list')
    else:
        form = TenderForm(instance=tender)
    return render(request, 'projects/tender_form.html', {'form': form})


@login_required
def tender_delete(request, pk):
    tender = get_object_or_404(Tender, pk=pk)
    if request.method == 'POST':
        tender.delete()
        return redirect('tender_list')
    return render(request, 'projects/tender_confirm_delete.html', {'tender': tender})


# --- Projets (Project) ---

@login_required
def project_list(request):
    projects = Project.objects.all()
    return render(request, 'projects/project_list.html', {'projects': projects})


@login_required
def project_add(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('project_list')
    else:
        form = ProjectForm()
    return render(request, 'projects/project_form.html', {'form': form})


@login_required
def project_edit(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            return redirect('project_list')
    else:
        form = ProjectForm(instance=project)
    return render(request, 'projects/project_form.html', {'form': form})


@login_required
def project_delete(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        project.delete()
        return redirect('project_list')
    return render(request, 'projects/project_confirm_delete.html', {'project': project})
