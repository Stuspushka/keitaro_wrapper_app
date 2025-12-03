from django.views import View
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db import models

from .models import Campaign, CampaignOffer
from .forms import CampaignForm
from .client import KeitaroClient


class KeitaroMixin:
    def get_client(self):
        return KeitaroClient()

    def get_campaign(self, campaign_id):
        return get_object_or_404(Campaign, pk=campaign_id)

    def recalc_weights(self, campaign):
        offers = campaign.offers.filter(active=True, pending_deactivation=False)
        frozen_total = offers.filter(frozen=True).aggregate(total=models.Sum('weight'))['total'] or 0
        unfrozen = offers.filter(frozen=False)
        if unfrozen.exists():
            remaining_weight = 100 - frozen_total
            even_weight = remaining_weight / unfrozen.count()
            unfrozen.update(weight=even_weight)


class CampaignCreateView(View):
    template_name = "keitaro/create_campaign.html"

    def get(self, request):
        form = CampaignForm()
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        form = CampaignForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data["name"]
            geo = form.cleaned_data["geo"]
            offer_ids = form.cleaned_data["offer_ids"]

            client = KeitaroClient()
            try:
                campaign_data = client.create_campaign(name)

                campaign = Campaign.objects.create(
                    name=name,
                    geo=geo,
                    keitaro_id=campaign_data["id"]
                )

                for oid in offer_ids:
                    offer_info = next((o for o in client.get_offers() if o["id"] == oid), None)
                    if offer_info:
                        CampaignOffer.objects.create(
                            campaign=campaign,
                            keitaro_offer_id=oid,
                            name=offer_info.get("name", ""),
                            weight=0,
                            frozen=False,
                            active=True,
                        )

                client.create_default_streams(campaign_id=campaign.keitaro_id, geo=geo, offer_ids=offer_ids)

                messages.success(request, f"Кампания '{name}' успешно создана!")
                return redirect("edit_campaign", campaign_id=campaign.id)

            except Exception as e:
                messages.error(request, f"Ошибка при создании кампании: {e}")

        return render(request, self.template_name, {"form": form})


@method_decorator(csrf_exempt, name="dispatch")
class CampaignEditView(View, KeitaroMixin):
    template_name = "keitaro/edit_campaign.html"

    def get(self, request, campaign_id):
        campaign = self.get_campaign(campaign_id)
        offers = campaign.offers.all()
        return render(request, self.template_name, {
            "campaign": campaign,
            "offers": offers
        })

    def post(self, request, campaign_id):
        campaign = self.get_campaign(campaign_id)
        client = self.get_client()
        action = request.POST.get("action")

        if action == "add_offer":
            offer_id = request.POST.get("offer_id")
            if not offer_id:
                return JsonResponse({"status": "error", "message": "offer_id отсутствует"})

            offers = client.get_offers()
            offer = next((o for o in offers if str(o["id"]) == str(offer_id)), None)
            if not offer:
                return JsonResponse({"status": "error", "message": "Оффер не найден"})

            CampaignOffer.objects.create(
                campaign=campaign,
                keitaro_offer_id=offer_id,
                name=offer["name"],
                weight=0,
                frozen=False,
                active=True
            )

            current_offer_ids = list(campaign.offers.filter(active=True).values_list('keitaro_offer_id', flat=True))
            client.ensure_offers_stream(campaign.keitaro_id, current_offer_ids)

            self.recalc_weights(campaign)
            return JsonResponse({"status": "ok"})

        elif action == "get_offers":
            offers = campaign.offers.all()
            data = [
                {
                    "id": o.id,
                    "keitaro_id": o.keitaro_offer_id,
                    "name": o.name,
                    "weight": o.weight,
                    "frozen": o.frozen,
                    "active": o.active,
                    "pending_deactivation": o.pending_deactivation,
                }
                for o in offers
            ]
            return JsonResponse(data, safe=False)

        elif action == "toggle_freeze":
            offer_id = request.POST.get("offer_id")
            offer = get_object_or_404(CampaignOffer, pk=offer_id)
            offer.frozen = not offer.frozen
            offer.save()
            self.recalc_weights(offer.campaign)
            return JsonResponse({"status": "ok", "frozen": offer.frozen})

        elif action == "toggle_active":
            offer_id = request.POST.get("offer_id")
            offer = get_object_or_404(CampaignOffer, pk=offer_id)
            client = self.get_client()

            if offer.active and offer.pending_deactivation:
                offer.pending_deactivation = False
                offer.active = True
                current_offer_ids = list(
                    offer.campaign.offers.filter(active=True, pending_deactivation=False)
                    .values_list('keitaro_offer_id', flat=True)
                ) + [offer.keitaro_offer_id]
                client.ensure_offers_stream(offer.campaign.keitaro_id, current_offer_ids)
            elif offer.active:
                offer.pending_deactivation = True
            else:
                offer.active = True
                offer.pending_deactivation = False
                current_offer_ids = list(
                    offer.campaign.offers.filter(active=True, pending_deactivation=False)
                    .values_list('keitaro_offer_id', flat=True)
                ) + [offer.keitaro_offer_id]
                client.ensure_offers_stream(offer.campaign.keitaro_id, current_offer_ids)

            offer.save()
            self.recalc_weights(offer.campaign)
            return JsonResponse({
                "status": "ok",
                "active": offer.active,
                "pending_deactivation": offer.pending_deactivation
            })

        elif action == "confirm_deactivation":
            offers = campaign.offers.filter(pending_deactivation=True)
            for o in offers:
                try:
                    if o.keitaro_offer_id:
                        remaining_offer_ids = list(
                            campaign.offers.filter(active=True, pending_deactivation=False)
                            .exclude(pk=o.pk)
                            .values_list('keitaro_offer_id', flat=True)
                        )
                        client.ensure_offers_stream(campaign.keitaro_id, remaining_offer_ids)
                except Exception as e:
                    return JsonResponse({"status": "error", "message": f"Ошибка Keitaro: {e}"})
                o.active = False
                o.pending_deactivation = False
                o.save()

        return JsonResponse({"status": "error", "message": "Unknown action"})


def offer_autocomplete(request):
    q = request.GET.get("q", "").lower()
    client = KeitaroClient()
    offers = client.get_offers()
    results = [{"id": o["id"], "text": o["name"]} for o in offers if q in o["name"].lower()][:20]
    return JsonResponse(results, safe=False)


def geo_autocomplete(request):
    import requests
    query = request.GET.get("q", "").strip()
    if not query:
        return JsonResponse([], safe=False)

    try:
        resp = requests.get(f"https://restcountries.com/v3.1/name/{query}", timeout=5)
        resp.raise_for_status()
        countries = resp.json()
    except requests.RequestException:
        return JsonResponse([], safe=False)

    results = []
    for c in countries:
        name = c.get("name", {}).get("common", "")
        code = c.get("cca2", "")
        results.append({"id": code, "text": f"{name} ({code})"})

    return JsonResponse(results[:20], safe=False)
