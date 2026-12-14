from datetime import datetime
from . import db
from flask_login import UserMixin


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="client")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    events = db.relationship("Event", backref="user", lazy=True)


class Template(db.Model):
    __table_args__ = (db.UniqueConstraint("slug", name="uq_template_slug"),)

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    preview_image = db.Column(db.String(500), nullable=True)
    primary_color = db.Column(db.String(20), nullable=False)
    secondary_color = db.Column(db.String(20), nullable=False)
    accent_color = db.Column(db.String(20), nullable=False)
    heading_font = db.Column(db.String(100), nullable=False)
    body_font = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    events = db.relationship("Event", back_populates="template", lazy=True)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"), nullable=False)

    title = db.Column(db.String(255), nullable=False)  # ex: "Mon mariage"
    event_datetime = db.Column(db.DateTime, nullable=False)

    location_name = db.Column(db.String(255), nullable=False)
    address = db.Column(db.String(255), nullable=False)

    # sections (MVP: on garde)
    show_location = db.Column(db.Boolean, default=True)
    show_program = db.Column(db.Boolean, default=False)
    show_contacts = db.Column(db.Boolean, default=False)
    show_instructions = db.Column(db.Boolean, default=False)

    instructions = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    template = db.relationship("Template", back_populates="events")
    guests = db.relationship("Guest", backref="event", lazy=True, cascade="all, delete-orphan")
    invitations = db.relationship("Invitation", backref="event", lazy=True, cascade="all, delete-orphan")

class Guest(db.Model):
    __table_args__ = (
        db.CheckConstraint("party_size BETWEEN 1 AND 100", name="ck_guest_party_size"),
        db.CheckConstraint("(guest_type = 'single' AND party_size = 1) OR "
                           "(guest_type = 'couple' AND party_size = 2) OR "
                           "(guest_type = 'family' AND party_size BETWEEN 2 AND 100)",
                           name="ck_guest_type_size"),
    )
    id = db.Column(db.Integer, primary_key=True)

    event_id = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)

    # ✅ Nouveau champ civilité
    # Valeurs attendues: MR, MME, MLLE, COUPLE
    civility = db.Column(db.String(10), nullable=False, default="MME")

    full_name = db.Column(db.String(255), nullable=False)

    # single / couple / family
    guest_type = db.Column(db.String(20), nullable=False)

    # taille du groupe
    party_size = db.Column(db.Integer, nullable=False, default=1)

    table_name = db.Column(db.String(100), nullable=True)

    phone = db.Column(db.String(50), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # relations
    invitation = db.relationship("Invitation", backref="guest", uselist=False)

    CIVILITY_LABELS = {
        "MR": "Monsieur",
        "MME": "Madame",
        "MLLE": "Mademoiselle",
        "COUPLE": "Monsieur & Madame",
    }

    @property
    def display_name(self) -> str:
        """Nom tel qu'il apparaît sur l'invitation : « Madame Benita Ngete »."""
        prefix = self.CIVILITY_LABELS.get((self.civility or "").upper(), "")
        return f"{prefix} {self.full_name or ''}".strip()

class Invitation(db.Model):
    __table_args__ = (db.UniqueConstraint("guest_id", name="uq_invitation_guest"),)
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)
    guest_id = db.Column(db.Integer, db.ForeignKey("guest.id"), nullable=False)

    invitation_code = db.Column(db.String(80), unique=True, nullable=False, index=True)

    pdf_path = db.Column(db.String(500), nullable=True)
    qr_path = db.Column(db.String(500), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    rsvp = db.relationship("RSVP", backref="invitation", uselist=False, cascade="all, delete-orphan")


class RSVP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invitation_id = db.Column(db.Integer, db.ForeignKey("invitation.id"), nullable=False, unique=True)

    # yes / no
    status = db.Column(db.String(10), nullable=False, default="pending")
    message = db.Column(db.Text, nullable=True)

    responded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
