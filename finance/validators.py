from django.core.exceptions import ValidationError


MAX_DECOMPTE_PDF_SIZE = 10 * 1024 * 1024


def validate_pdf(uploaded_file):
    if not uploaded_file.name.lower().endswith(".pdf"):
        raise ValidationError("Le document doit avoir l’extension .pdf.")

    if uploaded_file.size > MAX_DECOMPTE_PDF_SIZE:
        raise ValidationError("Le fichier PDF ne doit pas dépasser 10 Mo.")

    position = uploaded_file.tell()
    uploaded_file.seek(0)
    signature = uploaded_file.read(5)
    uploaded_file.seek(position)
    if signature != b"%PDF-":
        raise ValidationError("Le fichier sélectionné n’est pas un PDF valide.")
