from datetime import date
from django import forms
from .models import Booking, Payment


class BookingCreateForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = [
            'service_category',
            'title',
            'description',
            'service_address',
            'city',
            'scheduled_date',
            'scheduled_time',
        ]
        widgets = {
            'service_category': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Install Ceiling Fan & Fix Switchboard'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Describe the issue, required tools/parts, and any special instructions...'
            }),
            'service_address': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'House #, Street, Sector / Phase (e.g. House 14-B, DHA Phase 5)'
            }),
            'city': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Lahore, Karachi, Rawalpindi'
            }),
            'scheduled_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
                'min': date.today().isoformat(),
            }),
            'scheduled_time': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time',
            }),
        }

    def __init__(self, *args, provider=None, **kwargs):
        super().__init__(*args, **kwargs)
        if provider is not None:
            cats = provider.categories.filter(is_active=True)
            if cats.exists():
                self.fields['service_category'].queryset = cats
            if provider.city and not self.initial.get('city'):
                self.initial['city'] = provider.city

    def clean_scheduled_date(self):
        d = self.cleaned_data.get('scheduled_date')
        if d and d < date.today():
            raise forms.ValidationError("Scheduled date cannot be in the past.")
        return d


class BookingRescheduleForm(forms.ModelForm):
    class Meta:
        model = Booking
        fields = ['scheduled_date', 'scheduled_time', 'reschedule_note']
        widgets = {
            'scheduled_date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
                'min': date.today().isoformat(),
            }),
            'scheduled_time': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time',
            }),
            'reschedule_note': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optional reason for rescheduling...'
            }),
        }

    def clean_scheduled_date(self):
        d = self.cleaned_data.get('scheduled_date')
        if d and d < date.today():
            raise forms.ValidationError("New scheduled date cannot be in the past.")
        return d


class BookingCancelForm(forms.Form):
    cancellation_reason = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Please provide a brief reason for cancellation...'
        })
    )


class PaymentMethodForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['method']
        widgets = {
            'method': forms.RadioSelect(attrs={'class': 'form-check-input'}),
        }
