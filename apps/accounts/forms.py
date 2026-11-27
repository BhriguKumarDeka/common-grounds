from django import forms
from django.contrib.auth import authenticate
from .models import User, Profile, Skill

_INPUT_CLS = "w-full px-4 py-2.5 rounded-2xl border border-zinc-200/90 dark:border-zinc-800 bg-zinc-100/75 dark:bg-zinc-900/80 text-zinc-950 dark:text-zinc-50 placeholder-zinc-400 dark:placeholder-zinc-500 focus:bg-white dark:focus:bg-zinc-900 focus:ring-2 focus:ring-[#0094FC]/25 focus:border-[#0094FC] outline-none transition text-sm"

class CustomUserCreationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": _INPUT_CLS,
        "placeholder": "Password"
    }))
    password_confirm = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": _INPUT_CLS,
        "placeholder": "Confirm password"
    }))

    class Meta:
        model = User
        fields = ("email", "display_name")
        widgets = {
            "email": forms.EmailInput(attrs={
                "class": _INPUT_CLS,
                "placeholder": "you@example.com"
            }),
            "display_name": forms.TextInput(attrs={
                "class": _INPUT_CLS,
                "placeholder": "Display name"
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
        "class": _INPUT_CLS,
        "placeholder": "you@example.com"
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        "class": _INPUT_CLS,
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
        fields = ("bio", "locality", "skills", "interests", "public_profile_visibility", "avatar_style", "profile_image")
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
