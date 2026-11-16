from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from .models import User, Profile, Skill
from apps.geography.models import Locality

class CustomUserCreationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
        "placeholder": "Create a secure password"
    }))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
        "placeholder": "Confirm password"
    }))

    class Meta:
        model = User
        fields = ("email", "display_name")
        widgets = {
            "email": forms.EmailInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
                "placeholder": "you@example.com"
            }),
            "display_name": forms.TextInput(attrs={
                "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
                "placeholder": "Pseudonym or Public Name (e.g. Maya R.)"
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get("password")
        p2 = cleaned_data.get("password_confirm")
        if p1 and p2 and p1 != p2:
            self.add_error("password_confirm", "Passwords do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user

class EmailLoginForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={
        "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
        "placeholder": "you@example.com"
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": "w-full px-4 py-2.5 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none transition",
        "placeholder": "Your password"
    }))

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        password = cleaned_data.get("password")
        if email and password:
            user = authenticate(email=email, password=password)
            if not user:
                raise forms.ValidationError("Invalid email or password.")
            self.user = user
        return cleaned_data

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ("bio", "locality", "skills", "interests", "public_profile_visibility")
        widgets = {
            "bio": forms.Textarea(attrs={
                "rows": 3,
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none",
                "placeholder": "Briefly describe your background, interests or civic passions..."
            }),
            "locality": forms.Select(attrs={
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none"
            }),
            "skills": forms.SelectMultiple(attrs={
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none"
            }),
            "interests": forms.SelectMultiple(attrs={
                "class": "w-full px-4 py-2 rounded-lg border border-neutral-300 focus:ring-2 focus:ring-emerald-600 focus:border-transparent outline-none"
            }),
        }
