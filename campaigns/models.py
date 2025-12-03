from django.db import models

class Campaign(models.Model):
    name = models.CharField(max_length=100)
    geo = models.CharField(max_length=2)
    keitaro_id = models.IntegerField(unique=True)

    def __str__(self):
        return self.name

class CampaignOffer(models.Model):
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="offers")
    keitaro_offer_id = models.IntegerField()
    name = models.CharField(max_length=300, blank=True)

    weight = models.FloatField(default=0)
    frozen = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    pending_deactivation = models.BooleanField(default=False)

    class Meta:
        unique_together = ("campaign", "keitaro_offer_id")

    def __str__(self):
        return f"Offer {self.keitaro_offer_id} ({self.campaign.name})"

