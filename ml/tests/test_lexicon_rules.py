import unittest

from src import lexicon_rules
from src.lexicon_rules import notices, scan


def codes(text):
    return {hit["code"] for hit in scan(text)}


class LexiconRuleTests(unittest.TestCase):
    def test_asking_for_an_otp_fires_in_three_languages(self):
        self.assertIn("rule_secret_request", codes("Sir please share your OTP now to avoid account block"))
        self.assertIn("rule_secret_request", codes("कृपया अपना OTP बताएं नहीं तो खाता बंद हो जाएगा"))
        self.assertIn("rule_secret_request", codes("કૃપા કરીને તમારો OTP જણાવો નહીંતર ખાતું બંધ થશે"))

    def test_genuine_warnings_not_to_share_do_not_fire(self):
        for text in ("123456 is your OTP. Do not share it with anyone.",
                     "Never share your OTP, PIN or password with anyone, even the bank.",
                     "आपका OTP 123456 है। इसे किसी से साझा न करें।",
                     "તમારો OTP 123456 છે. કોઈને શેર ન કરો."):
            self.assertNotIn("rule_secret_request", codes(text), text)

    def test_ordinary_transaction_and_chat_messages_are_quiet(self):
        for text in ("Rs 1,250.00 debited from A/c XX1234 on 12-Oct at AMAZON. If not you, call the number on your card.",
                     "Your EMI of Rs 4,000 is due on 5 Nov. Pay via the official app.",
                     "Lunch tomorrow at 1? I will bring the documents.",
                     "तुम्हारा पार्सल आज शाम तक पहुँच जाएगा।"):
            self.assertEqual(scan(text), [], text)

    def test_remote_access_apps_and_digital_arrest(self):
        self.assertIn("rule_remote_access", codes("Install AnyDesk and tell me the 9 digit code so I can fix your account"))
        self.assertIn("rule_digital_arrest", codes("You are under digital arrest. Do not disconnect the video call."))
        self.assertIn("rule_digital_arrest", codes("CBI case registered against your Aadhaar for money laundering, you will be arrested"))
        self.assertIn("rule_digital_arrest", codes("तुम्हारे खिलाफ पुलिस में मामला दर्ज है, गिरफ्तार किया जाएगा"))
        self.assertNotIn("rule_digital_arrest", codes("The police station will be closed on Sunday."))

    def test_awareness_text_about_remote_apps_and_digital_arrest_is_not_a_threat(self):
        self.assertEqual(set(), codes("SATARK awareness: Never install AnyDesk for a digital arrest scam. Report it to police."))
        self.assertEqual(set(), codes("Beware: fraudsters pose as CBI and threaten arrest. Do not fall for it."))
        # real demands still fire, even next to words like "avoid" in another sentence
        self.assertIn("rule_remote_access", codes("Install AnyDesk now and read me the 9 digit code. Avoid delay."))
        self.assertIn("rule_digital_arrest", codes("This is the CBI. A warrant is issued and you face arrest unless you pay today."))
        self.assertIn("rule_digital_arrest", codes("You are under digital arrest. Stay on the video call."))

    def test_fee_for_a_prize_secrecy_and_upi_tricks(self):
        self.assertIn("rule_advance_fee", codes("You won the lottery! Pay a processing fee of Rs 5000 to claim your prize"))
        self.assertNotIn("rule_advance_fee", codes("The registration fee for the exam is Rs 500."))
        self.assertIn("rule_secrecy", codes("This is confidential. Do not tell anyone about this call."))
        self.assertIn("rule_secrecy", codes("કોઈને ન કહો, આ ગુપ્ત છે"))
        self.assertIn("rule_upi_trick", codes("Enter your UPI PIN to receive Rs 2000 in your account"))
        self.assertIn("rule_task_scam", codes("Earn Rs 5000 per day by liking videos. Join our Telegram group."))

    def test_empty_and_huge_input_are_safe(self):
        self.assertEqual(scan(""), [])
        self.assertEqual(scan("   "), [])
        self.assertIsInstance(scan("a" * 200000), list)

    def test_matched_text_is_a_short_phrase_not_the_whole_message(self):
        hit = scan("Please share your OTP right now. " + "x " * 500)[0]
        self.assertLessEqual(len(hit["matched"]), 60)

    def test_genuine_otp_notice_is_recognised_but_a_request_is_not(self):
        self.assertEqual(notices("482913 is your OTP for login. Do not share it with anyone. - HDFC Bank"), ["otp_notice"])
        self.assertEqual(notices("आपका OTP 123456 है। इसे किसी से साझा न करें।"), ["otp_notice"])
        self.assertEqual(notices("Please share your OTP"), [])
        self.assertEqual(notices("Your parcel is held. Pay Rs 49 to release it."), [])


if __name__ == "__main__":
    unittest.main()


class GenuineOtpTextTests(unittest.TestCase):
    """Wording taken from the shape of real one-time-password SMS (names and numbers invented)."""

    def codes(self, text):
        return {hit["code"] for hit in lexicon_rules.scan(text)}

    def test_closing_instructions_are_not_requests(self):
        self.assertEqual(self.codes("123456 is your One time password (OTP) to login. Don't share OTP with anyone.\nPlease enter the OTP to proceed."), set())
        self.assertEqual(self.codes("Hi Asha OTP for ExampleCo is 195343.\nPlease do not share this with anyone."), set())
        self.assertEqual(self.codes("Your OTP is 3951. Do not share this with anyone. - Team Example"), set())

    def test_real_demands_still_fire(self):
        self.assertIn("rule_secret_request", self.codes("Your OTP is 4821. Share the OTP with our agent to receive your refund."))
        self.assertIn("rule_secret_request", self.codes("To unblock your card enter your PIN and CVV on this form"))
        self.assertIn("rule_secrecy", self.codes("You are under investigation. Do not share this with anyone, not even family."))
        self.assertIn("rule_secrecy", self.codes("Do not tell anyone about this call"))

    def test_anti_fraud_advisory_in_hindi_is_not_a_request(self):
        self.assertEqual(self.codes("ओटीपी या पिन के लिए कोई मैसेज आए तो कभी भी इनका उत्तर ना दें।"), set())

    def test_short_otp_text_without_a_do_not_share_line_is_still_an_otp_notice(self):
        self.assertEqual(lexicon_rules.notices("PVR Your OTP is 482913"), ["otp_notice"])
        self.assertEqual(lexicon_rules.notices("Your one time authorization code is 556677 - Example"), [])  # no 'OTP' keyword
        self.assertEqual(lexicon_rules.notices("OTP for login. Please verify now"), [])                     # no code
