"""Entry point inside Blender: blender ... --python run.py -- <task> [arguments]. forge.py starts it; MECHA_DIR names the machine folder."""
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
task, args = sys.argv[sys.argv.index('--') + 1], sys.argv[sys.argv.index('--') + 2:]
if task == 'build':
    from mechaforge.build import main
elif task == 'stills':
    from mechaforge.build import stills as main
elif task == 'check':
    from mechaforge.check import main
elif task == 'compare':
    from mechaforge.compare import main
elif task == 'zones':
    from mechaforge.compare import zones as main
elif task == 'zones_sheet':
    from mechaforge.compare import zones_sheet as main
elif task == 'film':
    from mechaforge.film import main
elif task == 'sheet':
    from mechaforge.film import sheet as main
else:
    raise SystemExit('unknown task ' + task)
main(args)
