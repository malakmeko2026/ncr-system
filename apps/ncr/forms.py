from django import forms
from django.utils.translation import gettext_lazy as _
from .models import NCR, NCRStage


class NCRForm(forms.ModelForm):
    class Meta:
        model = NCR
        fields = [
            'ncr_number', 'old_number', 'project_name', 'description',
            'engineer', 'discovery_date'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'discovery_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        labels = {
            'ncr_number': _('NCR #'),
            'old_number': _('Contract #'),
            'project_name': _('Project / Customer'),
            'description': _('Description'),
            'engineer': _('Responsible Engineer'),
            'discovery_date': _('Discovery Date'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if field.widget.attrs.get('class') is None:
                field.widget.attrs.update({'class': 'form-control'})


class NCRStageForm(forms.ModelForm):
    start_date = forms.DateTimeField(
        required=False,
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'})
    )
    end_date = forms.DateTimeField(
        required=False,
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'})
    )

    class Meta:
        model = NCRStage
        fields = ['start_date', 'end_date', 'remarks', 'is_completed']
        widgets = {
            'remarks': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }
        labels = {
            'start_date': _('Start Date'),
            'end_date': _('Installation End'),
            'remarks': _('Remarks'),
            'is_completed': _('Completed'),
        }
