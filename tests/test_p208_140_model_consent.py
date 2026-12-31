"""A model is never fetched or started without the person seeing what it is and agreeing.

The five things that must be in front of them - name, size, source, licence, purpose - and what
happens when one is missing. Then the agreement: it is the person's, it is for one thing, it
expires, and it cannot be reused. Then the file: a size that is not the size that was shown is
refused, and a model that is not on the machine cannot be started.
"""
import unittest

from core import model_consent as consent


def gate(at=1_000.0):
    return consent.Gate(now=at)


def offer(**kwargs):
    values = {"name": "mira-7b-q4", "size_bytes": 4_200_000_000,
              "source": "huggingface.co/someone/mira-7b", "license": "apache-2.0",
              "purpose": "the story to run on this machine"}
    values.update(kwargs)
    return consent.Gate().offer(**values)


class OfferTests(unittest.TestCase):
    def test_an_offer_shows_the_five_things(self):
        described = offer().describe()
        for part in ("mira-7b-q4", "huggingface.co", "apache-2.0", "the story to run"):
            self.assertIn(part, described)

    def test_the_size_is_shown_in_a_unit_a_person_thinks_in(self):
        self.assertIn("جيجابايت", offer().size_text())

    def test_an_offer_without_a_source_does_not_exist(self):
        with self.assertRaises(consent.ModelConsentError):
            offer(source="  ")

    def test_an_offer_without_a_licence_does_not_exist(self):
        with self.assertRaises(consent.ModelConsentError):
            offer(license="")

    def test_an_offer_without_a_size_does_not_exist(self):
        with self.assertRaises(consent.ModelConsentError):
            offer(size_bytes=0)

    def test_an_offer_without_a_purpose_does_not_exist(self):
        with self.assertRaises(consent.ModelConsentError):
            offer(purpose="")


class AgreementTests(unittest.TestCase):
    def test_nothing_is_downloaded_without_an_agreement(self):
        with self.assertRaises(consent.ModelConsentError):
            gate().download(offer(), None)

    def test_the_model_cannot_agree_for_the_person(self):
        with self.assertRaises(consent.ModelConsentError):
            gate().agree(offer(), by=consent.ASSISTANT)

    def test_the_person_agrees_and_it_downloads(self):
        machine = gate()
        entry = machine.offer(name="mira-7b-q4", size_bytes=1_000, source="huggingface.co",
                              license="apache-2.0", purpose="the story")
        agreement = machine.agree(entry, by=consent.PERSON)
        record = machine.download(entry, agreement)
        self.assertEqual(record["size_bytes"], 1_000)
        self.assertEqual(record["license"], "apache-2.0")

    def test_an_agreement_is_spent_by_being_used(self):
        machine = gate()
        entry = offer()
        agreement = machine.agree(entry, by=consent.PERSON)
        machine.download(entry, agreement)
        with self.assertRaises(consent.ModelConsentError):
            machine.download(entry, agreement)

    def test_an_agreement_expires(self):
        machine = gate()
        entry = offer()
        agreement = machine.agree(entry, by=consent.PERSON)
        machine.now = 1_000.0 + consent.TOKEN_SECONDS + 1
        with self.assertRaises(consent.ModelConsentError):
            machine.download(entry, agreement)

    def test_an_agreement_is_for_one_model(self):
        machine = gate()
        first = offer()
        second = machine.offer(name="other-7b", size_bytes=2_000, source="huggingface.co",
                               license="mit", purpose="the story")
        agreement = machine.agree(first, by=consent.PERSON)
        with self.assertRaises(consent.ModelConsentError):
            machine.download(second, agreement)

    def test_agreeing_to_the_download_is_not_agreeing_to_start_it(self):
        machine = gate()
        entry = offer()
        agreement = machine.agree(entry, by=consent.PERSON)
        machine.download(entry, agreement)
        with self.assertRaises(consent.ModelConsentError):
            machine.run(entry, agreement)


class FileTests(unittest.TestCase):
    def test_a_file_that_is_not_the_size_shown_is_refused(self):
        machine = gate()
        with self.assertRaises(consent.ModelConsentError):
            machine.check_size(offer(), 4_900_000_000)

    def test_the_right_size_passes(self):
        gate().check_size(offer(), 4_200_000_000)

    def test_a_model_that_is_not_on_the_machine_cannot_be_started(self):
        machine = gate()
        entry = offer()
        agreement = machine.agree(entry, by=consent.PERSON, what="run")
        with self.assertRaises(consent.ModelConsentError):
            machine.run(entry, agreement)

    def test_a_failed_start_does_not_spend_the_agreement(self):
        machine = gate()
        entry = offer()
        agreement = machine.agree(entry, by=consent.PERSON, what="run")
        with self.assertRaises(consent.ModelConsentError):
            machine.run(entry, agreement)
        self.assertFalse(agreement.spent)

    def test_a_model_that_was_downloaded_can_be_started_with_its_own_agreement(self):
        machine = gate()
        entry = offer()
        machine.download(entry, machine.agree(entry, by=consent.PERSON, what="download"))
        started = machine.run(entry, machine.agree(entry, by=consent.PERSON, what="run"))
        self.assertIn("at", started)


class RecordTests(unittest.TestCase):
    def test_what_was_offered_and_agreed_and_done_is_written_down(self):
        machine = gate()
        entry = machine.offer(name="mira-7b-q4", size_bytes=1_000, source="huggingface.co",
                              license="apache-2.0", purpose="the story")
        machine.download(entry, machine.agree(entry, by=consent.PERSON))
        self.assertEqual([row["event"] for row in machine.log],
                         ["offered", "agreed", "downloaded"])

    def test_a_refusal_is_not_recorded_as_a_download(self):
        machine = gate()
        entry = offer()
        with self.assertRaises(consent.ModelConsentError):
            machine.download(entry, None)
        self.assertEqual(machine.downloads, {})


if __name__ == "__main__":
    unittest.main()
