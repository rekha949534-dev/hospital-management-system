
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Customer
from pathology.models import TestCategory, LabTest, TestParameter


# =====================================================
# SINGLE TESTS
# (Test Name, Department, Sample Type, Price, Active)
# =====================================================

SINGLE_TESTS = [
    ("AFB Smear", "Microbiology", "Blood", 250, True),
    ("APTT", "Haematology", "Blood", 250, True),
    ("ASO titre", "Serology", "Serum", 250, True),
    ("Absolute Eosinophil Count (AEC)", "Haematology", "Blood", 150, True),
    ("Albumin", "Liver Function", "Serum", 120, True),
    ("Alkaline Phosphatase (ALP)", "Liver Function", "Serum", 150, True),
    ("Amylase", "Biochemistry", "Serum", 250, True),
    ("Anti-HCV", "Serology", "Serum", 350, True),
    ("Ascitic Fluid Examination", "Other", "Ascitic Fluid", 400, True),
    ("BSF", "Biochemistry", "Blood", 0, True),
    ("Bicarbonate", "Biochemistry", "Serum", 200, True),
    ("Bilirubin Direct", "Liver Function", "Serum", 100, True),
    ("Bilirubin Indirect", "Liver Function", "Serum", 100, True),
    ("Bilirubin Total", "Liver Function", "Serum", 100, True),
    ("Bleeding Time (BT)", "Haematology", "Blood", 100, True),
    ("Blood Culture & Sensitivity", "Microbiology", "Blood", 800, True),
    ("Blood Glucose - Fasting", "Biochemistry", "Serum", 60, True),
    ("Blood Glucose - Post Prandial", "Biochemistry", "Serum", 60, True),
    ("Blood Group & Rh Typing", "Haematology", "Blood", 100, True),
    ("Blood Urea Nitrogen (BUN)", "Biochemistry", "Serum", 100, True),
    ("CBC", "Haematology", "Blood", 350, False),
    ("CK-MB", "Biochemistry", "Serum", 400, True),
    ("CPK", "Biochemistry", "Serum", 250, True),
    ("CRP", "Serology", "Serum", 250, True),
    ("CSF Routine Examination", "Other", "CSF", 500, True),
    ("Calcium", "Biochemistry", "Serum", 150, True),
    ("Chloride", "Biochemistry", "Serum", 150, True),
    ("Clotting Time (CT)", "Haematology", "Blood", 100, True),
    ("Coombs Test - Direct", "Haematology", "Blood", 250, True),
    ("Coombs Test - Indirect", "Haematology", "Blood", 250, True),
    ("Creatinine", "Biochemistry", "Serum", 120, True),
    ("D-Dimer", "Haematology", "Blood", 600, True),
    ("Dengue IgG", "Serology", "Serum", 400, True),
    ("Dengue IgM", "Serology", "Serum", 400, True),
    ("Dengue NS1 Antigen", "Serology", "Serum", 400, True),
    ("Differential Leucocyte Count (DLC)", "Haematology", "Blood", 100, True),
    ("ECG", "Other", "Other", 200, True),
    ("Erythrocyte Sedimentation Rate (ESR)", "Haematology", "Blood", 100, True),
    ("Ferritin", "Biochemistry", "Serum", 500, True),
    ("Fibrinogen", "Haematology", "Blood", 500, True),
    ("Free T3 (FT3)", "Thyroid", "Serum", 250, True),
    ("Free T4 (FT4)", "Thyroid", "Serum", 250, True),
    ("G6PD Screening", "Haematology", "Blood", 400, True),
    ("GGT", "Liver Function", "Serum", 150, True),
    ("Globulin", "Liver Function", "Serum", 120, True),
    ("Glucose Tolerance Test (GTT)", "Biochemistry", "Serum", 400, True),
    ("Gram Stain", "Microbiology", "Other", 200, True),
    ("H. pylori Antigen", "Serology", "Serum", 600, True),
    ("HBsAg", "Serology", "Serum", 250, True),
    ("HDL Cholesterol", "Lipid", "Serum", 150, True),
    ("HIV 1 & 2 Screening", "Serology", "Serum", 400, True),
    ("Haemoglobin (Hb)", "Haematology", "Blood", 80, True),
    ("HbA1c", "Biochemistry", "Blood", 350, True),
    ("Iron", "Biochemistry", "Serum", 250, True),
    ("KOH Mount", "Microbiology", "Other", 200, True),
    ("LDH", "Biochemistry", "Serum", 250, True),
    ("LDL Cholesterol", "Lipid", "Serum", 150, True),
    ("Lipase", "Biochemistry", "Serum", 300, True),
    ("Magnesium", "Biochemistry", "Serum", 200, True),
    ("Malaria Antigen", "Serology", "Blood", 300, True),
    ("Microalbumin - Urine", "Biochemistry", "Urine", 300, True),
    ("Packed Cell Volume (PCV)", "Haematology", "Blood", 80, True),
    ("Peripheral Blood Smear (PBS)", "Haematology", "Blood", 150, True),
    ("Phosphorus", "Biochemistry", "Serum", 150, True),
    ("Platelet Count", "Haematology", "Blood", 100, True),
    ("Pleural Fluid Examination", "Other", "Pleural Fluid", 400, True),
    ("Potassium", "Biochemistry", "Serum", 150, True),
    ("Pregnancy Test (Urine)", "Serology", "Urine", 100, True),
    ("Procalcitonin", "Serology", "Serum", 900, True),
    ("Prothrombin Time (PT/INR)", "Haematology", "Blood", 250, True),
    ("Pus Culture & Sensitivity", "Microbiology", "Other", 600, True),
    ("RBC Count", "Haematology", "Blood", 80, True),
    ("RPR", "Serology", "Serum", 250, True),
    ("Random Blood Glucose", "Biochemistry", "Serum", 60, True),
    ("Reticulocyte Count", "Haematology", "Blood", 150, True),
    ("Rheumatoid Factor (RA Factor)", "Serology", "Serum", 250, True),
    ("SGOT (AST)", "Liver Function", "Serum", 120, True),
    ("SGPT (ALT)", "Liver Function", "Serum", 120, True),
    ("Semen Analysis", "Other", "Semen", 500, True),
    ("Sickling Test", "Haematology", "Blood", 150, True),
    ("Sodium", "Biochemistry", "Serum", 150, True),
    ("Sputum Culture & Sensitivity", "Microbiology", "Sputum", 600, True),
    ("Stool Culture", "Stool", "Stool", 600, True),
    ("Stool Occult Blood", "Stool", "Stool", 250, True),
    ("Stool Reducing Substance", "Stool", "Stool", 200, True),
    ("Synovial Fluid Examination", "Other", "Synovial Fluid", 500, True),
    ("TIBC", "Biochemistry", "Serum", 300, True),
    ("TSH", "Thyroid", "Serum", 200, True),
    ("Throat Swab Culture", "Microbiology", "Other", 500, True),
    ("Total Cholesterol", "Lipid", "Serum", 120, True),
    ("Total Leucocyte Count (TLC)", "Haematology", "Blood", 80, True),
    ("Total Protein", "Liver Function", "Serum", 120, True),
    ("Total T3", "Thyroid", "Serum", 200, True),
    ("Total T4", "Thyroid", "Serum", 200, True),
    ("Triglycerides", "Lipid", "Serum", 120, True),
    ("Troponin-I", "Serology", "Serum", 700, True),
    ("Troponin-T", "Serology", "Serum", 700, True),
    ("Typhoid IgM", "Serology", "Serum", 350, True),
    ("Urea", "Biochemistry", "Serum", 100, True),
    ("Uric Acid", "Biochemistry", "Serum", 120, True),
    ("Urine Culture & Sensitivity", "Urine", "Urine", 500, True),
    ("Urine Glucose", "Urine", "Urine", 80, True),
    ("Urine Ketone", "Urine", "Urine", 80, True),
    ("Urine Microalbumin", "Urine", "Urine", 300, True),
    ("Urine Pregnancy Test", "Urine", "Urine", 100, True),
    ("Urine Protein", "Urine", "Urine", 80, True),
    ("VDRL", "Serology", "Serum", 200, True),
    ("VLDL Cholesterol", "Lipid", "Serum", 120, True),
    ("Vitamin B12", "Biochemistry", "Serum", 700, True),
    ("Vitamin D (25-OH)", "Biochemistry", "Serum", 900, True),
    ("Widal Test", "Serology", "Serum", 200, True),
    ("hs-CRP", "Serology", "Serum", 500, True),
]


# =====================================================
# PROFILE TESTS
# =====================================================

PROFILES = [
    (
        "Complete Blood Count (CBC)", "Haematology", "Blood", 500, True,
        ["Haemoglobin", "RBC Count", "Haematocrit / PCV", "MCV", "MCH",
         "MCHC", "RDW", "Total WBC Count", "Neutrophils", "Lymphocytes",
         "Monocytes", "Eosinophils", "Basophils", "Platelet Count"]
    ),
    (
        "Kidney Function Test (KFT/RFT)", "Renal Function", "Serum", 500, True,
        ["Urea", "BUN", "Creatinine", "Uric Acid", "Calcium", "Phosphorus"]
    ),
    (
        "Lipid Profile", "Lipid", "Serum", 500, True,
        ["Total Cholesterol", "Triglycerides", "HDL Cholesterol",
         "LDL Cholesterol", "VLDL Cholesterol",
         "Total Cholesterol / HDL Ratio"]
    ),
    (
        "Liver Function Test (LFT)", "Liver Function", "Serum", 700, False,
        ["Bilirubin Total", "Bilirubin Direct", "Bilirubin Indirect",
         "AST / SGOT", "ALT / SGPT", "Alkaline Phosphatase",
         "Total Protein", "Albumin", "Globulin", "A/G Ratio"]
    ),
    (
        "Renal Function Test with Electrolytes", "Renal Function", "Serum", 500, True,
        ["Urea", "Creatinine", "Uric Acid", "Sodium", "Potassium", "Chloride"]
    ),
    (
        "Stool Routine & Microscopy", "Stool", "Stool", 150, True,
        ["Colour", "Consistency", "Mucus", "Blood", "Ova", "Cysts",
         "RBCs", "Pus Cells", "Undigested Food"]
    ),
    (
        "THYROID FUNCTION TEST", "Biochemistry", "Blood", 750, True,
        ["T3", "T4", "TSH"]
    ),
    (
        "Thyroid Profile (T3, T4, TSH)", "Thyroid", "Serum", 750, True,
        ["Total T3", "Total T4", "TSH"]
    ),
    (
        "Urine Routine & Microscopy (R/M)", "Urine", "Urine", 150, True,
        ["Colour", "Appearance", "Specific Gravity", "pH", "Protein",
         "Glucose", "Ketone", "Bilirubin", "Urobilinogen", "Blood",
         "Pus Cells", "RBCs", "Epithelial Cells", "Casts", "Crystals",
         "Bacteria"]
    ),
]


# =====================================================
# PARAMETER UNIT AND NORMAL RANGE
# General adult reference values; verify locally.
# =====================================================

PARAMETER_DETAILS = {
    # CBC
    "Haemoglobin": ("g/dL", "Male: 13.0-17.0; Female: 12.0-15.0"),
    "RBC Count": ("million/µL", "Male: 4.5-5.9; Female: 4.1-5.1"),
    "Haematocrit / PCV": ("%", "Male: 40-52; Female: 36-48"),
    "MCV": ("fL", "80-100"),
    "MCH": ("pg", "27-33"),
    "MCHC": ("g/dL", "32-36"),
    "RDW": ("%", "11.5-14.5"),
    "Total WBC Count": ("cells/µL", "4000-11000"),
    "Neutrophils": ("%", "40-80"),
    "Lymphocytes": ("%", "20-40"),
    "Monocytes": ("%", "2-10"),
    "Eosinophils": ("%", "1-6"),
    "Basophils": ("%", "0-1"),
    "Platelet Count": ("cells/µL", "150000-450000"),

    # KFT / RFT
    "Urea": ("mg/dL", "15-40"),
    "BUN": ("mg/dL", "7-20"),
    "Creatinine": ("mg/dL", "Male: 0.7-1.3; Female: 0.6-1.1"),
    "Uric Acid": ("mg/dL", "Male: 3.5-7.2; Female: 2.6-6.0"),
    "Calcium": ("mg/dL", "8.5-10.5"),
    "Phosphorus": ("mg/dL", "2.5-4.5"),
    "Sodium": ("mmol/L", "135-145"),
    "Potassium": ("mmol/L", "3.5-5.1"),
    "Chloride": ("mmol/L", "98-107"),

    # Lipid
    "Total Cholesterol": ("mg/dL", "Desirable: <200"),
    "Triglycerides": ("mg/dL", "Normal: <150"),
    "HDL Cholesterol": ("mg/dL", "Male: >40; Female: >50"),
    "LDL Cholesterol": ("mg/dL", "Optimal: <100"),
    "VLDL Cholesterol": ("mg/dL", "5-40"),
    "Total Cholesterol / HDL Ratio": ("Ratio", "Desirable: <5.0"),

    # LFT
    "Bilirubin Total": ("mg/dL", "0.2-1.2"),
    "Bilirubin Direct": ("mg/dL", "0.0-0.3"),
    "Bilirubin Indirect": ("mg/dL", "0.2-0.9"),
    "AST / SGOT": ("U/L", "10-40"),
    "ALT / SGPT": ("U/L", "7-56"),
    "Alkaline Phosphatase": ("U/L", "Adults: 44-147"),
    "Total Protein": ("g/dL", "6.0-8.3"),
    "Albumin": ("g/dL", "3.5-5.0"),
    "Globulin": ("g/dL", "2.0-3.5"),
    "A/G Ratio": ("Ratio", "1.0-2.2"),

    # Stool
    "Colour": ("", "Brown"),
    "Consistency": ("", "Formed"),
    "Mucus": ("", "Absent"),
    "Blood": ("", "Absent"),
    "Ova": ("", "Absent"),
    "Cysts": ("", "Absent"),
    "RBCs": ("/HPF", "Absent"),
    "Pus Cells": ("/HPF", "0-5"),
    "Undigested Food": ("", "Absent"),

    # Thyroid
    "T3": ("ng/mL", "0.8-2.0"),
    "T4": ("µg/dL", "5.0-12.0"),
    "TSH": ("µIU/mL", "0.4-4.5"),
    "Total T3": ("ng/mL", "0.8-2.0"),
    "Total T4": ("µg/dL", "5.0-12.0"),

    # Urine
    "Appearance": ("", "Clear"),
    "Specific Gravity": ("", "1.005-1.030"),
    "pH": ("", "4.5-8.0"),
    "Protein": ("", "Negative"),
    "Glucose": ("", "Negative"),
    "Ketone": ("", "Negative"),
    "Bilirubin": ("", "Negative"),
    "Urobilinogen": ("", "0.2-1.0 EU/dL"),
    "Epithelial Cells": ("/HPF", "0-5"),
    "Casts": ("/LPF", "Absent"),
    "Crystals": ("", "Absent"),
    "Bacteria": ("", "Absent"),
}


class Command(BaseCommand):
    help = "Import standard Pathology tests, profiles, units and ranges."

    def handle(self, *args, **options):

        customers = Customer.objects.filter(
            products__code="pathology",
            products__is_active=True
        ).distinct()

        if not customers.exists():
            self.stdout.write(
                self.style.WARNING(
                    "No customer with an active Pathology product was found."
                )
            )
            return

        for customer in customers:

            created_tests = 0
            updated_tests = 0
            parameter_count = 0

            with transaction.atomic():

                # -----------------------------------------
                # IMPORT SINGLE TESTS
                # -----------------------------------------

                for name, department, sample, price, active in SINGLE_TESTS:

                    category, _ = TestCategory.objects.get_or_create(
                        customer=customer,
                        category_name=department,
                        defaults={"description": department}
                    )

                    test, created = LabTest.objects.update_or_create(
                        customer=customer,
                        test_name=name,
                        defaults={
                            "category": category,
                            "test_code": "",
                            "test_type": "SINGLE",
                            "sample_type": sample,
                            "test_charge": price,
                            "report_type": "NUMERIC",
                            "is_active": active,
                        }
                    )

                    if created:
                        created_tests += 1
                    else:
                        updated_tests += 1

                # -----------------------------------------
                # IMPORT PROFILE TESTS AND PARAMETERS
                # -----------------------------------------

                for name, department, sample, price, active, parameters in PROFILES:

                    category, _ = TestCategory.objects.get_or_create(
                        customer=customer,
                        category_name=department,
                        defaults={"description": department}
                    )

                    test, created = LabTest.objects.update_or_create(
                        customer=customer,
                        test_name=name,
                        defaults={
                            "category": category,
                            "test_code": "",
                            "test_type": "PROFILE",
                            "sample_type": sample,
                            "test_charge": price,
                            "report_type": "NUMERIC",
                            "is_active": active,
                        }
                    )

                    if created:
                        created_tests += 1
                    else:
                        updated_tests += 1

                    for order, parameter_name in enumerate(parameters, start=1):

                        unit, normal_range = PARAMETER_DETAILS.get(
                            parameter_name,
                            ("", "Not specified")
                        )

                        TestParameter.objects.update_or_create(
                            test=test,
                            parameter_name=parameter_name,
                            defaults={
                                "unit": unit,
                                "normal_range": normal_range,
                                "display_order": order,
                            }
                        )

                        parameter_count += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"Customer ID {customer.pk}: "
                    f"{created_tests} tests created, "
                    f"{updated_tests} tests updated, "
                    f"{parameter_count} profile parameters processed."
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Pathology test catalogue import completed."
            )
        )
