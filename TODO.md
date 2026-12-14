# TODO — Mise en service du pilote

Mise à jour : 14 décembre 2026 — branche `codex-dev`.

**Objectif :** un organisateur crée son événement, ajoute ses invités, génère des
invitations PDF correctes, les envoie, et reçoit les réponses RSVP — sur l'application
déployée.

**Répartition :** 🤖 = je le réalise et le teste · 👤 = action de ta part (accès Render,
GitHub, test final). Une case n'est cochée qu'après vérification réelle.

---

## Étape 1 — Corriger les invitations PDF ✅

- [x] 🤖 Commiter le lot en cours (PostgreSQL 503, progression de génération, fonds JPEG).
- [x] 🤖 **Boutons RSVP de la page 4 décalés** : les zones cliquables étaient décalées d'un
  bouton (« Je ne pourrai pas » envoyait « oui »). Zones recalées et vérifiées dans un PDF
  réellement généré.
- [x] 🤖 **Nom, table et QR de la page 2** : l'exemple « Benita Christian & Madame Benita
  Ngete (26) » est effacé du fond (`page_2_blank.jpg`). Le nom de l'invité est centré à sa
  place, réduit puis passé sur 2 lignes s'il est long. La table est en dessous, et le QR sous
  l'ornement en cœur.
- [x] 🤖 Civilités en toutes lettres sur le PDF (« Madame », « Monsieur & Madame »).
- [x] 🤖 Tests automatiques de mise en page (`tests/test_template_001_layout.py`).
- [ ] 👤 **Valider visuellement** un PDF : est-ce que tu valides le nom imprimé à la place
  des deux lignes de noms d'exemple, en police serif italique dorée ?

> ⚠️ La date (samedi 17 janvier, 19h00), la salle (« La Première Dame »), le dress code et
> les contacts sont **dessinés dans les images**. Le modèle 001 ne convient donc qu'à cet
> événement. Les pointillés « avant le … » et les contacts de la page 4 restent vides.

## Étape 2 — Compléter les fonctions du pilote ✅

- [x] 🤖 Modifier un invité. Si le nom, la civilité ou la table changent, l'ancien PDF est
  retiré et « Générer les fichiers manquants » refait celui-là seulement, avec le même QR.
- [x] 🤖 Limiter les tentatives : connexion 5 échecs / 15 min par compte (30 par IP),
  mot de passe oublié 3 / heure par email (10 par IP). Nouvelle table `auth_attempt`.
- [x] 🤖 Mot de passe de 8 caractères minimum aussi à l'inscription.
- [x] 🤖 Avertissements de dépréciation supprimés (sauf un avertissement SQLite lié aux tests).
- [x] 🤖 Parcours complet en local dans le navigateur (Cloudinary simulé) : inscription →
  événement → 3 invités → génération → PDF → RSVP « non » → compteurs → modification →
  régénération. Tout est conforme.
- [x] 🤖 Intégration continue GitHub Actions (`.github/workflows/tests.yml`).

## Étape 3 — Mettre en production (à faire ensemble)

> `origin/main` a **8 commits de retard** sur `codex-dev`. Render déploie `main` : la
> production n'aura ces corrections qu'une fois la pull request fusionnée.

1. [x] 👤 Render déploie `main` : **fusionner dans `main` = mettre en production.**
2. [x] 🤖 `codex-dev` poussé sur GitHub (14/12). CI GitHub au vert.
   - [ ] 👤 Créer la pull request `codex-dev` → `main` (texte prêt dans
     `docs/PR_codex-dev_pilote.md`).
3. [ ] 👤 **Sauvegarder PostgreSQL** avant la fusion (Render → base → *Backups* ou
   *Export*). Le déploiement applique une migration (nouvelle table `auth_attempt`,
   sans modification des données existantes).
4. [ ] 👤 Vérifier dans Render → *Environment* que ces variables existent :
   `DATABASE_URL`, `SECRET_KEY`, `BASE_PUBLIC_URL`, `CLOUDINARY_CLOUD_NAME`,
   `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`, `MAIL_HOST`, `MAIL_PORT`, `MAIL_FROM`,
   `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_USE_TLS`, `MAIL_USE_SSL`.
5. [ ] 👤 Fusionner la pull request, attendre le déploiement, puis dans Render → *Shell* :
   `python check_services.py --send-test ton-adresse@exemple.com`
   Résultat attendu : toutes les variables « présent », un email de test reçu.

## Étape 4 — Fiche de test final (sur le site déployé)

Note ✅ ou ❌ et ce que tu observes :

| # | Action | Résultat attendu |
|---|--------|------------------|
| 1 | Créer un compte avec un mot de passe de 5 caractères | Refusé (8 minimum) |
| 2 | Créer un compte valide, se connecter | Tableau de bord affiché |
| 3 | Créer l'événement, ajouter 3 invités (seul, couple, famille de 4) | « 7 personne(s) · 3 groupe(s) » |
| 4 | « Générer les fichiers manquants » | « 3 générée(s), 0 erreur(s) » |
| 5 | Télécharger un PDF, page 2 | Nom centré, table dessous, aucun texte superposé, QR sous le cœur |
| 6 | Page 4 : cliquer « Je ne pourrai pas répondre présent » | La page dit « Je ne serai pas présent » |
| 7 | Confirmer | Page « Merci », compteur « refusées » = 1 |
| 8 | Scanner le QR avec un téléphone | Ouvre l'invitation de cet invité |
| 9 | Modifier la table d'un invité, puis « Générer les fichiers manquants » | 1 générée, 2 déjà disponibles, nouvelle table sur le PDF |
| 10 | « Mot de passe oublié » avec ton email | Email reçu, lien fonctionnel |
| 11 | Se tromper 6 fois de mot de passe | « Trop de tentatives » |

## Étape 5 — Après le pilote (hors périmètre actuel)

- Scanner d'accueil et arrivées séparées (lot 2 du rapport).
- Catalogue de modèles avec date, lieu, échéance RSVP et contacts dynamiques.
- Police manuscrite sur le PDF (nécessite d'ajouter un fichier de police libre de droits).
- Fuseau horaire par événement, abonnements et facturation.

---

## Journal

- 14/12 — État initial : 31 tests Python + 12 assertions JS au vert. Lot en cours commité
  (`530f973`).
- 14/12 — Étapes 1 et 2 réalisées : 54 tests Python + 12 assertions JS au vert, parcours
  complet vérifié en local dans le navigateur. Commits `5ab9f5f` → `e8c99a1`.
