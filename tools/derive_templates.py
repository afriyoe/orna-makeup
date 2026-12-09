"""Re-derive region masks from Roblox's OFFICIAL makeup templates (run when Roblox updates them).

1) Download from https://create.roblox.com/docs/avatar/makeup  (Template textures + Template heads):
     Photoshop-Gimp-Realistic-Mesh.zip, Photoshop-Gimp-Blocky-Mesh.zip,
     Blender-Realistic-Mesh.zip, Blender-Blocky-Mesh.zip
   or straight from GitHub LFS:
     https://media.githubusercontent.com/media/Roblox/creator-docs/main/content/en-us/assets/makeup/resources/<name>.zip
2) Unzip into ./rbx-tpl as ps_real, ps_blocky, bl_real, bl_blocky and run this script from that folder:
     cd rbx-tpl && python ../tools/derive_templates.py
3) Re-run the lid-rim calibration for the realistic head:
     python tools/calibrate_lash.py   (needs bpy)
"""
import os
import numpy as np, json
from PIL import Image
from scipy import ndimage as ndi
S=1024
src={'realistic':('ps_real/Photoshop_2D','bl_real/Blender'),'blocky':('ps_blocky/Photoshop_2D','bl_blocky/Blender')}
for v,(ps,bl) in src.items():
    out=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','templates',v)
    meta={}
    for r in ['Eyes','Lips','Face']:
        a=np.array(Image.open(f'{ps}/{r}_Region.png').convert('RGBA')).astype(int)
        allowed=a[...,3]>8
        if r=='Eyes': ref=np.array([208,192,96])
        elif r=='Lips': ref=np.array([176,48,48])
        else: ref=np.array([96,144,160])
        pure=(np.abs(a[...,:3]-ref).sum(-1)<70)&(a[...,3]>200)
        core=ndi.binary_opening(pure,iterations=4)
        core=ndi.binary_fill_holes(ndi.binary_closing(core,iterations=3))&allowed
        core=(ndi.gaussian_filter(core.astype(float),4)>0.5)&allowed  # smooth jagged hatch edges
        # downsample to 1024 with conservative (all-4-pixels) rule for allowed, any rule not used
        def down(m,mode):
            m=m.reshape(S,2,S,2)
            return m.all(axis=(1,3)) if mode=='all' else m.any(axis=(1,3))
        al=down(allowed,'all'); co=down(core,'all')
        Image.fromarray((al*255).astype(np.uint8)).save(f'{out}/mask_{r.lower()}.png')
        Image.fromarray((co*255).astype(np.uint8)).save(f'{out}/core_{r.lower()}.png')
        lab,n=ndi.label(co); comps=[]
        for i in range(1,n+1):
            ys,xs=np.where(lab==i)
            if len(ys)<200: continue
            comps.append({'cx':float(xs.mean()),'cy':float(ys.mean()),'x0':int(xs.min()),'x1':int(xs.max()),'y0':int(ys.min()),'y1':int(ys.max()),'px':int(len(ys))})
        ys,xs=np.where(al)
        meta[r.lower()]={'allowed_px':int(al.sum()),'bbox':[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())],'core_components':sorted(comps,key=lambda c:c['cx'])}
    base=Image.open(f'{bl}/Textures/TransferTarget_FullHead_Mat_ALB.png').convert('RGB').resize((S,S),Image.LANCZOS)
    base.save(f'{out}/base_skin.png')
    uv=Image.open(f'{ps}/Face_UVs.png').convert('RGBA').resize((S,S),Image.LANCZOS); uv.save(f'{out}/uv_wire.png')
    comb=Image.open(f'{ps}/Face_Region_Combined.png').convert('RGBA').resize((S,S),Image.LANCZOS); comb.save(f'{out}/regions_color.png')
    meta['lash_edge']='bottom' if v=='realistic' else 'top'  # verified by 3D render
    json.dump(meta,open(f'{out}/regions.json','w'),indent=1)
    print(v,json.dumps(meta)[:900])
