from django import forms
from django.db.models import Q

from .models import Initiative, InitiativeUpdate


class InitiativeForm(forms.ModelForm):
    class Meta:
        model = Initiative
        fields = ("title", "purpose", "intended_outcome", "target_date")
        widgets = {
            "title": forms.TextInput(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "maxlength": 180}),
            "purpose": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 3}),
            "intended_outcome": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 3}),
            "target_date": forms.DateInput(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "type": "date"}),
        }


class InitiativeUpdateForm(forms.ModelForm):
    class Meta:
        model = InitiativeUpdate
        fields = ("title", "content", "new_status")
        widgets = {
            "title": forms.TextInput(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "maxlength": 150}),
            "content": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 3}),
            "new_status": forms.Select(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_status"].required = False
        self.fields["new_status"].choices = [
            choice for choice in self.fields["new_status"].choices
            if choice[0] != Initiative.Status.COMPLETED
        ]


class InitiativeTeamsForm(forms.Form):
    teams = forms.ModelMultipleChoiceField(
        queryset=None,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Teams working on this initiative",
    )

    def __init__(self, *args, challenge, initiative, **kwargs):
        from apps.collaboration.models import Team
        super().__init__(*args, **kwargs)
        self.fields["teams"].queryset = Team.objects.filter(challenge=challenge).filter(
            Q(initiative__isnull=True) | Q(initiative=initiative)
        ).order_by("name")
        self.fields["teams"].initial = initiative.teams.all()

    def save(self, initiative):
        from apps.collaboration.models import Team
        selected = self.cleaned_data["teams"]
        Team.objects.filter(initiative=initiative).exclude(pk__in=selected).update(initiative=None)
        selected.update(initiative=initiative)


class InitiativeOutcomeForm(forms.ModelForm):
    class Meta:
        model = Initiative
        fields = ("result_summary", "limitations", "next_steps")
        widgets = {
            "result_summary": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 3}),
            "limitations": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 3}),
            "next_steps": forms.Textarea(attrs={"class": "w-full rounded-lg border px-3 py-2 text-sm", "rows": 2}),
        }

    def clean(self):
        cleaned = super().clean()
        if len((cleaned.get("result_summary") or "").strip()) < 20:
            self.add_error("result_summary", "Describe the outcome in at least 20 characters.")
        if len((cleaned.get("limitations") or "").strip()) < 10:
            self.add_error("limitations", "Describe what remains uncertain or unresolved.")
        return cleaned
