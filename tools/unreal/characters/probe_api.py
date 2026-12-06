# Lists the MetaHuman classes of the editor's `unreal` module, with their properties and methods, into
# unreal/Saved/metahuman_api.txt. Run: UnrealEditor-Cmd MakeAlive.uproject -run=pythonscript -script=<this file>
import unreal, os, inspect

out = os.path.join(unreal.Paths.project_saved_dir(), 'metahuman_api.txt')
lines = []
for name in sorted(dir(unreal)):
    if 'MetaHuman' in name or 'Groom' in name and name.startswith('Groom'):
        obj = getattr(unreal, name)
        lines.append('== ' + name)
        if inspect.isclass(obj):
            for m in sorted(dir(obj)):
                if m.startswith('_'):
                    continue
                lines.append('   ' + m)
open(out, 'w').write('\n'.join(lines))
unreal.log('PROBE written %s (%d lines)' % (out, len(lines)))
