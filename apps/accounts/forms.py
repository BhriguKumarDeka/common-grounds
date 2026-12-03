from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from .models import User, Profile, VerificationRequest, ModeratorApplication

_INPUT_CLS = "w-full px-4 py-2.5 rounded-2xl border border-zinc-200/90 dark:border-zinc-800 bg-zinc-100/75 dark:bg-zinc-900/80 text-zinc-950 dark:text-zinc-50 placeholder-zinc-400 dark:placeholder-zinc-500 focus:bg-white dark:focus:bg-zinc-900 focus:ring-2 focus:ring-[#0094FC]/25 focus:border-[#0094FC] outline-none transition text-sm"

class CustomUserCreationForm(forms.ModelForm):
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={
            "class": _INPUT_CLS,
            "placeholder": "Password",
            "autocomplete": "new-password",
            "minlength": "8",
        }),
    )
    password_confirm = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": _INPUT_CLS,
            "placeholder": "Confirm password",
            "autocomplete": "new-password",
            "minlength": "8",
        }),
    )

    class Meta:
        model = User
        fields = ("email", "display_name")
        widgets = {
            "email": forms.EmailInput(attrs={
                "class": _INPUT_CLS,
                "placeholder": "you@example.com",
                "autocomplete": "email",
            }),
            "display_name": forms.TextInput(attrs={
                "class": _INPUT_CLS,
                "placeholder": "Display name",
                "autocomplete": "name",
                "minlength": "2",
                "required": True,
            }),
        }

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_display_name(self):
        name = (self.cleaned_data.get("display_name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Display name must be at least 2 characters.")
        return name

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            temp_user = User(
                email=self.cleaned_data.get("email", ""),
                display_name=self.cleaned_data.get("display_name", ""),
            )
            validate_password(password, user=temp_user)
        return password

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
        "class": _INPUT_CLS,
        "placeholder": "you@example.com",
        "autocomplete": "email",
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": _INPUT_CLS,
        "placeholder": "Your password",
        "autocomplete": "current-password",
    }))

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()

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
        fields = (
            "bio",
            "locality",
            "skills",
            "interests",
            "public_profile_visibility",
            "email_notifications",
            "avatar_style",
            "profile_image",
        )
        widgets = {
            "bio": forms.Textarea(attrs={
                "rows": 4,
                "class": _INPUT_CLS + " resize-none",
                "placeholder": "Tell neighbours about yourself..."
            }),
            "locality": forms.Select(attrs={
                "class": _INPUT_CLS
            }),
            "skills": forms.CheckboxSelectMultiple(),
            "interests": forms.CheckboxSelectMultiple(),
            "avatar_style": forms.Select(attrs={"class": _INPUT_CLS}),
            "profile_image": forms.ClearableFileInput(attrs={"class": _INPUT_CLS + " file:mr-3", "accept": "image/*"}),
        }

    def clean_profile_image(self):
        image = self.cleaned_data.get("profile_image")
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Choose an image smaller than 5 MB.")
        return image


class VerificationRequestForm(forms.ModelForm):
    class Meta:
        model = VerificationRequest
        fields = ("badge_type", "domain_summary", "credential_notes", "supporting_document")
        widgets = {
            "badge_type": forms.Select(attrs={"class": _INPUT_CLS}),
            "domain_summary": forms.TextInput(attrs={
                "class": _INPUT_CLS,
                "placeholder": "e.g. Civil Engineer, Hydrology Specialist, Ward Volunteer Lead",
            }),
            "credential_notes": forms.Textarea(attrs={
                "rows": 3,
                "class": _INPUT_CLS + " resize-none",
                "placeholder": "Describe relevant credentials, community work, or certifications...",
            }),
            "supporting_document": forms.ClearableFileInput(attrs={"class": _INPUT_CLS + " file:mr-3"}),
        }


class ModeratorApplicationForm(forms.ModelForm):
    class Meta:
        model = ModeratorApplication
        fields = ("locality", "motivation", "experience")
        widgets = {
            "locality": forms.Select(attrs={"class": _INPUT_CLS}),
            "motivation": forms.Textarea(attrs={
                "rows": 3,
                "class": _INPUT_CLS + " resize-none",
                "placeholder": "Why would you like to help review civic reports responsibly?",
            }),
            "experience": forms.Textarea(attrs={
                "rows": 3,
                "class": _INPUT_CLS + " resize-none",
                "placeholder": "Optional prior mediation, community coordination, or civic verification experience",
            }),
        }
