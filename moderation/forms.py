from django import forms
from .models import Report


class ComplaintCreateForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['subject', 'description']
        widgets = {
            'subject': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Brief summary of your complaint or issue...'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Provide full details, dates, and what resolution you are seeking...'
            }),
        }


class ReportResolutionForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ['status', 'admin_resolution']
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'admin_resolution': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Document your resolution decision and actions taken...'
            }),
        }
