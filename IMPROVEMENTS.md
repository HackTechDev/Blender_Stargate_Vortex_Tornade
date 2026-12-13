# Idées d'amélioration

Pistes classées par thème. Pour chacune : **effort** (faible, moyen, élevé) et **impact** attendu.
Les plus rentables sont regroupées à la fin.

## Image et lumière

1. **Lueur des arcs électriques (bloom)**
   Les arcs ont un halo, mais l'image n'a aucun effet de lueur. Un nœud *Glare* (mode *Bloom*)
   dans le compositeur ferait rayonner les arcs, le flash et l'horizon.
   Effort faible, impact fort.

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

5. **Étalonnage**
   Léger vignettage, grain et dominante bleue dans le compositeur, pour un rendu plus « film ».
   Effort faible.

6. **Version Cycles soignée**
   `render.sh -e cycles` existe, mais les réglages n'ont été pensés que pour Eevee. La brume et
   l'écume gagneraient beaucoup en Cycles, au prix d'un rendu bien plus long.
   Effort moyen.

## Animation

7. **Les battements se voient sur l'horizon** — *fait*
   Une onde concentrique sur la surface de l'horizon à chaque « poum », et une bouffée
   d'embruns au même moment.
   Effort moyen, impact moyen.

8. **Ondulations de l'horizon après l'aspiration** — *fait*
   L'horizon redevient une surface d'eau calme qui ondule doucement, comme dans la série.
   Effort moyen, impact fort sur la fin.

9. **Arcs pendant l'aspiration** — *fait*
   Les arcs se resserrent beaucoup près de la Porte pendant que la tornade rentre. Il faudrait
   les répartir mieux, ou les faire « fouetter » vers l'extérieur.
   Effort faible.

10. **Retrait en cône** — *fait*
    La tornade s'amincit en rentrant. Dans la référence, elle s'évase plutôt en cône vers la
    Porte. À comparer avec `reference/profil_1m08_images_40-76.png`.
    Effort moyen.

11. **Variations** — *fait*
    Une graine unique (`SEED`) pour tout l'aléatoire : lobes, embruns, arcs, secousses. On
    obtiendrait facilement plusieurs prises différentes.
    Effort faible.

## Décor

12. **Une vraie Porte des étoiles**
    L'anneau est un simple tore. Ajouter les chevrons, l'anneau intérieur gravé de symboles et
    la séquence de composition avant l'ouverture : l'anneau tourne et les chevrons s'allument.
    Effort élevé, impact très fort ; allonge l'animation.

13. **Une salle autour**
    Le décor est un sol infini sur fond noir. Une rampe, des murs ou une simple brume de fond
    donneraient de l'échelle, surtout pendant l'orbite.
    Effort moyen à élevé.

14. **L'horizon éclaire la salle**
    Des reflets d'eau qui dansent sur le sol et l'anneau (texture animée projetée par une lampe).
    Effort moyen, impact fort.

## Son

15. **Bande sonore** — *fait*
    Grondement au jaillissement, battements sourds, crépitements, aspiration. `ffmpeg` peut
    ajouter une piste audio à la vidéo dans `render.sh`. Il faut trouver ou créer les sons, avec
    des droits compatibles avec un dépôt public.
    Effort moyen, impact très fort.

## Rendu et outils

16. **Reprise d'un rendu interrompu** — *fait*
    Sur une machine sans carte graphique, un rendu complet est long. Ne pas recalculer les images
    déjà présentes (option *Overwrite* désactivée) permettrait de reprendre après une coupure.
    Effort faible, très utile.

17. **Estimation du temps restant** — *fait*
    `render.sh` affiche déjà le numéro d'image ; il pourrait afficher l'heure de fin estimée.
    Effort faible.

18. **Aperçu GIF pour le README** — *fait*
    Un petit GIF de l'animation en haut du README. `render_mini.sh` pourrait le produire.
    Effort faible.

19. **Découper `kawoosh.py`** — *fait*
    Le script dépasse 1 400 lignes. Le séparer en modules (timing, tornade, arcs, caméra,
    matériaux) faciliterait les modifications.
    Effort moyen ; aucun changement visible.

20. **Vérifications automatiques** — *fait*
    Un petit script qui contrôle, sans rendu, le cadrage et la taille de la tornade aux images
    clés, comme les vérifications faites jusqu'ici.
    Effort moyen.

## Dépôt

21. **Licence** — *fait*
    Code sous licence MIT (fichier `LICENSE`).

22. **Images de référence** — *fait*
    Les images de `reference/`, tirées de la série, ne sont plus versionnées : elles restent en
    local et sont ignorées par Git. Elles subsistent dans l'historique des anciens commits.

## Par où commencer

| Idée | Effort | Impact |
|---|---|---|
| 1. Lueur (bloom) | faible | fort |
| 16. Reprise d'un rendu | faible | très utile |
| 8. Ondulations de l'horizon | moyen | fort |
| 2. Les arcs éclairent l'écume | moyen | fort |
| 15. Bande sonore | moyen | très fort |
| 12. Vraie Porte des étoiles | élevé | très fort |
