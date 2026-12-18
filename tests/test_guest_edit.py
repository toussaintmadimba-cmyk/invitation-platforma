"""Modification d'un invité : validation, isolation et PDF à régénérer."""
import unittest
from datetime import datetime

from werkzeug.security import generate_password_hash

import test_password_reset_countdown as features
from platform_app import db
from platform_app.models import Event, Guest, Invitation, User


class GuestEditTests(unittest.TestCase):
    setUp = features.FeatureTests.setUp
    tearDown = features.FeatureTests.tearDown

    def login(self, user, password="old-password"):
        self.client.post("/auth/login", data={"email": user.email, "password": password})

    def make_guest(self, *, with_files=False):
        event = Event(user_id=self.user.id, template_id=self.template.id, title="Mariage",
                      event_datetime=datetime(2027, 1, 1), location_name="Salle", address="Adresse")
        db.session.add(event)
        db.session.commit()
        guest = Guest(event_id=event.id, civility="MME", full_name="Benita Ngete",
                      guest_type="single", party_size=1, table_name="26")
        db.session.add(guest)
        db.session.commit()
        if with_files:
            db.session.add(Invitation(event_id=event.id, guest_id=guest.id, invitation_code="code-stable",
                                      pdf_path="https://test/old.pdf", qr_path="https://test/old.png"))
            db.session.commit()
        return guest

    @staticmethod
    def form(**overrides):
        data = {"civility": "MME", "full_name": "Benita Ngete", "guest_type": "single",
                "party_size": "1", "table_name": "26", "phone": "", "email": "", "notes": ""}
        data.update(overrides)
        return data

    def test_owner_can_open_and_save_edit_form(self):
        guest = self.make_guest()
        self.login(self.user)
        page = self.client.get(f"/client/guests/{guest.id}/edit")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'value="Benita Ngete"', page.data)

        response = self.client.post(f"/client/guests/{guest.id}/edit",
                                    data=self.form(guest_type="couple", civility="COUPLE",
                                                   party_size="2", phone="+243 000"))
        self.assertEqual(response.status_code, 302)
        guest = db.session.get(Guest, guest.id)
        self.assertEqual((guest.guest_type, guest.party_size, guest.phone), ("couple", 2, "+243 000"))
        self.assertEqual(guest.display_name, "Monsieur & Madame Benita Ngete")

    def test_invalid_values_are_rejected_like_on_creation(self):
        guest = self.make_guest()
        self.login(self.user)
        for overrides in ({"guest_type": "family", "party_size": "-3"},
                          {"guest_type": "couple", "party_size": "3"},
                          {"full_name": "   "},
                          {"guest_type": "unknown"}):
            self.client.post(f"/client/guests/{guest.id}/edit", data=self.form(**overrides))
            db.session.expire_all()
            saved = db.session.get(Guest, guest.id)
            self.assertEqual((saved.full_name, saved.guest_type, saved.party_size),
                             ("Benita Ngete", "single", 1))

    def test_other_client_cannot_view_or_edit(self):
        guest = self.make_guest()
        intruder = User(name="Autre", email="autre@example.test",
                        password_hash=generate_password_hash("intrus-password"), role="client")
        db.session.add(intruder)
        db.session.commit()
        self.login(intruder, "intrus-password")
        self.assertEqual(self.client.get(f"/client/guests/{guest.id}/edit").status_code, 403)
        self.assertEqual(self.client.post(f"/client/guests/{guest.id}/edit",
                                          data=self.form(full_name="Piraté")).status_code, 403)
        self.assertEqual(db.session.get(Guest, guest.id).full_name, "Benita Ngete")
        self.assertEqual(self.client.get("/client/guests/999999/edit").status_code, 404)

    def test_printed_change_marks_pdf_for_regeneration_and_keeps_code(self):
        guest = self.make_guest(with_files=True)
        self.login(self.user)
        self.client.post(f"/client/guests/{guest.id}/edit", data=self.form(table_name="12"))
        invitation = Invitation.query.one()
        self.assertEqual(invitation.invitation_code, "code-stable")
        self.assertIsNone(invitation.pdf_path)
        self.assertIsNone(invitation.qr_path)

    def test_unprinted_change_keeps_existing_pdf(self):
        guest = self.make_guest(with_files=True)
        self.login(self.user)
        self.client.post(f"/client/guests/{guest.id}/edit",
                         data=self.form(phone="+243 111", notes="Allergie"))
        self.assertEqual(Invitation.query.one().pdf_path, "https://test/old.pdf")


if __name__ == "__main__":
    unittest.main()
