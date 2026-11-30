from django import forms

from .models import AuthorityResponse


class AuthorityResponseForm(forms.ModelForm):
    class Meta:
        model = AuthorityResponse
        fields = ("response_type", "content", "external_reference")
        widgets = {
            "response_type": forms.Select(attrs={"class": "w-full rounded-lg border px-3 py-2 text-xs"}),
            "content": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-xs", "rows": 4}),
            "external_reference": forms.URLInput(attrs={"class": "w-full rounded-lg border px-3 py-2 text-xs"}),
        }
