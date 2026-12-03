
from django import forms
from .models import Donor
import calendar
from datetime import date
from .models import (
    Donor,
    BloodCollection,
    BloodScreening,
    BloodIssue,
    BloodTransaction,
)



def validate_verhoeff(number):
    """Validate a 12-digit Aadhaar number using Verhoeff checksum."""

    multiplication_table = [
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
        [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
        [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
        [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
        [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
        [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
        [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
        [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
        [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
    ]

    permutation_table = [
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
        [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
        [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
        [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
        [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
        [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
        [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
    ]

    inverse_table = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]

    checksum = 0

    for index, digit in enumerate(reversed(number)):
        checksum = multiplication_table[checksum][
            permutation_table[index % 8][int(digit)]
        ]

    return inverse_table[checksum] == 0
def subtract_months(value, months):
    month_index = value.month - 1 - months
    year = value.year + month_index // 12
    month = month_index % 12 + 1

    day = min(
        value.day,
        calendar.monthrange(year, month)[1]
    )

    return date(year, month, day)


# ==================================================
# 40 BILINGUAL HEALTH QUESTIONS
# ==================================================

HEALTH_QUESTIONS = [
    ("q01", "Are you feeling well today?", "क्या आप आज स्वस्थ महसूस कर रहे हैं?"),
    ("q02", "Have you had fever in the last 2 weeks?", "क्या आपको पिछले 2 सप्ताह में बुखार आया है?"),
    ("q03", "Do you currently have a cough, cold or sore throat?", "क्या आपको अभी खाँसी, जुकाम या गले में खराश है?"),
    ("q04", "Have you had any infection recently?", "क्या आपको हाल ही में कोई संक्रमण हुआ है?"),
    ("q05", "Are you currently taking any medicines?", "क्या आप वर्तमान में कोई दवा ले रहे हैं?"),
    ("q06", "Have you taken antibiotics recently?", "क्या आपने हाल ही में एंटीबायोटिक दवाएँ ली हैं?"),
    ("q07", "Have you undergone any surgery recently?", "क्या आपकी हाल ही में कोई सर्जरी हुई है?"),
    ("q08", "Have you received a blood transfusion?", "क्या आपको कभी रक्त चढ़ाया गया है?"),
    ("q09", "Have you donated blood before?", "क्या आपने पहले कभी रक्तदान किया है?"),
    ("q10", "Have you donated blood in the last 3 months?", "क्या आपने पिछले 3 महीनों में रक्तदान किया है?"),
    ("q11", "Have you ever experienced fainting during or after blood donation?", "क्या रक्तदान के दौरान या बाद में आपको कभी चक्कर या बेहोशी हुई है?"),
    ("q12", "Do you have any heart disease?", "क्या आपको हृदय संबंधी कोई बीमारी है?"),
    ("q13", "Do you have high blood pressure?", "क्या आपको उच्च रक्तचाप की समस्या है?"),
    ("q14", "Do you have low blood pressure?", "क्या आपको निम्न रक्तचाप की समस्या है?"),
    ("q15", "Do you have diabetes?", "क्या आपको मधुमेह (डायबिटीज) है?"),
    ("q16", "Do you have asthma or any breathing problem?", "क्या आपको अस्थमा या साँस लेने में कोई परेशानी है?"),
    ("q17", "Do you have kidney disease?", "क्या आपको गुर्दे (किडनी) की कोई बीमारी है?"),
    ("q18", "Do you have liver disease?", "क्या आपको लीवर से संबंधित कोई बीमारी है?"),
    ("q19", "Have you ever had tuberculosis (TB)?", "क्या आपको कभी टीबी (क्षय रोग) हुआ है?"),
    ("q20", "Have you ever had malaria?", "क्या आपको कभी मलेरिया हुआ है?"),
    ("q21", "Have you had jaundice or hepatitis?", "क्या आपको कभी पीलिया या हेपेटाइटिस हुआ है?"),
    ("q22", "Have you ever been diagnosed with HIV/AIDS?", "क्या कभी आपको HIV/AIDS होने की जानकारी दी गई है?"),
    ("q23", "Have you ever been diagnosed with any sexually transmitted infection?", "क्या आपको कभी यौन संचारित संक्रमण (STI) होने की जानकारी दी गई है?"),
    ("q24", "Have you had any serious skin infection or skin disease?", "क्या आपको त्वचा का कोई गंभीर संक्रमण या बीमारी रही है?"),
    ("q25", "Have you had a major accident or serious injury recently?", "क्या हाल ही में आपके साथ कोई बड़ी दुर्घटना हुई है या गंभीर चोट लगी है?"),
    ("q26", "Have you had a dental extraction or major dental procedure recently?", "क्या हाल ही में आपका दाँत निकाला गया है या दाँतों की कोई बड़ी प्रक्रिया हुई है?"),
    ("q27", "Have you received any vaccination recently?", "क्या आपने हाल ही में कोई टीका (वैक्सीन) लगवाया है?"),
    ("q28", "Have you had a tattoo, piercing or acupuncture recently?", "क्या आपने हाल ही में टैटू बनवाया है, छेदन (पियर्सिंग) करवाया है या एक्यूपंक्चर कराया है?"),
    ("q29", "Have you travelled outside your area or country recently?", "क्या आपने हाल ही में अपने क्षेत्र या देश से बाहर यात्रा की है?"),
    ("q30", "Have you been advised by a doctor to avoid blood donation?", "क्या किसी डॉक्टर ने आपको रक्तदान न करने की सलाह दी है?"),
    ("q31", "Are you currently pregnant?", "क्या आप वर्तमान में गर्भवती हैं?"),
    ("q32", "Have you given birth recently?", "क्या आपने हाल ही में बच्चे को जन्म दिया है?"),
    ("q33", "Are you currently breastfeeding?", "क्या आप वर्तमान में शिशु को स्तनपान करा रही हैं?"),
    ("q34", "Have you had any miscarriage or abortion recently?", "क्या हाल ही में आपका गर्भपात हुआ है?"),
    ("q35", "Do you have any blood disorder?", "क्या आपको रक्त से संबंधित कोई बीमारी है?"),
    ("q36", "Have you ever had a bleeding disorder?", "क्या आपको कभी खून बहने या खून जमने से संबंधित समस्या हुई है?"),
    ("q37", "Do you have any serious allergy?", "क्या आपको कोई गंभीर एलर्जी है?"),
    ("q38", "Have you consumed alcohol in the last 24 hours?", "क्या आपने पिछले 24 घंटों में शराब का सेवन किया है?"),
    ("q39", "Have you used any recreational or non-prescribed drugs recently?", "क्या आपने हाल ही में किसी नशीले पदार्थ या बिना डॉक्टर की सलाह वाली दवा का सेवन किया है?"),
    ("q40", "Is there any other medical information you would like to tell the medical officer?", "क्या आप मेडिकल अधिकारी को अपनी स्वास्थ्य संबंधी कोई अन्य जानकारी देना चाहते हैं?"),
]


# ==================================================
# DONOR REGISTRATION FORM
# ==================================================

class DonorRegistrationForm(forms.ModelForm):

    aadhaar_number = forms.CharField(
        label="Aadhaar Number",
        max_length=12,
        min_length=12,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter 12-digit Aadhaar Number",
            "inputmode": "numeric",
            "autocomplete": "off",
            "maxlength": "12",
        })
    )

    # Convert Yes/No directly into Boolean values
    previous_donation = forms.TypedChoiceField(
        label="Have you donated blood before? / क्या आपने पहले रक्तदान किया है?",
        choices=[
            ("", "Select / चुनें"),
            ("yes", "Yes / हाँ"),
            ("no", "No / नहीं"),
        ],
        coerce=lambda value: {
            "yes": True,
            "no": False,
            "": None,
        }[value],
        empty_value=None,
        required=False,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    class Meta:
        model = Donor

        fields = [
            "title",
            "donor_name",
            "guardian_name",
            "date_of_birth",
            "gender",
            "blood_group",
            "phone",
            "email",
            "address",
            "city",
            "state",
            "pincode",
            "emergency_contact_name",
            "emergency_contact_phone",
            "registration_date",
            "consent_to_contact",
            "previous_donation",
            "last_donation_date",
            "last_donation_place",
            "remarks",
        ]

        widgets = {
            "date_of_birth": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "registration_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "last_donation_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "address": forms.Textarea(
                attrs={"rows": 3, "class": "form-control"}
            ),
            "remarks": forms.Textarea(
                attrs={"rows": 2, "class": "form-control"}
            ),
        }

    # ==================================================
    # INITIALIZE FORM AND ADD 40 QUESTIONS
    # ==================================================

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["last_donation_date"].required = False
        self.fields["last_donation_place"].required = False

        saved_answers = (
            self.instance.health_questionnaire
            if self.instance and self.instance.pk
            else {}
        ) or {}

        # Add 40 questionnaire fields
        for number, (key, english, hindi) in enumerate(
            HEALTH_QUESTIONS, start=1
        ):
            self.fields[key] = forms.ChoiceField(
                label=f"{english} / {hindi}",
                choices=[
                    ("", "Select / चुनें"),
                    ("yes", "Yes / हाँ"),
                    ("no", "No / नहीं"),
                ],
                required=True,
                widget=forms.RadioSelect
            )

            # Restore saved answers
            if key in saved_answers:
                answer = saved_answers[key]

                if answer is True:
                    self.initial[key] = "yes"
                elif answer is False:
                    self.initial[key] = "no"

        # Restore previous donation answer
        if self.instance and self.instance.pk:
            if self.instance.previous_donation is True:
                self.initial["previous_donation"] = "yes"
            elif self.instance.previous_donation is False:
                self.initial["previous_donation"] = "no"

        # Template question list
        self.health_question_fields = [
            (number, self[key])
            for number, (key, english, hindi) in enumerate(
                HEALTH_QUESTIONS, start=1
            )
        ]

        # CSS classes
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.RadioSelect):
                field.widget.attrs["class"] = "health-radio"
            else:
                existing_class = field.widget.attrs.get("class", "")
                field.widget.attrs["class"] = (
                    existing_class + " form-control"
                ).strip()

    # ==================================================
    # AADHAAR VALIDATION
    # ==================================================

    def clean_aadhaar_number(self):
        number = self.cleaned_data.get("aadhaar_number", "").strip()

        if not number:
            return ""

        if not number.isdigit() or len(number) != 12:
            raise forms.ValidationError(
                "Please enter a valid 12-digit Aadhaar number."
            )

        if number[0] in ("0", "1"):
            raise forms.ValidationError(
                "Please enter a valid Aadhaar number."
            )

        if not validate_verhoeff(number):
            raise forms.ValidationError(
                "Aadhaar number checksum is incorrect. Please check the number."
            )

        return number

    def clean(self):
        cleaned_data = super().clean()

        last_donation_date = cleaned_data.get("last_donation_date")
        registration_date = cleaned_data.get("registration_date")

        if last_donation_date and registration_date:
            minimum_allowed_date = subtract_months(
                registration_date,
                4
            )

            if last_donation_date > minimum_allowed_date:
                self.add_error(
                    "last_donation_date",
                    "Last donation date must be at least 4 months "
                    "before the registration date."
                )

        return cleaned_data
    # ==================================================
    # SAVE DONOR AND QUESTIONNAIRE ANSWERS
    # ==================================================

    def save(self, commit=True):
        donor = super().save(commit=False)

        # Save questionnaire answers as Boolean values
        answers = {}

        for key, english, hindi in HEALTH_QUESTIONS:
            value = self.cleaned_data.get(key)

            if value == "yes":
                answers[key] = True
            elif value == "no":
                answers[key] = False
            else:
                answers[key] = None

        donor.health_questionnaire = answers

        # Store only Aadhaar last four digits
        aadhaar = self.cleaned_data.get("aadhaar_number")

        if aadhaar:
            donor.aadhaar_last4 = aadhaar[-4:]

        # Previous donation is already converted to Boolean
        donor.previous_donation = self.cleaned_data.get(
            "previous_donation"
        )

        if commit:
            donor.save()
            self.save_m2m()

        return donor




class DonorUpdateForm(forms.ModelForm):

    previous_donation = forms.TypedChoiceField(
        label="Have you donated blood before? / क्या आपने पहले रक्तदान किया है?",
        choices=[
            ("", "Select / चुनें"),
            ("yes", "Yes / हाँ"),
            ("no", "No / नहीं"),
        ],
        coerce=lambda value: {
            "yes": True,
            "no": False,
            "": None,
        }[value],
        empty_value=None,
        required=False,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    class Meta:
        model = Donor

        fields = [
            "title",
            "donor_name",
            "guardian_name",
            "date_of_birth",
            "gender",
            "blood_group",
            "phone",
            "email",
            "address",
            "city",
            "state",
            "pincode",
            "emergency_contact_name",
            "emergency_contact_phone",
            "registration_date",
            "consent_to_contact",
            "previous_donation",
            "last_donation_date",
            "last_donation_place",
            "is_active",
            "remarks",
        ]

        widgets = {
            "date_of_birth": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "registration_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "last_donation_date": forms.DateInput(
                attrs={"type": "date", "class": "form-control"}
            ),
            "address": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
            "remarks": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["last_donation_date"].required = False
        self.fields["last_donation_place"].required = False

        # Restore previous donation answer
        if self.instance and self.instance.pk:
            if self.instance.previous_donation is True:
                self.initial["previous_donation"] = "yes"
            elif self.instance.previous_donation is False:
                self.initial["previous_donation"] = "no"

        # Restore saved health questionnaire answers
        saved_answers = (
            self.instance.health_questionnaire
            if self.instance and self.instance.pk
            else {}
        ) or {}

        # Add all 40 bilingual questions
        for number, (key, english, hindi) in enumerate(
            HEALTH_QUESTIONS, start=1
        ):
            self.fields[key] = forms.ChoiceField(
                label=f"{number}. {english} / {hindi}",
                choices=[
                    ("", "Select / चुनें"),
                    ("yes", "Yes / हाँ"),
                    ("no", "No / नहीं"),
                ],
                required=True,
                widget=forms.RadioSelect(
                    attrs={"class": "health-radio"}
                )
            )

            # Show previously saved answer
            if key in saved_answers:
                answer = saved_answers[key]

                if answer is True:
                    self.initial[key] = "yes"
                elif answer is False:
                    self.initial[key] = "no"

        # Make question list available in template
        self.health_question_fields = [
            (number, self[key])
            for number, (key, english, hindi) in enumerate(
                HEALTH_QUESTIONS, start=1
            )
        ]

        # Apply CSS classes
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.RadioSelect):
                field.widget.attrs["class"] = "health-radio"
            else:
                existing_class = field.widget.attrs.get("class", "")
                field.widget.attrs["class"] = (
                    existing_class + " form-control"
                ).strip()

    def clean(self):
        cleaned_data = super().clean()

        last_donation_date = cleaned_data.get("last_donation_date")
        registration_date = cleaned_data.get("registration_date")

        if last_donation_date and registration_date:
            minimum_allowed_date = subtract_months(
                registration_date, 4
            )

            if last_donation_date > minimum_allowed_date:
                self.add_error(
                    "last_donation_date",
                    "Last donation date must be at least 4 months "
                    "before the registration date."
                )

        return cleaned_data

    def save(self, commit=True):
        donor = super().save(commit=False)

        # Save all 40 questionnaire answers
        answers = {}

        for key, english, hindi in HEALTH_QUESTIONS:
            value = self.cleaned_data.get(key)

            if value == "yes":
                answers[key] = True
            elif value == "no":
                answers[key] = False
            else:
                answers[key] = None

        donor.health_questionnaire = answers

        donor.previous_donation = self.cleaned_data.get(
            "previous_donation"
        )

        if commit:
            donor.save()
            self.save_m2m()

        return donor

# ==================================================
# BLOOD COLLECTION FORM
# ==================================================

class BloodCollectionForm(forms.ModelForm):

    class Meta:
        model = BloodCollection
        fields = [
            "donor",
            "bag_no",
            "component",
            "volume_ml",
            "collection_date",
            "expiry_date",
            "remarks",
        ]

        widgets = {
            "collection_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "expiry_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "remarks": forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)
        super().__init__(*args, **kwargs)

        self.fields["donor"].queryset = (
            Donor.objects.filter(customer=customer, is_active=True)
            if customer else Donor.objects.none()
        )

        for field in self.fields.values():
            field.widget.attrs["class"] = (
                field.widget.attrs.get("class", "") + " form-control"
            ).strip()

    def clean(self):
        cleaned_data = super().clean()
        collection_date = cleaned_data.get("collection_date")
        expiry_date = cleaned_data.get("expiry_date")

        if collection_date and expiry_date and expiry_date <= collection_date:
            self.add_error(
                "expiry_date",
                "Expiry date must be after collection date."
            )

        return cleaned_data


# ==================================================
# BLOOD SCREENING FORM
# ==================================================

class BloodScreeningForm(forms.ModelForm):

    class Meta:
        model = BloodScreening
        fields = [
            "collection",
            "hiv",
            "hbsag",
            "hcv",
            "syphilis",
            "malaria",
            "confirmed_blood_group",
            "blood_group_confirmed",
            "remarks",
        ]

        widgets = {
            "remarks": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)
        super().__init__(*args, **kwargs)

        self.fields["collection"].queryset = (
            BloodCollection.objects.filter(customer=customer)
            if customer else BloodCollection.objects.none()
        )

        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"
            else:
                field.widget.attrs["class"] = "form-control"


# ==================================================
# BLOOD ISSUE FORM
# ==================================================

class BloodIssueForm(forms.Form):

    collection = forms.ModelChoiceField(
        queryset=BloodCollection.objects.none(),
        label="Available Blood Unit",
        widget=forms.Select(attrs={"class": "form-control"})
    )

    issue_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"})
    )

    patient_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"})
    )

    patient_id = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"})
    )

    hospital_ward = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"})
    )

    crossmatch_status = forms.ChoiceField(
        choices=BloodIssue.CROSSMATCH_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"})
    )

    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"})
    )

    def __init__(self, *args, **kwargs):
        customer = kwargs.pop("customer", None)
        super().__init__(*args, **kwargs)

        self.fields["collection"].queryset = (
            BloodCollection.objects.filter(
                customer=customer,
                status="Available"
            )
            if customer else BloodCollection.objects.none()
        )

    def clean(self):
        cleaned_data = super().clean()

        if cleaned_data.get("crossmatch_status") != "Compatible":
            raise forms.ValidationError(
                "Blood issue requires an authorized Compatible crossmatch result."
            )

        return cleaned_data


# ==================================================
# STOCK REPORT FILTER FORM
# ==================================================

class StockReportFilterForm(forms.Form):

    blood_group = forms.ChoiceField(
        required=False,
        choices=[("", "All Blood Groups")] + [
            (group, group) for group in [
                "A+", "A-", "B+", "B-", "O+", "O-",
                "AB+", "AB-", "Unknown"
            ]
        ],
        widget=forms.Select(attrs={"class": "form-control"})
    )

    component = forms.ChoiceField(
        required=False,
        choices=[("", "All Components")] + list(
            BloodCollection.COMPONENT_CHOICES
        ),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    status = forms.ChoiceField(
        required=False,
        choices=[("", "All Status")] + list(
            BloodCollection.STATUS_CHOICES
        ),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    from_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"})
    )

    to_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"})
    )

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("from_date")
        end = cleaned_data.get("to_date")

        if start and end and start > end:
            self.add_error("to_date", "To Date cannot be earlier than From Date.")

        return cleaned_data


# ==================================================
# TRANSACTION HISTORY FILTER FORM
# ==================================================

class TransactionHistoryFilterForm(forms.Form):

    transaction_type = forms.ChoiceField(
        required=False,
        choices=[("", "All Transactions")] + list(
            BloodTransaction.TYPE_CHOICES
        ),
        widget=forms.Select(attrs={"class": "form-control"})
    )

    from_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"})
    )

    to_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"})
    )

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get("from_date")
        end = cleaned_data.get("to_date")

        if start and end and start > end:
            self.add_error("to_date", "To Date cannot be earlier than From Date.")

        return cleaned_data
