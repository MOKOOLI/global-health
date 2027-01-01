"""Public, non-binding API plan catalogue.

This endpoint documents the rate-limit tiers that already exist in apikeys.py.
It does not create subscriptions, accept payments, grant entitlements or imply
that any source licence permits commercial redistribution.
"""
from __future__ import annotations

from .apikeys import TIERS

PLAN_CATALOGUE = {
    "anonymous": {
        "label": {"en": "Public", "fa": "عمومی"},
        "key_required": False,
        "issuance": "automatic",
        "description": {
            "en": "Public exploration without an API key.",
            "fa": "کاوش عمومی بدون نیاز به کلید API.",
        },
        "capabilities": ["public_read_api"],
        "commercial_status": "not_a_paid_plan",
    },
    "free": {
        "label": {"en": "Free API key", "fa": "کلید API رایگان"},
        "key_required": True,
        "issuance": "operator_issued",
        "description": {
            "en": "A manually issued key for modest research and integration experiments.",
            "fa": "کلید صادرشده توسط مدیر برای پژوهش و آزمایش یکپارچه‌سازی در مقیاس محدود.",
        },
        "capabilities": ["public_read_api", "identified_usage"],
        "commercial_status": "not_a_paid_plan",
    },
    "academic": {
        "label": {"en": "Academic", "fa": "دانشگاهی"},
        "key_required": True,
        "issuance": "operator_issued",
        "description": {
            "en": "A manually issued research tier; institutional eligibility is reviewed by an operator.",
            "fa": "سطح پژوهشی با صدور دستی؛ شرایط دانشگاهی توسط مدیر بررسی می‌شود.",
        },
        "capabilities": ["public_read_api", "identified_usage", "research_workflows"],
        "commercial_status": "pilot_only_no_billing",
    },
    "pro": {
        "label": {"en": "Professional", "fa": "حرفه‌ای"},
        "key_required": True,
        "issuance": "operator_issued",
        "description": {
            "en": "A higher-throughput key issued by an operator for approved evaluation. This is not an active subscription.",
            "fa": "کلید با ظرفیت درخواست بالاتر برای ارزیابی تأییدشده؛ اشتراک پولی فعال نیست.",
        },
        "capabilities": ["public_read_api", "identified_usage", "higher_rate_limit"],
        "commercial_status": "evaluation_only_no_billing",
    },
}


def public_plan_catalogue() -> dict:
    """Return stable public metadata with limits sourced from the actual limiter."""
    return {
        "billing_enabled": False,
        "self_service_signup": False,
        "currency": None,
        "pricing": None,
        "plans": [
            {
                "id": plan_id,
                **details,
                "requests_per_minute": TIERS[plan_id],
            }
            for plan_id, details in PLAN_CATALOGUE.items()
        ],
        "disclaimer": {
            "en": (
                "These are API access and rate-limit profiles, not subscription offers. "
                "No payment is collected. Commercial data reuse remains subject to each source's terms."
            ),
            "fa": (
                "این موارد پروفایل دسترسی و محدودیت API هستند، نه پیشنهاد اشتراک. "
                "هیچ پرداختی دریافت نمی‌شود و استفاده تجاری از داده‌ها تابع مجوز هر منبع است."
            ),
        },
    }
