from django import forms
from .models import ProblemReport, ReportEvidence

class ProblemReportWizardForm(forms.ModelForm):
    evidence_file = forms.FileField(
        required=False,
        widget=forms.ClearableFileInput(attrs={
            "class": "block w-full text-xs text-zinc-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-zinc-100 file:text-zinc-800 dark:file:bg-zinc-800 dark:file:text-zinc-200 hover:file:bg-zinc-200 cursor-pointer"
        })
    )
    evidence_description = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(attrs={
            "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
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
            "image",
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
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
            }),
            "locality": forms.Select(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
            }),
            "title": forms.TextInput(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
                "placeholder": "What issue did you observe? (e.g. Unlit park walkway after dusk)",
                "hx-get": "/reports/suggest-related/",
                "hx-trigger": "keyup changed delay:500ms",
                "hx-target": "#related-reports-box",
            }),
            "description": forms.Textarea(attrs={
                "rows": 4,
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
                "placeholder": "Describe what you saw, how often it happens, and why it matters to the community...",
            }),
            "affected_group": forms.TextInput(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
                "placeholder": "e.g. Evening pedestrians, students, local residents",
            }),
            "recurrence": forms.Select(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
            }),
            "approximate_location": forms.TextInput(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
                "placeholder": "e.g. Near the west playground gate by Sector 4 road",
            }),
            "public_alias": forms.TextInput(attrs={
                "class": "w-full px-3.5 py-2 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] text-zinc-900 dark:text-zinc-100 outline-none focus:border-zinc-500 text-xs",
                "placeholder": "Leave blank to use your account name/pseudonym",
            }),
        }
