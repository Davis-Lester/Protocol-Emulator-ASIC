import openroad,odb,json,hashlib
from pathlib import Path
t=openroad.Tech();d=openroad.Design(t)
d.readDb('/out/base.odb');b=d.getBlock()
def snapshot():
 return {i.getName():{'master':i.getMaster().getName(),'xy':list(i.getLocation()),'orient':str(i.getOrient()),'status':str(i.getPlacementStatus()),'nets':{p.getMTerm().getName():p.getNet().getName() if p.getNet() else None for p in i.getITerms()}} for i in b.getInsts()}
before=snapshot();i=b.findInst('wire15632');m=b.getDb().findMaster('sg13cmos5l_buf_8');assert i.getMaster().getName()=='sg13cmos5l_buf_1'
pin=lambda m:[(p.getName(),str(p.getIoType()),str(p.getSigType())) for p in m.getMTerms()]
assert pin(i.getMaster())==pin(m);assert m.getHeight()==3780 and m.getWidth()==6240
assert i.findITerm('A').getNet().getName()=='_13951_' and i.findITerm('X').getNet().getName()=='net15632'
assert i.swapMaster(m),'swapMaster refused compatible cell'
i.setOrient('MX');i.setLocation(883680,506520);i.setPlacementStatus('PLACED')
after=snapshot();changed=[n for n in before if before[n]!=after[n]];assert changed==['wire15632'],changed
assert before['wire15632']['nets']==after['wire15632']['nets']
for j in b.getInsts():
 if j==i:continue
 a=i.getBBox();z=j.getBBox();assert not(a.xMin()<z.xMax() and a.xMax()>z.xMin() and a.yMin()<z.yMax() and a.yMax()>z.yMin()),j.getName()
assert any(r.getBBox().yMin()==506520 and r.getOrient()==i.getOrient() and (883680-r.getOrigin()[0])%r.getSite().getWidth()==0 for r in b.getRows())
odb.write_db(b.getDb(),'/out/changed.odb')
pinxy=lambda p:list(p.getAvgXY())
report={'changed_instances':changed,'before':before['wire15632'],'after':after['wire15632'],'all_other_instances_unchanged':True,'all_iterm_connectivity_unchanged':True,'site_aligned_no_overlap':True,'source_Y':pinxy(b.findInst('_23928_').findITerm('Y')),'buffer_A':pinxy(i.findITerm('A')),'buffer_X':pinxy(i.findITerm('X')),'candidate_odb_sha256':hashlib.sha256(Path('/out/changed.odb').read_bytes()).hexdigest()}
Path('/out/eco.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));print('ECO_COMPLETE')
