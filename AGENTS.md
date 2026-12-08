# SHARP SHARP — Instructions de développement

## 1. Présentation du projet

Sharp Sharp est une plateforme web de livraison de colis et de
documents destinée initialement à Brazzaville, en République du Congo.

Le projet doit évoluer vers une application professionnelle,
sécurisée, maintenable et adaptée aux ordinateurs et smartphones.

## 2. Environnement technique

- Python 3.12
- Django 5.2
- SQLite pour le développement local
- HTML5, CSS3 et JavaScript
- Git et GitHub
- GitHub Actions pour l'intégration continue
- Windows, PowerShell et Visual Studio Code
- Environnement virtuel Python : .venv

## 3. Règles générales de développement

- Analyser les fichiers existants avant toute modification.
- Respecter l'architecture et les conventions du projet.
- Produire un code propre, professionnel et maintenable.
- Respecter les principes SOLID, DRY et KISS lorsque pertinents.
- Privilégier les fonctionnalités natives de Django.
- Éviter les dépendances inutiles.
- Préserver les fonctionnalités existantes.
- Commenter en français les blocs importants du code.
- Rédiger les explications techniques en français.
- Utiliser des noms de variables et de fonctions explicites.
- Enregistrer les fichiers en UTF-8.

## 4. Architecture

- `backend/config/` contient la configuration, les routes et les points d’entrée Django.
- `backend/clients/` contient les comptes, les profils et les fonctionnalités client.
- `backend/livraisons/` contient les commandes, les livreurs, le suivi et les incidents.
- Chaque application Django contient ses migrations et ses tests.
- `frontend/templates/` contient les pages HTML rendues par Django, y compris les pages client et livreur.
- `frontend/static/` regroupe le CSS, le JavaScript et les images.
- `manage.py` et `requirements.txt` restent à la racine du dépôt, avec le pipeline dans `.github/workflows/`.
- La base SQLite locale et le fichier `.env` restent à la racine et sont ignorés par Git.

Lancer les commandes Django depuis la racine du dépôt. Les points d’entrée
de déploiement sont `backend.config.wsgi:application` et `backend.config.asgi:application`.
Pour les imports Python, utiliser `backend.clients` et `backend.livraisons`
entre les applications. Conserver les labels Django `clients` et `livraisons`
dans les migrations et les relations entre modèles.

## 5. Design et expérience utilisateur

- Conserver l'identité visuelle de Sharp Sharp.
- Couleur principale : jaune #FFD400.
- Couleur de fond sombre : #0B0B0B.
- Concevoir des interfaces modernes et professionnelles.
- Utiliser une navigation cohérente entre les pages.
- Privilégier les templates Django réutilisables.
- Centraliser les styles CSS communs.
- Garantir une interface responsive.
- Utiliser des messages d'erreur et de succès explicites.
- Respecter les principes d'accessibilité.
- Utiliser le français pour les interfaces utilisateur.
- Afficher les prix en FCFA.

## 6. Sécurité

- Respecter la protection CSRF de Django.
- Vérifier les permissions côté serveur.
- Restreindre l'accès aux commandes à leurs propriétaires.
- Vérifier côté serveur les droits sur chaque commande, y compris sur la page de détail. Toute reprise de livraisons anciennes exige une preuve de rattachement au compte.
- Restreindre les actions livreur aux courses qui leur sont affectées.
- Vérifier les transitions de statut des livraisons.
- Préserver la protection des codes de remise.
- Ne jamais exposer les clés secrètes ou les mots de passe.
- Utiliser les variables d'environnement pour les secrets.
- Ne jamais versionner la base de données locale ou les secrets.
- Préserver les données existantes lors des migrations.

## 7. Tests automatisés

- Organiser les tests dans des dossiers tests/ dédiés.
- Séparer les tests par fonctionnalité.
- Tester les cas nominaux, les erreurs et les permissions.
- Ajouter des tests pour chaque nouvelle fonctionnalité métier.
- Maintenir la compatibilité avec GitHub Actions.
- Exécuter les vérifications Django et la suite de tests après chaque modification importante. Utiliser une base de test isolée pour les scénarios qui écrivent des données.
- Corriger les régressions avant de considérer une tâche comme terminée.

Commandes de validation sous PowerShell :

    & .\.venv\Scripts\python.exe manage.py check

    & .\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run

    & .\.venv\Scripts\python.exe manage.py test --verbosity 1

    git diff --check

## Connexion Google en développement

La connexion Google utilise un client OAuth de type application Web.
Configurer `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` et
`GOOGLE_REDIRECT_URI` dans l’environnement du processus Django.
Pour `http://127.0.0.1:8000`, déclarer exactement
`http://127.0.0.1:8000/client/google/retour/` dans la console Google Cloud.
Un compte existant peut associer Google depuis « Mon compte » après connexion.
La première inscription avec Google demande un numéro congolais.

Pour afficher l’adresse e-mail de contact en pied de page et dans l’édition du profil,
configurer `SHARP_SHARP_SUPPORT_EMAIL` avec l’adresse officielle de l’équipe.

## 8. Gestion Git

- Vérifier la branche active avant de travailler.
- Préserver les modifications locales de l'utilisateur.
- Utiliser une branche dédiée pour chaque fonctionnalité.
- Produire des commits cohérents et explicites.
- Rédiger les messages de commit en anglais.
- Vérifier les fichiers avant de les ajouter à Git.
- Demander l'autorisation avant un commit, un push ou un merge.
- Ne jamais utiliser de commandes Git destructives sans autorisation.

## 9. Méthode de travail

Pour chaque tâche :

1. Examiner le code source existant.
2. Identifier les fichiers concernés.
3. Présenter brièvement l'approche retenue.
4. Attendre la validation de cette étape par le responsable du projet, puis modifier directement les fichiers locaux.
5. Exécuter les vérifications et les tests.
6. Corriger les éventuelles erreurs.
7. Présenter les résultats obtenus.
8. Indiquer les fichiers créés et modifiés.

Travailler progressivement, fonctionnalité par fonctionnalité.

Lorsque cela est possible, effectuer directement les modifications
dans le projet au lieu de fournir uniquement du code à copier.

Demander une clarification lorsqu'une décision importante
concerne le fonctionnement métier ou l'architecture générale.