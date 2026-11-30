from django import forms

from .models import Challenge, ChallengeUpdate, Milestone, OutcomeReport

_INPUT_CLASS = "w-full rounded-lg border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-black px-3 py-2 text-xs text-zinc-900 dark:text-zinc-100"


class ChallengeCreateForm(forms.ModelForm):
    class Meta:
        model = Challenge
        fields = (
            "title",
            "category",
            "locality",
            "problem_statement",
            "background",
            "desired_outcome",
            "scope_in",
            "scope_out",
            "stage",
        )
        widgets = {
            "title": forms.TextInput(attrs={"class": _INPUT_CLASS, "maxlength": 200}),
            "category": forms.Select(attrs={"class": _INPUT_CLASS}),
            "locality": forms.Select(attrs={"class": _INPUT_CLASS}),
            "problem_statement": forms.Textarea(attrs={"rows": 3, "class": _INPUT_CLASS}),
            "background": forms.Textarea(attrs={"rows": 3, "class": _INPUT_CLASS}),
            "desired_outcome": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "scope_in": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "scope_out": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "stage": forms.Select(attrs={"class": _INPUT_CLASS}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["stage"].choices = [
            (Challenge.Stage.OPEN_CONTRIBUTIONS, Challenge.Stage.OPEN_CONTRIBUTIONS.label),
            (Challenge.Stage.TEAM_FORMATION, Challenge.Stage.TEAM_FORMATION.label),
            (Challenge.Stage.DRAFT, Challenge.Stage.DRAFT.label),
        ]


class MilestoneForm(forms.ModelForm):
    class Meta:
        model = Milestone
        fields = ("title", "description", "target_date", "status")
        widgets = {
            "title": forms.TextInput(attrs={"class": _INPUT_CLASS, "maxlength": 150}),
            "description": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "target_date": forms.DateInput(attrs={"type": "date", "class": _INPUT_CLASS}),
            "status": forms.Select(attrs={"class": _INPUT_CLASS}),
        }


class ChallengeUpdateForm(forms.ModelForm):
    class Meta:
        model = ChallengeUpdate
        fields = ("title", "update_type", "content")
        widgets = {
            "title": forms.TextInput(attrs={"class": _INPUT_CLASS, "maxlength": 150}),
            "update_type": forms.Select(attrs={"class": _INPUT_CLASS}),
            "content": forms.Textarea(attrs={"rows": 3, "class": _INPUT_CLASS}),
        }


class OutcomeReportForm(forms.ModelForm):
    class Meta:
        model = OutcomeReport
        fields = ("classification", "approach", "participants", "activities", "results", "limitations", "next_steps")
        widgets = {
            "classification": forms.Select(attrs={"class": _INPUT_CLASS}),
            "approach": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "participants": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "activities": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "results": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "limitations": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
            "next_steps": forms.Textarea(attrs={"rows": 2, "class": _INPUT_CLASS}),
        }

class ChallengePriorityForm(forms.ModelForm):
    class Meta:
        model = Challenge
        fields = (
            "priority_severity",
            "priority_impact",
            "priority_urgency",
            "priority_evidence",
            "priority_reason",
            "urgent_review",
            "urgent_review_reason",
        )
        widgets = {
            "priority_severity": forms.Select(choices=[("", "Not assessed"), *[(i, f"{i} / 5") for i in range(1, 6)]], attrs={"class": _INPUT_CLASS}),
            "priority_impact": forms.Select(choices=[("", "Not assessed"), *[(i, f"{i} / 5") for i in range(1, 6)]], attrs={"class": _INPUT_CLASS}),
            "priority_urgency": forms.Select(choices=[("", "Not assessed"), *[(i, f"{i} / 5") for i in range(1, 6)]], attrs={"class": _INPUT_CLASS}),
            "priority_evidence": forms.Select(choices=[("", "Not assessed"), *[(i, f"{i} / 5") for i in range(1, 6)]], attrs={"class": _INPUT_CLASS}),
            "priority_reason": forms.Textarea(attrs={"rows": 2, "maxlength": 2000, "class": _INPUT_CLASS}),
            "urgent_review_reason": forms.Textarea(attrs={"rows": 2, "maxlength": 2000, "class": _INPUT_CLASS}),
        }

    def clean(self):
        cleaned = super().clean()
        factor_fields = ("priority_severity", "priority_impact", "priority_urgency", "priority_evidence")
        provided = [cleaned.get(field) is not None for field in factor_fields]
        if any(provided) and not all(provided):
            raise forms.ValidationError("Complete all four factors or leave the assessment blank.")
        if all(provided) and len((cleaned.get("priority_reason") or "").strip()) < 10:
            self.add_error("priority_reason", "Explain the assessment in at least 10 characters.")
        if not any(provided):
            cleaned["priority_reason"] = ""
        if cleaned.get("urgent_review") and len((cleaned.get("urgent_review_reason") or "").strip()) < 10:
            self.add_error("urgent_review_reason", "Explain the urgent review request in at least 10 characters.")
        if not cleaned.get("urgent_review"):
            cleaned["urgent_review_reason"] = ""
        return cleaned


class OutcomeVerificationForm(forms.Form):
    verification_status = forms.ChoiceField(
        choices=[
            (value, label)
            for value, label in OutcomeReport.VerificationStatus.choices
            if value != "claimed"
        ]
    )
    verification_notes = forms.CharField(min_length=20, max_length=3000, widget=forms.Textarea(attrs={"rows": 3}))
