from django import forms
from .models import Review


class ReviewCreateForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(
                choices=[(5, '5 ★ - Excellent'), (4, '4 ★ - Very Good'), (3, '3 ★ - Good'), (2, '2 ★ - Fair'), (1, '1 ★ - Poor')],
                attrs={'class': 'form-select'}
            ),
            'comment': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Share your experience with punctuality, workmanship, and pricing...'
            }),
        }


class ProviderReplyForm(forms.Form):
    provider_reply = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 2,
            'placeholder': 'Write a polite response to this review...'
        })
    )


class ReviewFlagForm(forms.Form):
    flag_reason = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Why is this review inappropriate? (e.g. Spam, abusive language, fake review)'
        })
    )
