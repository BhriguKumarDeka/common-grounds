from django import forms
from .models import ProblemReport, ReportEvidence

class ProblemReportWizardForm(forms.ModelForm):
    evidence_file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(attrs={
            "class": "block w-full text-sm text-neutral-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-semibold file:bg-emerald-50 file:text-emerald-700 hover:file:bg-emerald-100 cursor-pointer"
        })
    )
    evidence_description = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={
            "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none text-sm",
            "placeholder": "Brief caption for this evidence..."
        })
    )

    class Meta:
        model = ProblemReport
        fields = (
            "category",
            "locality",
            "title",
            "description",
            "affected_group",
            "recurrence",
            "approximate_location",
            "latitude",
            "longitude",
            "has_map_pin",
            "public_alias",
        )
        widgets = {
            "latitude": forms.HiddenInput(),
            "longitude": forms.HiddenInput(),
            "has_map_pin": forms.HiddenInput(),
            "category": forms.Select(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none bg-white",
            }),
            "locality": forms.Select(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none bg-white",
            }),
            "title": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "What issue did you observe? (e.g. Unlit park walkway after dusk)",
                "hx-get": "/reports/suggest-related/",
                "hx-trigger": "keyup changed delay:500ms",
                "hx-target": "#related-reports-box",
            }),
            "description": forms.Textarea(attrs={
                "rows": 4,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Describe what you saw, how often it happens, and why it matters to the community...",
            }),
            "affected_group": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "e.g. Evening pedestrians, students, local residents",
            }),
            "recurrence": forms.Select(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none bg-white",
            }),
            "approximate_location": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "e.g. Near the west playground gate by Sector 4 road",
            }),
            "public_alias": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Leave blank to use your account name/pseudonym",
            }),
        }
