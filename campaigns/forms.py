from django import forms

class CampaignForm(forms.Form):
    name = forms.CharField(
        max_length=100,
        label="Название кампании",
        widget=forms.TextInput(attrs={"class": "form-control"})
    )
    geo = forms.CharField(
        max_length=2,
        label="GEO (код страны)",
        widget=forms.HiddenInput(attrs={"id": "id_geo"})
    )
    offer_ids = forms.CharField(
        label="ID офферов",
        required=False,
        widget=forms.HiddenInput(attrs={"id": "id_offer_ids"})
    )

    def clean_offer_ids(self):
        data = self.cleaned_data["offer_ids"]
        if not data:
            return []
        return [int(x) for x in data.split(",") if x.strip().isdigit()]
