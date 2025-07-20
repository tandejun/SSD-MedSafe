from django.db.models.signals import post_save
from django.dispatch import receiver
from health_records.models import Prescription
from prescriptions.models import PrescriptionItem
from medications.models import Medication
from health_records.utils import decrypt_file_content
import pandas as pd
from io import BytesIO
import re

# Slightly scuffed way of implemeting a file read
# Does not work like this IRL, but the goal is to simulate a prescription file
# Converts the Excel file uploaded by user into a readable format, then save the details into DB

@receiver(post_save, sender=Prescription)
def parse_uploaded_prescription(sender, instance, created, **kwargs):
    if not created:
        return

    try:
        decrypted_content = decrypt_file_content(instance.file.path)
        df = pd.read_excel(BytesIO(decrypted_content))
    except Exception as e:
        print(f"[ERROR] Failed to parse uploaded prescription: {e}")
        return

    # Save a CSV version alongside original file for reference
    try:
        csv_path = instance.file.path.replace('.xls', '.csv')
        df.to_csv(csv_path, index=False)
    except Exception as e:
        print(f"[WARN] Could not save CSV copy: {e}")

    # Maps what is in the Excel file to DB
    ROUTE_TO_FORM_MAP = {
        "oral": "Tablet",
        "injection": "Injection",
        "nasal": "Spray",
        "topical": "Cream",
    }

    for _, row in df.iterrows():
        try:
            medication_name = str(row.get("medication_name", "")).strip()
            dosage = str(row.get("dosage", "")).strip()
            route = str(row.get("route", "")).strip().lower()

            # Maps route to form
            form_value = ROUTE_TO_FORM_MAP.get(route, route)

            matched_med = Medication.objects.filter(
                name__iexact=medication_name,
                strength__iexact=dosage,
                form__iexact=form_value
            ).first()

            if not matched_med:
                raise ValueError(f"No matching medication found for: {medication_name}, {dosage}, {form_value}")

            # Sanitise and extract numeric (no. of days) duration
            raw_duration = str(row.get("duration_days", "0")).strip()
            match = re.search(r'\d+', raw_duration)
            duration_days = int(match.group()) if match else 0

            PrescriptionItem.objects.create(
                prescription=instance,
                medication=matched_med,
                dosage=dosage,
                route=route,
                frequency=row.get("frequency", "").strip(),
                instructions=row.get("instructions", "").strip(),
                duration_days=duration_days,
            )
        except Exception as e:
            print(f"[WARN] Skipped row due to error: {e}")