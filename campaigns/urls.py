from django.urls import path
from .views import CampaignCreateView, CampaignEditView, offer_autocomplete, geo_autocomplete

urlpatterns = [
    path("create_campaign/", CampaignCreateView.as_view(), name="create_campaign"),
    path("campaign/<int:campaign_id>/edit/", CampaignEditView.as_view(), name="edit_campaign"),
    path("offer_autocomplete/", offer_autocomplete, name="offer_autocomplete"),
    path("geo_autocomplete/", geo_autocomplete, name="geo_autocomplete"),
]
