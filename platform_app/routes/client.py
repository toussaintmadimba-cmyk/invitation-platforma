import os
from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, current_app, send_file, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func

from .. import db
from ..models import Event, Guest, Invitation, RSVP, Template
from ..services.invitation_generator import generate_all_invitations_for_event


bp = Blueprint("client", __name__, url_prefix="/client")
DEFAULT_TEMPLATE_SLUG = "template_001"


def _require_client():
    if getattr(current_user, "role", None) != "client":
        abort(403)


def _get_client_event_or_404(event_id: int) -> Event:
    event = db.get_or_404(Event, event_id)
    if event.user_id != current_user.id:
        abort(403)
    return event


def _get_active_template_from_form(*, current_template=None):
    template_id = (request.form.get("template_id") or "").strip()
    if not template_id:
        if current_template is not None:
            return current_template if current_template.is_active else None
        return Template.query.filter_by(
            slug=DEFAULT_TEMPLATE_SLUG, is_active=True
        ).one_or_none()
    try:
        template_id = int(template_id)
    except ValueError:
        return None
    return Template.query.filter_by(id=template_id, is_active=True).one_or_none()


def _resolve_file_path(path_in_db: str) -> str:
    if not path_in_db:
        return ""

    storage_root = os.path.abspath(current_app.config["STORAGE_DIR"])
    path_in_db = str(path_in_db)

    token = os.path.join("platform_app", "storage")
    if token in path_in_db:
        tail = path_in_db.split(token, 1)[1].lstrip("\\/")
        return os.path.join(storage_root, tail)

    storage_token = os.path.sep + "storage" + os.path.sep
    if storage_token in path_in_db:
        tail = path_in_db.split(storage_token, 1)[1]
        return os.path.join(storage_root, tail)

    if not os.path.isabs(path_in_db):
        return os.path.join(storage_root, path_in_db)

    return path_in_db
def _is_external_file_url(value: str) -> bool:
    value = str(value or "").strip().lower()

    return (
        value.startswith("https://")
        or value.startswith("http://")
    )


def _safe_download_name(value: str) -> str:
    value = value or "fichier"
    for char in ['\\', '/', ':', '*', '?', '"', '<', '>', '|']:
        value = value.replace(char, " ")
    return " ".join(value.split()).strip()


# ---------------- DASHBOARD ----------------

@bp.get("/dashboard")
@login_required
def dashboard():
    _require_client()

    events = Event.query.filter_by(user_id=current_user.id).order_by(Event.created_at.desc()).all()

    total_events = len(events)
    total_groups, total_guests = db.session.query(
        func.count(Guest.id), func.coalesce(func.sum(Guest.party_size), 0)
    ).join(Event).filter(Event.user_id == current_user.id).one()
    confirmed_guests = db.session.query(func.count(RSVP.id)).join(
        Invitation, RSVP.invitation_id == Invitation.id
    ).join(Event, Invitation.event_id == Event.id).filter(
        Event.user_id == current_user.id,
        RSVP.status == "yes",
    ).scalar()
    active_events = sum(1 for e in events if e.is_active)

    return render_template(
        "client/dashboard.html",
        events=events,
        total_events=total_events,
        total_guests=total_guests,
        total_groups=total_groups,
        confirmed_guests=confirmed_guests,
        active_events=active_events,
    )


# ---------------- EVENTS ----------------

@bp.get("/events")
@login_required
def events_list():
    _require_client()

    events = Event.query.filter_by(user_id=current_user.id).order_by(Event.created_at.desc()).all()
    templates = Template.query.filter_by(is_active=True).order_by(Template.name).all()
    return render_template("client/events.html", events=events, templates=templates)


@bp.post("/events")
@login_required
def events_create():
    _require_client()

    title = (request.form.get("title") or "").strip()
    event_datetime_raw = (request.form.get("event_datetime") or "").strip()
    location_name = (request.form.get("location_name") or "").strip()
    address = (request.form.get("address") or "").strip()

    instructions = (request.form.get("instructions") or "").strip()
    template = _get_active_template_from_form()

    if not title or not event_datetime_raw or not location_name or not address:
        flash("Titre, date/heure, lieu et adresse sont obligatoires.", "danger")
        return redirect(url_for("client.events_list"))

    if template is None:
        flash("Choisissez un template actif valide.", "danger")
        return redirect(url_for("client.events_list"))

    try:
        event_datetime = datetime.strptime(event_datetime_raw, "%Y-%m-%dT%H:%M")
    except ValueError:
        flash("Format date/heure invalide.", "danger")
        return redirect(url_for("client.events_list"))

    event = Event(
        user_id=current_user.id,
        template_id=template.id,
        title=title,
        event_datetime=event_datetime,
        location_name=location_name,
        address=address,
        show_location=bool(request.form.get("show_location")),
        show_program=bool(request.form.get("show_program")),
        show_contacts=bool(request.form.get("show_contacts")),
        show_instructions=bool(request.form.get("show_instructions")),
        instructions=instructions or None,
        is_active=bool(request.form.get("is_active")),
    )

    db.session.add(event)
    db.session.commit()

    flash("Événement créé ✅", "success")
    return redirect(url_for("client.events_list"))


@bp.get("/events/<int:event_id>/edit")
@login_required
def events_edit_get(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)
    templates = Template.query.filter_by(is_active=True).order_by(Template.name).all()
    return render_template(
        "client/event_edit.html", event=event, templates=templates
    )


@bp.post("/events/<int:event_id>/edit")
@login_required
def events_edit_post(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)

    title = (request.form.get("title") or "").strip()
    event_datetime_raw = (request.form.get("event_datetime") or "").strip()
    location_name = (request.form.get("location_name") or "").strip()
    address = (request.form.get("address") or "").strip()
    instructions = (request.form.get("instructions") or "").strip()
    template = _get_active_template_from_form(current_template=event.template)

    if not title or not event_datetime_raw or not location_name or not address:
        flash("Titre, date/heure, lieu et adresse sont obligatoires.", "danger")
        return redirect(url_for("client.events_edit_get", event_id=event.id))

    if template is None:
        flash("Choisissez un template actif valide.", "danger")
        return redirect(url_for("client.events_edit_get", event_id=event.id))

    try:
        event_datetime = datetime.strptime(event_datetime_raw, "%Y-%m-%dT%H:%M")
    except ValueError:
        flash("Format date/heure invalide.", "danger")
        return redirect(url_for("client.events_edit_get", event_id=event.id))

    event.title = title
    event.template_id = template.id
    event.event_datetime = event_datetime
    event.location_name = location_name
    event.address = address
    event.show_location = bool(request.form.get("show_location"))
    event.show_program = bool(request.form.get("show_program"))
    event.show_contacts = bool(request.form.get("show_contacts"))
    event.show_instructions = bool(request.form.get("show_instructions"))
    event.instructions = instructions or None
    event.is_active = bool(request.form.get("is_active"))

    db.session.commit()

    flash("Événement mis à jour ✅", "success")
    return redirect(url_for("client.events_list"))


# ---------------- GUESTS ----------------

@bp.get("/events/<int:event_id>/guests")
@login_required
def guests_list(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)

    guests = Guest.query.filter_by(event_id=event.id).order_by(Guest.created_at.desc()).all()
    invitations_count = Invitation.query.filter_by(event_id=event.id).count()

    invitation_ids = [
        inv.id for inv in Invitation.query.filter_by(event_id=event.id).all()
    ]

    yes_count = 0
    no_count = 0
    pending_count = invitations_count

    if invitation_ids:
        yes_count = RSVP.query.filter(
            RSVP.invitation_id.in_(invitation_ids),
            RSVP.status == "yes"
        ).count()

        no_count = RSVP.query.filter(
            RSVP.invitation_id.in_(invitation_ids),
            RSVP.status == "no"
        ).count()

        pending_count = max(invitations_count - yes_count - no_count, 0)

    rsvp_stats = {
        "yes": yes_count,
        "no": no_count,
        "pending": pending_count,
    }

    return render_template(
        "client/guests.html",
        event=event,
        guests=guests,
        invitations_count=invitations_count,
        rsvp_stats=rsvp_stats,
        total_people=sum(g.party_size for g in guests),
    )

def _read_guest_form():
    """Lit et valide le formulaire invité (ajout ou modification).

    Retourne (champs, None) si tout est valide, sinon (None, message d'erreur).
    Les mêmes règles s'appliquent aux deux formulaires : un invité modifié ne
    peut pas contourner les contrôles de l'ajout.
    """
    full_name = (request.form.get("full_name") or "").strip()

    civility = (request.form.get("civility") or "").strip().upper()
    if civility not in Guest.CIVILITY_LABELS:
        civility = "MME"

    guest_type = (request.form.get("guest_type") or "").strip().lower()
    if guest_type not in ("single", "couple", "family"):
        return None, "Choisissez un type d’invitation valide."

    if not full_name:
        return None, "Le nom complet est obligatoire."

    party_size_raw = (request.form.get("party_size") or "").strip()
    try:
        party_size = int(party_size_raw) if party_size_raw else {"single": 1, "couple": 2, "family": 3}[guest_type]
    except ValueError:
        return None, "Le nombre de personnes doit être un nombre."

    if (not 1 <= party_size <= 100
            or (guest_type == "single" and party_size != 1)
            or (guest_type == "couple" and party_size != 2)
            or (guest_type == "family" and party_size < 2)):
        return None, "Prévoyez 1 personne seule, 2 pour un couple, ou 2 à 100 pour une famille."

    def optional(name):
        return (request.form.get(name) or "").strip() or None

    return {
        "civility": civility,
        "full_name": full_name,
        "guest_type": guest_type,
        "party_size": party_size,
        "table_name": optional("table_name"),
        "phone": optional("phone"),
        "email": optional("email"),
        "notes": optional("notes"),
    }, None


def _get_client_guest_or_404(guest_id: int) -> Guest:
    guest = db.session.get(Guest, guest_id)
    if guest is None:
        abort(404)
    if guest.event.user_id != current_user.id:
        abort(403)
    return guest


@bp.post("/events/<int:event_id>/guests")
@login_required
def guests_create(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)

    fields, error = _read_guest_form()
    if error:
        flash(error, "danger")
        return redirect(url_for("client.guests_list", event_id=event.id))

    guest = Guest(event_id=event.id, **fields)

    db.session.add(guest)
    db.session.commit()

    flash("Invité ajouté avec succès ✅", "success")
    return redirect(url_for("client.guests_list", event_id=event.id))


# Champs imprimés sur le PDF : les modifier rend le fichier existant obsolète.
PRINTED_GUEST_FIELDS = ("civility", "full_name", "table_name")


@bp.get("/guests/<int:guest_id>/edit")
@login_required
def guests_edit_get(guest_id: int):
    _require_client()
    guest = _get_client_guest_or_404(guest_id)
    invitation = guest.invitation
    return render_template(
        "client/guest_edit.html",
        guest=guest,
        event=guest.event,
        has_files=bool(invitation and invitation.pdf_path),
    )


@bp.post("/guests/<int:guest_id>/edit")
@login_required
def guests_edit_post(guest_id: int):
    _require_client()
    guest = _get_client_guest_or_404(guest_id)

    fields, error = _read_guest_form()
    if error:
        flash(error, "danger")
        return redirect(url_for("client.guests_edit_get", guest_id=guest.id))

    printed_changed = any(
        getattr(guest, name) != fields[name] for name in PRINTED_GUEST_FIELDS
    )
    for name, value in fields.items():
        setattr(guest, name, value)

    invitation = guest.invitation
    stale_pdf = printed_changed and invitation is not None and bool(invitation.pdf_path)
    if stale_pdf:
        # Le code d'invitation (donc le QR et les liens RSVP) est conservé.
        # Vider les chemins fait apparaître l'invitation comme « fichier
        # manquant » : le bouton « Générer les fichiers manquants » la refera.
        # L'ancienne révision Cloudinary n'est pas supprimée.
        invitation.pdf_path = None
        invitation.qr_path = None

    db.session.commit()

    if stale_pdf:
        flash(
            "Invité modifié ✅ Son ancien PDF n'est plus proposé : cliquez sur "
            "« Générer les fichiers manquants » pour créer la nouvelle version.",
            "warning",
        )
    else:
        flash("Invité modifié ✅", "success")
    return redirect(url_for("client.guests_list", event_id=guest.event_id))


@bp.post("/guests/<int:guest_id>/delete")
@login_required
def guests_delete(guest_id: int):
    _require_client()

    guest = _get_client_guest_or_404(guest_id)

    invitation = Invitation.query.filter_by(guest_id=guest.id).first()
    if invitation:
        db.session.delete(invitation)

    event_id = guest.event_id

    db.session.delete(guest)
    db.session.commit()

    flash("Invité supprimé ✅", "success")
    return redirect(url_for("client.guests_list", event_id=event_id))


# ---------------- INVITATIONS ----------------

@bp.post("/events/<int:event_id>/invitations/generate-batch")
@login_required
def invitations_generate_batch(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error="Requête invalide."), 400

    try:
        offset = int(payload.get("offset", request.args.get("offset", 0)))
    except (TypeError, ValueError):
        offset = 0

    try:
        limit = int(payload.get("limit", request.args.get("limit", 20)))
    except (TypeError, ValueError):
        limit = 20

    force_value = payload.get("force", request.args.get("force", "false"))
    force = str(force_value).lower() in {"1", "true", "yes", "on"}

    summary = generate_all_invitations_for_event(
        event=event,
        storage_dir=current_app.config["STORAGE_DIR"],
        base_public_url=current_app.config["BASE_PUBLIC_URL"],
        offset=offset,
        limit=limit,
        force=force,
    )

    return jsonify(
        processed_guests=summary["processed_guests"],
        files_generated=summary["files_generated"],
        files_skipped=summary["files_skipped"],
        errors=summary.get("errors", 0),
        total_guests=summary["total_guests"],
        next_offset=summary["next_offset"],
    )

@bp.get("/events/<int:event_id>/invitations")
@login_required
def invitations_list(event_id: int):
    _require_client()

    event = _get_client_event_or_404(event_id)

    guests = Guest.query.filter_by(event_id=event.id).order_by(Guest.created_at.desc()).all()
    base_public_url = current_app.config["BASE_PUBLIC_URL"].rstrip("/")

    return render_template(
        "client/invitations.html",
        event=event,
        guests=guests,
        base_public_url=base_public_url,
    )


@bp.get("/invitations/<int:inv_id>/pdf")
@login_required
def invitation_download_pdf(inv_id: int):
    _require_client()

    invitation = db.get_or_404(Invitation, inv_id)

    if invitation.event.user_id != current_user.id:
        abort(403)
    if _is_external_file_url(invitation.pdf_path):
        return redirect(invitation.pdf_path)

    real_path = _resolve_file_path(invitation.pdf_path)

    if not real_path or not os.path.exists(real_path):
        flash("PDF introuvable. Regénère les invitations.", "warning")
        return redirect(url_for("client.invitations_list", event_id=invitation.event_id))

    event_title = invitation.event.title if invitation.event else f"event_{invitation.event_id}"
    guest_name = invitation.guest.full_name if invitation.guest else f"invite_{invitation.guest_id}"
    civility = getattr(invitation.guest, "civility", "") if invitation.guest else ""
    table_name = invitation.guest.table_name if invitation.guest else ""

    download_name = _safe_download_name(
        f"{event_title} - {civility} {guest_name}"
        + (f" - Table {table_name}" if table_name else "")
    ) + ".pdf"

    return send_file(real_path, as_attachment=True, download_name=download_name)


@bp.get("/invitations/<int:inv_id>/qr")
@login_required
def invitation_download_qr(inv_id: int):
    _require_client()

    invitation = db.get_or_404(Invitation, inv_id)

    if invitation.event.user_id != current_user.id:
        abort(403)
    if _is_external_file_url(invitation.qr_path):
        return redirect(invitation.qr_path)

    real_path = _resolve_file_path(invitation.qr_path)

    if not real_path or not os.path.exists(real_path):
        flash("QR introuvable. Regénère les invitations.", "warning")
        return redirect(url_for("client.invitations_list", event_id=invitation.event_id))

    guest_name = invitation.guest.full_name if invitation.guest else f"invite_{invitation.guest_id}"
    download_name = _safe_download_name(f"QR - {guest_name}") + ".png"

    return send_file(real_path, as_attachment=True, download_name=download_name)
