# Rapport de l'atelier d'auto-amélioration

**Version courante : v1** — 1 proposition(s) adoptée(s), 2 rejetée(s), 0 retour(s) arrière, 0 changement(s) du socle approuvé(s) par un humain.

Intégrité du registre : **saine**.

## Configuration courante

- modèle `openai/gpt-oss-120b`, 25 étapes, température 0.0
- consignes complémentaires : 0 caractères
- mémoire : 0 leçon(s)

## Historique

| # | date | type | version | modification | décision | visible | mis de côté | motif |
|---|---|---|---|---|---|---|---|---|
| 0 | 2026-11-29 | origine | v0 | — | origine |  |  |  |
| 1 | 2026-11-29 | rejet | v0 | consignes/remplacer : Investigation method (general, applies to any incident question): 1. Start with `list_sour… | rejetee | 31 | 31 | régression : visible -6, mis de côté -6 |
| 2 | 2026-11-29 | rejet | v0 | reglages/regler : {"etapes_max": 25} | rejetee | 34 | 45 | régression : visible -3, mis de côté +8 |
| 3 | 2026-11-29 | adoption | v1 | reglages/regler : {"etapes_max": 25} | adoptee | 34 | 45 | précision : mis de côté +8, visible -3 [barrière recalibrée par le test A/A ; rejet antérieur avec PERTE_MAX=2 conservé au registre] |

## Demandes de changement du socle

Aucune.

_Rapport produit par `atelier rapport`, sans appel de modèle, à partir du registre chaîné._
