from app.schemas import EvidencePayload
from app.detectors.price import detect_hidden_costs, detect_misleading_discount
from app.detectors.cart import detect_cart
from app.detectors.subscription import detect_subscription
from app.detectors.popup import detect_popups
from app.detectors.fusion import run_detectors, fuse
from conftest import payload, T0


def P(**kw):
    return EvidencePayload(**payload(**kw))


def test_hidden_fee_undisclosed_suspicious():
    p = P(totals=[{"stage": "product", "amount": 1000, "t": T0}, {"stage": "checkout", "amount": 1150, "t": T0 + 5}],
          charges=[{"kind": "convenience", "amount": 150, "stage": "checkout", "text": "Convenience fee", "t": T0 + 5}])
    f = detect_hidden_costs(p)
    assert f.verdict in ("suspicious", "strong_evidence")
    assert f.verdict == "suspicious"  # one fee: not strong
    assert "price_change" in {e.kind for e in f.evidence}


def test_hidden_multiple_fees_strong():
    p = P(totals=[{"stage": "product", "amount": 1000}, {"stage": "checkout", "amount": 1300}],
          charges=[{"kind": "convenience", "amount": 150, "stage": "checkout"}, {"kind": "handling", "amount": 150, "stage": "checkout"}])
    assert detect_hidden_costs(p).verdict == "strong_evidence"


def test_shipping_and_tax_alone_not_flagged():
    p = P(totals=[{"stage": "product", "amount": 1000}, {"stage": "checkout", "amount": 1230}],
          charges=[{"kind": "shipping", "amount": 50, "stage": "checkout"}, {"kind": "tax", "amount": 180, "stage": "checkout"}])
    assert detect_hidden_costs(p).verdict == "normal"


def test_fee_disclosed_earlier_not_flagged():
    p = P(totals=[{"stage": "product", "amount": 1000}, {"stage": "checkout", "amount": 1100}],
          charges=[{"kind": "convenience", "amount": 100, "stage": "checkout"}],
          disclosures=[{"text": "Convenience fee applies at checkout", "stage": "product"}])
    assert detect_hidden_costs(p).verdict == "normal"


def test_no_charge_data_not_applicable():
    assert detect_hidden_costs(P()) is None


def test_misleading_discount():
    p = P(offers=[{"id": "o", "obs": [{"t": T0, "price": 800.0, "original_price": 1000.0, "discount_text": "70% off"}]}])
    assert detect_misleading_discount(p).verdict == "suspicious"
    p = P(offers=[{"id": "o", "obs": [{"t": T0, "price": 800.0, "original_price": 1000.0, "discount_text": "20% off"}]}])
    assert detect_misleading_discount(p).verdict == "normal"


def test_preselected_paid_addon_suspicious():
    p = P(cart_options=[{"label": "Add extended warranty", "price": 199, "preselected": True, "user_interacted": False}])
    assert detect_cart(p).verdict == "suspicious"


def test_preselected_but_user_toggled_not_flagged():
    p = P(cart_options=[{"label": "Add extended warranty", "price": 199, "preselected": True, "user_interacted": True}])
    assert detect_cart(p).verdict == "normal"


def test_free_preselected_non_consent_not_flagged():
    p = P(cart_options=[{"label": "Ship to billing address", "preselected": True}])
    assert detect_cart(p).verdict == "normal"


def test_unexpected_addition_plus_preselect_strong():
    p = P(cart_options=[{"label": "Add insurance", "price": 99, "preselected": True}],
          cart_additions=[{"name": "Protection plan", "price": 99, "user_action": False}])
    assert detect_cart(p).verdict == "strong_evidence"


def test_addition_with_user_action_ok():
    p = P(cart_additions=[{"name": "Shoes", "price": 99, "user_action": True}])
    assert detect_cart(p).verdict == "normal"


def test_subscription_clear_terms_normal():
    p = P(subscription=[{"text": "Free for 7 days, then Rs. 499 per month. Cancel anytime from your account before 12 June.", "font_px": 14, "contrast": 8}])
    f = detect_subscription(p)
    assert f.verdict == "normal"


def test_subscription_hidden_terms_strong():
    p = P(subscription=[{"text": "Start your free trial. Subscription renews automatically.", "font_px": 9, "contrast": 2.0}])
    f = detect_subscription(p)
    assert f.verdict == "strong_evidence"
    assert len(f.reasons) >= 3


def test_subscription_absent_not_applicable():
    assert detect_subscription(P(subscription=[{"text": "Welcome to our store"}])) is None


def test_popup_rules():
    p = P(popups=[{"text": "No thanks, I don't want to save money", "has_close": True, "close_px": 8, "t": T0}])
    f = detect_popups(p)
    assert f.verdict == "suspicious" and len(f.reasons) == 2
    p = P(popups=[{"text": "Cookie settings", "has_close": True, "close_px": 24}])
    assert detect_popups(p).verdict == "normal"


def test_each_finding_has_explanation_and_limitations():
    p = P(cart_options=[{"label": "Add warranty", "price": 5, "preselected": True}], subscription=[{"text": "free trial renews automatically", "font_px": 8}])
    for f in run_detectors(p):
        assert f.explanation and f.limitations and f.verdict in ("normal", "suspicious", "strong_evidence", "inconclusive")
