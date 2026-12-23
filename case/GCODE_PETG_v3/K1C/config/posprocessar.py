# Embute miniaturas PNG 96x96 e 300x300 (desenhadas das trajetórias) e troca printer_settings_id
# para o nome do perfil de sistema, para o Creality Print reconhecer a impressora. Só muda comentários.
import sys, os, io, base64, hashlib
sys.path.insert(0,os.path.dirname(__file__))
from ler_gcode import ler
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection
def png(segs,px):
    fig=plt.figure(figsize=(1,1),dpi=px); ax=fig.add_axes([0,0,1,1],projection="3d")
    ss=[s for s in segs if s[1] not in ("Skirt","Brim","Custom")]
    linhas=[[(x0,y0,z),(x1,y1,z)] for z,t,x0,y0,x1,y1 in ss[::max(1,len(ss)//60000)]]
    cores=["#9aa4ad" if t.startswith("Support") else "#e8762c" for z,t,*_ in ss[::max(1,len(ss)//60000)]]
    ax.add_collection3d(Line3DCollection(linhas,colors=cores,linewidths=0.6*px/300))
    xs=[p[0] for l in linhas for p in l]; ys=[p[1] for l in linhas for p in l]; zs=[p[2] for l in linhas for p in l]
    cx,cy=(min(xs)+max(xs))/2,(min(ys)+max(ys))/2; r=max(max(xs)-min(xs),max(ys)-min(ys))/2*1.05
    ax.set_xlim(cx-r,cx+r); ax.set_ylim(cy-r,cy+r); ax.set_zlim(0,2*r); ax.view_init(35,-60); ax.set_axis_off()
    fig.patch.set_facecolor("#2b2b2b"); ax.set_facecolor("#2b2b2b")
    b=io.BytesIO(); fig.savefig(b,format="png",facecolor=fig.get_facecolor()); plt.close(fig); return b.getvalue()
def bloco(dados,w):
    t=base64.b64encode(dados).decode(); ls=[t[i:i+78] for i in range(0,len(t),78)]
    return [f"; thumbnail begin {w}x{w} {len(t)}"]+["; "+l for l in ls]+["; thumbnail end",";"]
def mov(linhas): return hashlib.sha256("".join(l for l in linhas if l.strip() and not l.lstrip().startswith(";")).encode()).hexdigest()
for gc in sys.argv[1:]:
    L=open(gc).read().splitlines(keepends=True)
    if any("THUMBNAIL_BLOCK_START" in l for l in L[:20]): print("já tem miniatura:",gc); continue
    antes=mov(L); segs=ler(gc)
    p96,p300=png(segs,96),png(segs,300)
    i=next(k for k,l in enumerate(L) if l.startswith("; HEADER_BLOCK_END"))
    novo=["\n","; THUMBNAIL_BLOCK_START\n",";\n"]+[x+"\n" for x in bloco(p96,96)+bloco(p300,300)]+["; THUMBNAIL_BLOCK_END\n"]
    L=L[:i+1]+novo+L[i+1:]
    n=0
    for k,l in enumerate(L):
        if l.startswith("; printer_settings_id = Creality K1C 0.4 nozzle (resolvido)"):
            L[k]="; printer_settings_id = Creality K1C 0.4 nozzle\n"; n+=1
    depois=mov(L); assert antes==depois, "movimentos mudaram!"
    open(gc,"w").write("".join(L))
    open(os.path.splitext(gc)[0]+"_miniatura.png","wb").write(p300)
    print(os.path.basename(gc),"miniaturas ok, printer_settings_id trocado:",n,"| movimentos idênticos:",antes==depois)
