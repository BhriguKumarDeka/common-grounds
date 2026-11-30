from django import forms
from .models import ProblemReport, ReportEvidence


_QUICK_INPUT = "w-full rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-[#0e0e11] px-3.5 py-2 text-sm text-zinc-900 dark:text-zinc-100 outline-none focus:border-[#0094FC] focus:ring-2 focus:ring-[#0094FC]/15"

class ProblemReportWizardForm(forms.ModelForm):
    evidence_public = forms.BooleanField(
        required=False,
        label="Make uploaded evidence publicly visible if this report is accepted",
        widget=forms.CheckboxInput(attrs={"class": "rounded border-zinc-300"}),
    )
    evidence_file = forms.ImageField(
        required=False,
        widget=forms.ClearableFileInput(attrs={
            "class": "block w-full text-xs text-zinc-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-zinc-100 file:text-zinc-800 dark:file:bg-zinc-800 dark:file:text-zinc-200 hover:file:bg-zinc-200 cursor-pointer"
        })
    )

    def clean_evidence_file(self):
        image = self.cleaned_data.get("evidence_file")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose an image smaller than 5 MB.")
        if image and getattr(image.image, "format", None) not in {"JPEG", "PNG", "WEBP", "GIF"}:
            raise forms.ValidationError("Use a JPEG, PNG, WebP, or GIF image.")
        return image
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
            "latitude",
            "longitude",
            "has_map_pin",
            "location_public",
            "public_alias",
        )
        widgets = {
            "latitude": forms.HiddenInput(),
            "longitude": forms.HiddenInput(),
            "has_map_pin": forms.HiddenInput(),
            "location_public": forms.CheckboxInput(attrs={"class": "rounded border-zinc-300"}),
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


class QuickProblemReportForm(forms.ModelForm):
    """Small composer form; intentionally asks only for an actionable summary."""
    evidence_public = forms.BooleanField(required=False, widget=forms.CheckboxInput(attrs={"class": "rounded border-zinc-300"}))

    class Meta:
        model = ProblemReport
        fields = ("title", "description", "category", "locality", "approximate_location", "latitude", "longitude", "location_public", "image", "evidence_public")
        widgets = {
            "title": forms.TextInput(attrs={"class": _QUICK_INPUT, "maxlength": 200}),
            "description": forms.Textarea(attrs={"class": _QUICK_INPUT, "rows": 4}),
            "category": forms.Select(attrs={"class": _QUICK_INPUT}),
            "locality": forms.Select(attrs={"class": _QUICK_INPUT}),
            "approximate_location": forms.TextInput(attrs={"class": _QUICK_INPUT}),
            "latitude": forms.HiddenInput(),
            "longitude": forms.HiddenInput(),
            "image": forms.ClearableFileInput(attrs={"accept": "image/*"}),
            "location_public": forms.CheckboxInput(attrs={"class": "rounded border-zinc-300"}),
        }

    def clean(self):
        cleaned = super().clean()
        latitude = cleaned.get("latitude")
        longitude = cleaned.get("longitude")
        if (latitude is None) != (longitude is None):
            raise forms.ValidationError("Choose a complete map location, or leave the pin unset.")
        if latitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise forms.ValidationError("The map pin is outside the valid coordinate range.")
        return cleaned

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose an image smaller than 5 MB.")
        if image and getattr(image.image, "format", None) not in {"JPEG", "PNG", "WEBP", "GIF"}:
            raise forms.ValidationError("Use a JPEG, PNG, WebP, or GIF image.")
        return image

    def save(self, commit=True):
        report = super().save(commit=False)
        report.affected_group = "Local community"
        report.has_map_pin = report.latitude is not None and report.longitude is not None
        report.recurrence = ProblemReport.Recurrence.RECURRING
        if commit:
            report.save()
        return report
