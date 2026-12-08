from django import forms

from .models import MAX_MINUTES, MIN_MINUTES, Category, FocusSession


class FocusSessionForm(forms.ModelForm):
    class Meta:
        model = FocusSession
        fields = ["title", "category", "planned_minutes", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # The student can only choose from their OWN categories.
        # (A forged category id from another student is rejected as an invalid choice.)
        self.fields["category"].queryset = Category.objects.filter(user=user)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())  # remove extra spaces
        if len(title) < 3:
            raise forms.ValidationError("Title must be at least 3 characters.")
        return title

    def clean_planned_minutes(self):
        minutes = self.cleaned_data["planned_minutes"]
        if minutes < MIN_MINUTES or minutes > MAX_MINUTES:
            raise forms.ValidationError(f"Planned time must be between {MIN_MINUTES} and {MAX_MINUTES} minutes.")
        return minutes

    def clean_notes(self):
        notes = self.cleaned_data["notes"].strip()
        if len(notes) > 1000:
            raise forms.ValidationError("Notes must be 1000 characters or fewer.")
        return notes


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["name"].widget.attrs["class"] = "form-control"

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if not name:
            raise forms.ValidationError("Category name is required.")
        # "Math" and "math" count as the same name.
        if Category.objects.filter(user=self.user, name__iexact=name).exists():
            raise forms.ValidationError("You already have a category with that name.")
        return name
