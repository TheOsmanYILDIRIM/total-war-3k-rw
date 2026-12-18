"""Material-specific UV and normal response calibration, both maps share UVs."""
import numpy as np
# UV frequency multipliers: lower values enlarge features in world space.
# Preserve roof tile channel spacing; enlarge crosswise courses only.
PROFILES={
'plaster':((.72,.72),1.25),'timber':((.72,.67),1.25),'roof_tile':((1.,.64),1.15),
 'thatch':((.42,.42),1.65),'rammed_earth':((.62,.72),1.35),'stone':((.68,.74),1.25),
 'cloth':((1.,1.),1.),'dark_wood':((.72,.67),1.25),'wood_plank':((.76,.70),1.25),
 'roof_ridge':((.78,.72),1.15),'red_timber':((.72,.67),1.30),'furnace_clay':((.72,.72),1.25)}
def calibrate(uv,material,names):
    scale=np.array([PROFILES[n][0] for n in names],dtype=np.float32)
    return uv*scale[material,None,:]
