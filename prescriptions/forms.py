from django import forms

class RefillItemForm(forms.Form):
    selected = forms.BooleanField(required=False, label="Select")
    prescription_item_id = forms.IntegerField(widget=forms.HiddenInput)
    medication_name = forms.CharField(required=False, widget=forms.TextInput(attrs={'readonly': 'readonly'}))
    dosage = forms.CharField(required=False, widget=forms.TextInput(attrs={'readonly': 'readonly'}))
    duration_days = forms.IntegerField(required=False, label='Max Days', widget=forms.NumberInput(attrs={'readonly': 'readonly'}))
    requested_days = forms.IntegerField(min_value=1, required=False)

    def clean(self):
        cleaned_data = super().clean()
        selected = cleaned_data.get('selected')
        requested_days = cleaned_data.get('requested_days')
        duration_days = cleaned_data.get('duration_days')

        if selected:
            if requested_days is None:
                raise forms.ValidationError("Please enter requested days for selected medications.")
            if duration_days and requested_days > duration_days:
                raise forms.ValidationError("Requested days cannot exceed the remaining eligible days.")
        return cleaned_data
