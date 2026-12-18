import unittest

from services import i18n


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.original_language = i18n.get_lang()

    def tearDown(self):
        i18n.set_lang(self.original_language)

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

    def test_payment_checkout_labels_follow_selected_language(self):
        i18n.set_lang("tr")
        self.assertEqual(i18n.t("payment_title"), "Ödeme")
        self.assertEqual(i18n.t("proceed_to_payment"), "Ödemeye Geç")
        self.assertEqual(i18n.t("completed"), "Tamamlandı")
        self.assertEqual(i18n.status_label("completed"), "TAMAMLANDI")

        i18n.set_lang("en")
        self.assertEqual(i18n.t("payment_title"), "Payment")
        self.assertEqual(i18n.t("proceed_to_payment"), "Proceed to Payment")
        self.assertEqual(i18n.t("completed"), "Completed")
        self.assertEqual(i18n.status_label("completed"), "COMPLETED")


if __name__ == "__main__":
    unittest.main()
