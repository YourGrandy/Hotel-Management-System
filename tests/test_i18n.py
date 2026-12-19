import unittest

from services import i18n


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()
        self.original_currency = i18n.get_currency()

    def tearDown(self):
        i18n.set_lang(self.original_language)
        i18n.set_currency(self.original_currency)

    def test_ui_text_uses_selected_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.translate("Customer Panel"), "Müşteri Paneli")

        i18n.set_lang("en")
        self.assertEqual(i18n.translate("Müşteri Paneli"), "Customer Panel")

    def test_customer_navigation_and_booking_labels_follow_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.t("app_title"), "LoftHouse — Sistem za rezervacije hotela")
        self.assertEqual(i18n.t("brand_subtitle"), "BUTİK OTELLER")
        self.assertEqual(i18n.t("nav_home"), "Ana Sayfa")
        self.assertEqual(i18n.t("booking_checkin"), "GİRİŞ")

        i18n.set_lang("en")
        self.assertEqual(i18n.t("app_title"), "LoftHouse — Hotel Reservation System")
        self.assertEqual(i18n.t("brand_subtitle"), "BOUTIQUE HOTELS")
        self.assertEqual(i18n.t("nav_home"), "Home")
        self.assertEqual(i18n.t("booking_checkin"), "CHECK-IN")

    def test_room_type_combo_round_trips_to_canonical_value(self):
        i18n.set_lang("tr")
        localized = i18n.translate("Double")
        self.assertEqual(localized, "Çift Kişilik")
        self.assertEqual(i18n.source_text(localized), "Double")

    def test_locale_and_month_name_follow_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.speech_locale(), "tr-TR")
        self.assertEqual(i18n.date_locale(), "tr_TR")
        self.assertEqual(i18n.month_name(1, short=True), "Oca")

        i18n.set_lang("en")
        self.assertEqual(i18n.speech_locale(), "en-US")
        self.assertEqual(i18n.date_locale(), "en_US")
        self.assertEqual(i18n.month_name(1, short=True), "Jan")

    def test_formatted_templates_use_selected_language(self):
        i18n.set_lang("tr")
        self.assertIn("İstanbul", i18n.tf("view_rooms_branch", city="İstanbul"))
        i18n.set_lang("en")
        self.assertEqual(i18n.tf("view_rooms_branch", city="Berlin"), "View Rooms in Berlin")

    def test_analytics_labels_follow_selected_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.translate("Analytics"), "Analitik")
        self.assertEqual(i18n.t("analytics_total_revenue"), "Toplam Gelir")
        self.assertEqual(
            i18n.tf("analytics_cancelled_summary", count=2, percent=25),
            "2 iptal • 25%",
        )

        i18n.set_lang("en")
        self.assertEqual(i18n.t("analytics_total_revenue"), "Total Revenue")
        self.assertEqual(
            i18n.tf("analytics_cancelled_summary", count=2, percent=25),
            "2 cancelled • 25%",
        )

    def test_supported_currency_rates_and_symbols(self):
        self.assertEqual(set(i18n.CURRENCY_META), {"TRY", "EUR", "RUB", "BAM"})
        expected_prices = {
            "TRY": "3,550 ₺",
            "EUR": "€92.00",
            "RUB": "₽8,000",
            "BAM": "KM 168.00",
        }
        for currency, expected in expected_prices.items():
            with self.subTest(currency=currency):
                i18n.set_currency(currency)
                self.assertEqual(i18n.format_price(100), expected)

    def test_usd_is_not_a_supported_display_currency(self):
        i18n.set_currency("TRY")
        i18n.set_currency("USD")
        self.assertEqual(i18n.get_currency(), "TRY")

    def test_payment_checkout_labels_follow_selected_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.t("payment_title"), "Ödeme")
        self.assertEqual(i18n.t("proceed_to_payment"), "Ödemeye Geç")
        self.assertEqual(i18n.t("completed"), "Tamamlandı")
        self.assertEqual(i18n.status_label("completed"), "TAMAMLANDI")
        self.assertEqual(
            i18n.tf("phone_length_exact", length=10),
            "Bu ülke için yerel telefon numarası tam 10 rakam olmalıdır.",
        )

        i18n.set_lang("en")
        self.assertEqual(i18n.t("payment_title"), "Payment")
        self.assertEqual(i18n.t("proceed_to_payment"), "Proceed to Payment")
        self.assertEqual(i18n.t("completed"), "Completed")
        self.assertEqual(
            i18n.tf("phone_length_exact", length=10),
            "Local phone number for this country must be exactly 10 digits.",
        )
        self.assertEqual(i18n.status_label("completed"), "COMPLETED")


if __name__ == "__main__":
    unittest.main()
