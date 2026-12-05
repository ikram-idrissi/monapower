from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from .models import Decompte, Expense
from .forms import DecompteForm, ExpenseForm


# --- Décomptes ---

@login_required
def decompte_list(request):
    decomptes = Decompte.objects.all()
    return render(request, 'finance/decompte_list.html', {'decomptes': decomptes})


@login_required
def decompte_add(request):
    if request.method == 'POST':
        form = DecompteForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('decompte_list')
    else:
        form = DecompteForm()
    return render(request, 'finance/decompte_form.html', {'form': form})


@login_required
def decompte_edit(request, pk):
    decompte = get_object_or_404(Decompte, pk=pk)
    if request.method == 'POST':
        ancien_document = decompte.document_pdf
        form = DecompteForm(request.POST, request.FILES, instance=decompte)
        if form.is_valid():
            decompte = form.save()
            nouveau_document = decompte.document_pdf
            if ancien_document and ancien_document.name != nouveau_document.name:
                ancien_document.delete(save=False)
            return redirect('decompte_list')
    else:
        form = DecompteForm(instance=decompte)
    return render(request, 'finance/decompte_form.html', {'form': form})


@login_required
def decompte_delete(request, pk):
    decompte = get_object_or_404(Decompte, pk=pk)
    if request.method == 'POST':
        decompte.delete()
        return redirect('decompte_list')
    return render(request, 'finance/decompte_confirm_delete.html', {'decompte': decompte})


# --- Dépenses ---

@login_required
def expense_list(request):
    expenses = Expense.objects.all()
    return render(request, 'finance/expense_list.html', {'expenses': expenses})


@login_required
def expense_add(request):
    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('expense_list')
    else:
        form = ExpenseForm()
    return render(request, 'finance/expense_form.html', {'form': form})


@login_required
def expense_edit(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense)
        if form.is_valid():
            form.save()
            return redirect('expense_list')
    else:
        form = ExpenseForm(instance=expense)
    return render(request, 'finance/expense_form.html', {'form': form})


@login_required
def expense_delete(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        expense.delete()
        return redirect('expense_list')
    return render(request, 'finance/expense_confirm_delete.html', {'expense': expense})
