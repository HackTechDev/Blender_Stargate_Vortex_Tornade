"""
Kawoosh (vortex instable) devant un anneau simple — Blender 5.2

Usage :
  blender -b --python kawoosh.py                      # construit la scène et sauve kawoosh.blend
  blender -b --python kawoosh.py -- --render 6,12,20 --out /chemin/dossier [--cycles] [--pct 50]

Axes : la Porte est dans le plan XZ, centrée à l'origine ; le vortex jaillit vers -Y.
Le vortex est un maillage de révolution (entonnoir de tornade à front émoussé) déformé par Geometry Nodes :
  - "Extend" (animé) étire le vortex le long de son axe (0 = rentré, 1 = déployé),
  - des lobes emboîtés (Voronoï 4D sur plusieurs échelles) animés dans le temps font
    « bouillonner » la surface comme une écume en chou-fleur.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# relancé dans une même session Blender : recharger les modules modifiés
for _name in [n for n in sys.modules if n == 'vortex' or n.startswith('vortex.')]:
    del sys.modules[_name]

import bpy  # noqa: E402
from vortex.scene import build_scene, set_engine  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    here = os.path.dirname(os.path.abspath(__file__))
    scn = build_scene()
    cycles = '--cycles' in argv
    set_engine(scn, cycles)
    try:
        scn.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, 'kawoosh.blend'))

    if '--render' in argv:
        frames = [int(x) for x in argv[argv.index('--render') + 1].split(',')]
        out = argv[argv.index('--out') + 1] if '--out' in argv else os.path.join(here, 'renders')
        pct = int(argv[argv.index('--pct') + 1]) if '--pct' in argv else 50
        os.makedirs(out, exist_ok=True)
        scn.render.resolution_percentage = pct
        for f in frames:
            scn.frame_set(f)
            scn.render.filepath = os.path.join(out, f'kawoosh_{f:03d}.png')
            bpy.ops.render.render(write_still=True)
            print('RENDERED', scn.render.filepath)


if __name__ == '__main__':
    main()
