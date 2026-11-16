from django import forms
from .models import SolutionProposal, TeamTask, Comment

class SolutionProposalForm(forms.ModelForm):
    class Meta:
        model = SolutionProposal
        fields = ("title", "approach", "expected_benefits", "requirements", "risks", "success_measure")
        widgets = {
            "title": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Descriptive title for your proposed solution"
            }),
            "approach": forms.Textarea(attrs={
                "rows": 4,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "How does your approach address the core problem? Explain the methodology..."
            }),
            "expected_benefits": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Who benefits and what measurable improvement is expected?"
            }),
            "requirements": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Skills, equipment, materials, partner permissions, or time needed..."
            }),
            "risks": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "Assumptions, potential obstacles, and safety or regulatory considerations..."
            }),
            "success_measure": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none",
                "placeholder": "How will the community know this worked? Target indicator or baseline..."
            }),
        }

class TeamTaskForm(forms.ModelForm):
    class Meta:
        model = TeamTask
        fields = ("title", "description", "priority", "due_date")
        widgets = {
            "title": forms.TextInput(attrs={
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none text-sm",
                "placeholder": "Task title (e.g. Conduct pedestrian lighting count)"
            }),
            "description": forms.Textarea(attrs={
                "rows": 2,
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none text-sm",
                "placeholder": "Details, deliverables, or checklist..."
            }),
            "priority": forms.Select(attrs={
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none text-sm bg-white"
            }),
            "due_date": forms.DateInput(attrs={
                "type": "date",
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 outline-none text-sm"
            }),
        }
