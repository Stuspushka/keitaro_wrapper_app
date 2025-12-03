import logging
import random
import string
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class KeitaroClient:

    def __init__(self):
        self.base = settings.KEITARO_API_URL.rstrip("/")
        self.headers = {
            "Api-Key": settings.KEITARO_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _get(self, path, params=None):
        url = f"{self.base}/{path.lstrip('/')}"
        r = requests.get(url, headers=self.headers, params=params)
        r.raise_for_status()
        return r.json()

    def _post(self, path, data=None, params=None):
        url = f"{self.base}/{path.lstrip('/')}"
        r = requests.post(url, headers=self.headers, json=data or {}, params=params)
        r.raise_for_status()
        return r.json()

    def _put(self, path, data=None, params=None):
        url = f"{self.base}/{path.lstrip('/')}"
        r = requests.put(url, headers=self.headers, json=data or {}, params=params)
        r.raise_for_status()
        return r.json()

    def _delete(self, path, params=None):
        url = f"{self.base}/{path.lstrip('/')}"
        r = requests.delete(url, headers=self.headers, params=params)
        r.raise_for_status()
        return True

    def get_domains(self):
        return self._get("/domains")

    def get_groups(self):
        return self._get("/groups", params={"type": "campaigns"})

    def get_sources(self):
        return self._get("/traffic_sources")

    def get_offers(self):
        return self._get("/offers")

    def get_default_domain_id(self):
        domains = self.get_domains()
        if not domains:
            raise RuntimeError("В Keitaro нет доменов")
        for d in domains:
            if d.get("status") == "active" or d.get("is_active"):
                return d["id"]
        return domains[0]["id"]

    def get_default_group_id(self):
        groups = self.get_groups()
        if not groups:
            raise RuntimeError("В Keitaro нет групп")
        return groups[0]["id"]

    def get_default_source_id(self):
        sources = self.get_sources()
        if not sources:
            raise RuntimeError("В Keitaro нет источников трафика")
        return sources[0]["id"]

    def create_campaign(self, name, domain_id=None, group_id=None, source_id=None):
        domain_id = domain_id or self.get_default_domain_id()
        group_id = group_id or self.get_default_group_id()
        source_id = source_id or self.get_default_source_id()

        alias_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        alias = f"{name.lower().replace(' ', '_')}_{alias_suffix}"

        data = {
            "name": name,
            "alias": alias,
            "group_id": str(group_id),
            "traffic_source_id": source_id,
            "domain_id": domain_id,
        }

        logger.info("Создаём кампанию: %s", data)
        return self._post("/campaigns", data)

    def get_campaign(self, campaign_id):
        return self._get(f"/campaigns/{campaign_id}")

    def list_streams(self, campaign_id):
        return self._get(f"/campaigns/{campaign_id}/streams")

    def create_stream(self, campaign_id, name, schema="redirect", stream_type="regular",
                      action_type=None, action_options=None, filters=None, position=1,
                      state="active", collect_clicks=False):
        if action_type is None or action_options is None:
            raise ValueError("action_type и action_options обязательны")

        data = {
            "campaign_id": campaign_id,
            "schema": schema,
            "type": stream_type,
            "name": name,
            "action_type": action_type,
            "action_options": action_options,
            "state": state,
            "collect_clicks": collect_clicks,
            "filters": filters or [],
            "position": position
        }
        logger.info("Создаём поток: %s", data)
        return self._post("/streams", data)

    def ensure_offers_stream(self, campaign_id, offer_ids, position=2):
        if isinstance(offer_ids, (int, str)):
            offer_ids = [int(offer_ids)]
        else:
            offer_ids = [int(x) for x in offer_ids]

        streams = self.list_streams(campaign_id)
        offers_stream = None
        for s in streams:
            if s.get("name", "").lower().startswith("all → offers"):
                offers_stream = s
                break

        num_offers = len(offer_ids)
        share = 100 // num_offers if num_offers else 100
        offers_data = [{"offer_id": oid, "share": share, "state": "active"} for oid in offer_ids]

        data = {
            "campaign_id": campaign_id,
            "type": "forced",
            "name": "All → Offers",
            "position": position,
            "weight": 0,
            "action_type": "campaign",
            "action_options": {},
            "schema": "landings",
            "state": "active",
            "collect_clicks": False,
            "filters": [],
            "offers": offers_data
        }

        if offers_stream:
            stream_id = offers_stream["id"]
            logger.info("Обновляем поток офферов: %s", data)
            return self._put(f"/streams/{stream_id}", data)
        else:
            logger.info("Создаём поток офферов: %s", data)
            return self._post("/streams", data)

    def create_default_streams(self, campaign_id, geo, offer_ids):
        if isinstance(offer_ids, (int, str)):
            offer_ids = [int(offer_ids)]
        else:
            offer_ids = [int(x) for x in offer_ids]

        geo_filters = [{
            "name": "country",
            "mode": "accept",
            "payload": [geo]
        }]

        try:
            self.create_stream(
                campaign_id=campaign_id,
                name=f"{geo} → Google",
                schema="redirect",
                stream_type="regular",
                action_type="http",
                action_options={"url": "https://www.google.com"},
                filters=geo_filters,
                position=1
            )
        except Exception as e:
            logger.exception("Не удалось создать geo-поток: %s", e)

        try:
            self.ensure_offers_stream(campaign_id, offer_ids, position=2)
        except Exception as e:
            logger.exception("Не удалось создать/обновить offers-поток: %s", e)
