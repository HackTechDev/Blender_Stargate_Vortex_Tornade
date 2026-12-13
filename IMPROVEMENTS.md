# Idées d'amélioration

Pistes classées par thème. Pour chacune : **effort** (faible, moyen, élevé) et **impact** attendu.
Les idées réalisées décrivent ce qui a été fait, avec le commit correspondant. Les idées restantes
sont regroupées à la fin.

**Bilan : 15 idées sur 22 réalisées.** Restent les idées 2, 3, 4 et 6 (image et lumière) et 12 à 14 (décor).

## Image et lumière

1. **Lueur des arcs électriques (bloom)** — *fait* (`227c1be`)
   Nœud *Glare* en mode *Bloom* dans le compositeur : le flash, l'horizon et les arcs rayonnent,
   l'écume garde son modelé. Réglages `BLOOM_STRENGTH`, `BLOOM_THRESHOLD`, `BLOOM_SIZE`.

2. **Les arcs éclairent l'écume**
   Aujourd'hui, les arcs brillent sans éclairer ce qui les entoure. Une lumière ponctuelle qui
   suit les arcs les plus gros et clignote avec eux ferait réagir la tornade à chaque décharge.
   Effort moyen, impact fort.

3. **Flou de mouvement**
   Avec les secousses et l'aspiration, la caméra bouge vite. Un léger flou de mouvement rendrait
   ces passages plus naturels. Il faudra vérifier qu'il ne brouille pas les arcs, qui changent de
   forme à chaque image.
   Effort faible, impact moyen ; le rendu est un peu plus long.

4. **Profondeur de champ**
   Mise au point qui glisse de la Porte vers la pointe pendant l'orbite.
   Effort faible ; demande plus d'échantillons.

5. **Étalonnage** — *fait*
   Après la lueur, le compositeur bleuit légèrement les tons moyens (sans relever les noirs),
   assombrit les bords de l'image et ajoute un grain fin qui change à chaque image.
   Réglages `GRADE_BLUE`, `VIGNETTE`, `GRAIN`.

6. **Version Cycles soignée**
   `render.sh -e cycles` existe, mais les réglages n'ont été pensés que pour Eevee. La brume et
   l'écume gagneraient beaucoup en Cycles, au prix d'un rendu bien plus long.
   Effort moyen.

## Animation

7. **Les battements se voient sur l'horizon** — *fait* (`02cc800`)
   À chaque « poum », une onde concentrique part du centre de l'horizon, avec une crête lumineuse
   et un creux sombre, et une bouffée d'embruns s'échappe de la tornade.
   Réglages `BEAT_RIPPLE`, `BEAT_SPRAY`, `WAVE_SPEED`.

8. **Ondulations de l'horizon après l'aspiration** — *fait* (`0450545`, puis `8eb6938`)
   Onde de choc quand le vortex rentre, puis le tourbillon se dénoue et l'horizon devient une eau
   calme parcourue de vaguelettes. La merge request n°1 a ajouté un horizon déformable : il se
   creuse vers l'arrière, revient une fois vers l'avant, puis redevient plat.
   Réglages `SLAM_RIPPLE`, `CALM_RIPPLE`, `CALM_SECONDS`, `GATE_PUSH`, `GATE_REBOUND`.

9. **Arcs pendant l'aspiration** — *fait* (`48e9d5c`)
   Les arcs sont répartis sur toute la partie encore visible de la tornade, au lieu de s'entasser
   contre la Porte, et leur bout est projeté vers l'extérieur comme un coup de fouet.

10. **Retrait en cône** — *fait* (`ebad37c`)
    Comme dans la série, la tornade rentre en dôme puis en cône : large au ras de la Porte,
    effilée vers la pointe. Réglages `CONE_BASE`, `CONE_SHAPE`.

11. **Variations** — *fait* (`18927a4`)
    Une graine unique `SEED` pilote tout l'aléatoire : lobes, embruns, brume, arcs, ondulation de
    l'axe, secousses et textures. `SEED = 0` reproduit exactement l'animation de référence.

## Décor

12. **Une vraie Porte des étoiles**
    L'anneau est un simple tore. Ajouter les chevrons, l'anneau intérieur gravé de symboles et
    la séquence de composition avant l'ouverture : l'anneau tourne et les chevrons s'allument.
    Effort élevé, impact très fort. La formation de l'horizon dure désormais 2 s, ce qui laisse
    déjà la place à une partie de cette séquence.

13. **Une salle autour**
    Le décor est un sol infini sur fond noir : sa ligne d'horizon se voit nettement pendant
    l'orbite. Une rampe, des murs ou une simple brume de fond donneraient de l'échelle.
    Effort moyen à élevé.

14. **L'horizon éclaire la salle**
    Des reflets d'eau qui dansent sur le sol et l'anneau (texture animée projetée par une lampe),
    surtout pendant les 12 s d'horizon ouvert à la fin.
    Effort moyen, impact fort.

## Son

15. **Bande sonore** — *fait* (`14f6d9d`, puis `c794858`)
    Entièrement synthétisée par `sound.py`, sans fichier audio externe, donc sans problème de
    droits : souffle de formation, « boum » du flash, grondement et clapotis, battements, un
    grésillement par arc, aspiration, choc du retour, puis bourdonnement de la Porte ouverte.
    `render.sh` l'ajoute au MP4 (option `-S` pour une vidéo muette). Réglage `GATE_HUM`.
    Elle n'a été contrôlée que par spectrogramme et mesures de niveau : reste à l'écouter.

## Rendu et outils

16. **Reprise d'un rendu interrompu** — *fait* (`af0833c`)
    `render.sh -c` reprend le rendu le plus récent avec ses réglages d'origine (`reglages.env`).
    Les images déjà présentes ne sont jamais recalculées ; la dernière écrite est refaite.

17. **Estimation du temps restant** — *fait* (`e95f86e`)
    La progression affiche le temps moyen par image, le temps restant et l'heure de fin prévue.

18. **Aperçu GIF pour le README** — *fait* (`06d8743`)
    `render.sh -G` (ou `render_mini.sh -G`) produit un GIF léger de 480 px. Le README explique
    comment l'y ajouter. Reste à faire : rendre un extrait et placer le GIF en tête du README.

19. **Découper `kawoosh.py`** — *fait* (`56d529e`)
    Le script est réparti dans le paquet `vortex/` : réglages (`params.py`), minutage, tornade,
    arcs, Porte, matériaux, caméra, compositeur et assemblage. La scène construite est identique.

20. **Vérifications automatiques** — *fait* (`a8e1032`)
    `./check.sh` contrôle la scène sans rendu : durée, longueur de la tornade, cadrage, distance
    de la caméra, battements, arcs, aspiration, creux de l'horizon et lueur. Il signale une scène
    périmée par rapport aux réglages.

## Dépôt

21. **Licence** — *fait* (`0b8ade0`)
    Code sous licence MIT (fichier `LICENSE`).

22. **Images de référence** — *fait* (`085a7a4`)
    Les images de `reference/`, tirées de la série, ne sont plus versionnées : elles restent en
    local et sont ignorées par Git. Elles subsistent dans l'historique des anciens commits.

## Réalisé en dehors de cette liste

- **Horizon déformable et impulsion unique**, par la merge request n°1 (`8eb6938`).
- **Vidéo de 29,5 s** (`4ddf1f1`) : formation de 2 s, 11 s à taille maximale avec 7 battements,
  12 s d'horizon ouvert à la fin. Réglages `FORM_SECONDS`, `HOLD_SECONDS`, `OPEN_SECONDS`.
- **Caméra animée réactivée** (`af13330`), après son passage en plan fixe par la merge request n°1.

## Par où continuer

| Idée | Effort | Impact |
|---|---|---|
| 3. Flou de mouvement | faible | moyen |
| 2. Les arcs éclairent l'écume | moyen | fort |
| 14. L'horizon éclaire la salle | moyen | fort |
| 13. Une salle autour | moyen à élevé | fort |
| 12. Vraie Porte des étoiles | élevé | très fort |
