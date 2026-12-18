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

## Étape 3 — Mettre en production ✅ (18/12/2026)

- [x] 🤖 Fusion de `codex-dev` dans `main` et push : Render déploie automatiquement `main`.
- [x] 🤖 1er déploiement en échec (`No module named 'psycopg'`) : SQLAlchemy 2.1 non figé
  choisissait le mauvais pilote PostgreSQL. Corrigé (pilote explicite + versions figées),
  reproduit puis vérifié en local, redéployé.
- [x] 🤖 Vérifié depuis l'extérieur : nouvelle version en ligne, migration appliquée sur
  PostgreSQL (la table `auth_attempt` enregistre bien les échecs de connexion).
- ℹ️ Pas de Shell sur le plan gratuit Render : Cloudinary et SMTP se vérifient avec la fiche
  de test ci-dessous (points 4 et 10). En cas d'échec, copier les logs Render.
- ⚠️ Plan gratuit : le site s'endort sans visite et met jusqu'à ~1 min à se réveiller.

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
- 18/12 — Mise en production réussie après correction du pilote PostgreSQL (`a6b2945`).
- 14/12 — Étapes 1 et 2 réalisées : 54 tests Python + 12 assertions JS au vert, parcours
  complet vérifié en local dans le navigateur. Commits `5ab9f5f` → `e8c99a1`.
