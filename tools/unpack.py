import zipfile, sys, os
def safe_extract(zpath, dest):
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zpath) as zf:
        for i in zf.infolist():
            n = i.filename
            if n.startswith('/') or '..' in n.split('/') or n.startswith('__MACOSX'): continue
            target = os.path.realpath(os.path.join(dest, n))
            if not target.startswith(os.path.realpath(dest)+os.sep): continue
            if i.is_dir(): os.makedirs(target, exist_ok=True); continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(i) as s, open(target,'wb') as d:
                while True:
                    b = s.read(1<<20)
                    if not b: break
                    d.write(b)
for z in sys.argv[2:]:
    name = os.path.basename(z)[:-4]
    dest = os.path.join(sys.argv[1], name)
    if os.path.exists(dest) and os.listdir(dest): continue
    safe_extract(z, dest)
    # nested zips: unpack each into its own sibling folder
    for root, ds, fs in os.walk(dest):
        for f in fs:
            if f.lower().endswith('.zip'):
                safe_extract(os.path.join(root,f), os.path.join(dest, '_nested', f[:-4]))
                os.remove(os.path.join(root,f))
    print('ok', name, flush=True)
