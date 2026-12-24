# Guardian AI — Directeur Exécutif Autonome

[English version](README.md)

![Guardian AI Interface](assistant_gui.png)

## 👁️ Vision et Positionnement
Guardian AI n’est pas un simple assistant vocal ou un outil de productivité. C’est le **Directeur Exécutif Autonome** de votre ordinateur : un système multi-agents doté d’une conscience contextuelle profonde, capable d’observer, d’anticiper, de décider et d’agir en temps réel tout en respectant la souveraineté de l’utilisateur.

Là où Siri, Copilot ou ChatGPT Desktop attendent une commande explicite, Guardian AI opère comme un véritable OS intelligent superposé : il comprend l’intention implicite, apprend vos habitudes, protège proactivement et optimise continuellement. Il transforme le PC en une entité semi-autonome, tout en gardant l’humain au centre de la boucle de décision.

> 💡 **Slogan :** « Votre PC ne travaille plus pour vous. Il pense avec vous. »

---

## 🏗️ Architecture Multi-Agents (Version Réelle & Implémentée)

Le système est orchestré par un cœur intelligent central (**Orchestrator Core**) qui reçoit les entrées vocales ou textuelles, vérifie la sécurité via un **Security Engine** et collabore avec des agents spécialisés pour accomplir des tâches complexes.

```text
                  Guardian AI (Orchestrator Core V2)
                                │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
   System & Context Layer   Security & Trust Layer   User & Experience Layer
          │                    │                    │
   ┌──────┴──────┐      ┌──────┴──────┐      ┌──────┴──────┐
   │             │      │             │      │             │
FileAgent     SystemAgent  SecurityAgent  VisionAgent   PersonalAgent
MemoryAgent   ProjectAgent                 EmotionalAgent ArchitectAgent
PerformanceAgent RecoveryAgent             AutomationAgent
```

---

## 🤖 Liste Détaillée des Agents Réels

Voici la liste des agents répertoriés dans le dossier [agents/](agents) :

1. **`SystemAgent`** : Contrôle et effectue des audits du système d'exploitation, gère l'état du matériel, lance les applications externes et exécute les lignes de commande de manière sécurisée.
2. **`AutomationAgent`** : Automatise des routines répétitives (emails via SMTP, tâches chronobiotiques planifiées, scripts personnalisés).
3. **`FileAgent`** : Recherche, indexe sémantiquement et organise des fichiers ou dossiers locaux au sein du système.
4. **`MemoryAgent`** : Synchronise la mémoire partagée et assure la liaison avec le double numérique (*Digital Twin*) en gérant l'historique et les graphes de connaissances.
5. **`PerformanceAgent`** : Analyse la consommation des ressources système (CPU, RAM, stockage, température) et applique des optimisations de cache (Auto-Heal) pour libérer de l'espace.
6. **`VisionAgent`** : Permet la compréhension de l'écran en temps réel (OCR, capture d'écran via `Pillow`, clics simulés via `PyAutoGUI`).
7. **`RecoveryAgent`** : Crée des points de restauration (*snapshots* de l'espace de travail) et orchestre un système de restauration en un clic en cas de crash.
8. **`PersonalAgent`** : Analyse le comportement de l'utilisateur, suit ses préférences et propose des recommandations personnalisées pour l'environnement de travail.
9. **`ProjectAgent`** : Analyse les dépôts de code (historique Git, dépendances actives) pour obtenir un contexte de développement sur le projet en cours.
10. **`EmotionalAgent`** : Détecte l'humeur ou le niveau de stress de l'utilisateur à partir des messages ou du rythme de saisie pour adapter les paramètres vocaux de réponse (TTS).
11. **`ArchitectAgent`** : Conçoit des plans d'architecture de code et suggère des structures d'optimisation de workspace pour le développement.
12. **`SecurityAgent` (AI Permission Manager)** : Évalue les commandes demandées et applique une politique stricte d'autorisation pour empêcher les actions malveillantes.

---

## 🛠️ Aspects Techniques Innovants
* **Orchestration Cognitive par LLM** : L'Orchestrateur interroge en priorité une instance locale de **Ollama** (`http://localhost:11434`) pour planifier et découper les requêtes de l'utilisateur en étapes logiques distribuées aux agents. Si Ollama n'est pas détecté, le système bascule sur un routeur basé sur des règles locales.
* **Architecture Événementielle (Event Bus)** : Tous les agents communiquent par événements de manière décentralisée via un bus global, permettant de tracer graphiquement leur réflexion (*Chain of Thought*) en direct sur l'interface graphique (HUD).
* **Interface Futuriste HUD (Sci-Fi)** : Une interface graphique interactive développée avec PyQt5 qui affiche un terminal en temps réel, des graphiques de charge système, des notifications dynamiques (Toast Popups) et un avatar vocal animé.

---

## 🚀 Guide d'Installation et Lancement

### Prérequis
* **Python 3.8** ou version ultérieure installée.
* Un microphone configuré (requis par l'agent de reconnaissance vocale `SpeechRecognition`).

### Étape 1 : Cloner le projet et se positionner dans le dossier
```bash
git clone https://github.com/ASSIAbouamir/assistant_voice.git
cd assistant_voice
```

### Étape 2 : Installer les bibliothèques requises
Installez les dépendances via le fichier [requirements.txt](requirements.txt) :
```bash
pip install -r requirements.txt
```
> 💡 *Note : Si vous rencontrez un problème d'installation de `PyAudio`, vous pouvez utiliser le fichier `.whl` adapté à votre version de Python ou l'installer via votre gestionnaire de paquets système.*

### Clés d'API (facultatif)
Copiez `.env.example` vers `.env` et remplissez seulement les services que vous utilisez. Ce fichier ne doit jamais être publié.

### Étape 3 (Recommandé) : Lancer Ollama pour l'orchestration IA
Pour exploiter la décomposition intelligente des tâches :
1. Téléchargez et lancez [Ollama](https://ollama.com).
2. Téléchargez un modèle de langage compatible (ex. `llama3` ou `mistral`) :
   ```bash
   ollama run llama3
   ```
3. L'Orchestrateur détectera automatiquement l'instance d'Ollama au lancement. Si Ollama n'est pas actif, le projet fonctionnera toujours en mode dégradé avec un routeur par mots-clés.

### Étape 4 : Lancer l'application
Démarrez l'application principale :
```bash
python run.py
```

### Note de Développement (Ressources Qt)
Si vous modifiez les ressources graphiques (fichiers dans `rec.qrc`), compilez à nouveau le fichier de ressources pour PyQt5 :
```bash
pyrcc5 rec.qrc -o rec_rc.py
```

## 🎯 Positionnement Marché
Guardian AI se distingue par :
1. Son passage d'**assistant réactif** à **directeur proactif**.
2. L'**AI Permission Manager** comme nouveau standard de sécurité contextuelle.
3. Le **Desktop Digital Twin** comme interface de connaissance sémantique.
4. L'équilibre parfait entre autonomie et contrôle humain (niveaux de confiance réglables : *Observateur → Conseiller → Directeur → Autonome*).

## Licence

[MIT](LICENSE)
