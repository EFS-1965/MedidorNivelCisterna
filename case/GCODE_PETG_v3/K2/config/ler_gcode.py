# Lê extrusões do G-code (G1/G2/G3 com E>0) por camada e tipo. Arcos interpolados.
import re, math
def ler(path):
    segs=[]; x=y=z=0.0; tipo="?"; rel_e=True
    pat=re.compile(r'([XYZEIJ])(-?\d*\.?\d+)')
    for ln in open(path,errors="ignore"):
        if ln.startswith(";TYPE:"): tipo=ln[6:].strip(); continue
        if ln.startswith("M83"): rel_e=True
        if ln.startswith("M82"): rel_e=False
        c=ln.split(";")[0].strip()
        if not c or c[0]!="G": continue
        g=c.split()[0]
        if g not in ("G0","G1","G2","G3"): continue
        p={k:float(v) for k,v in pat.findall(c)}
        nx,ny,nz=p.get("X",x),p.get("Y",y),p.get("Z",z)
        e=p.get("E",0.0)
        if e>0 and (nx!=x or ny!=y):
            if g in ("G2","G3") and ("I" in p or "J" in p):
                cx,cy=x+p.get("I",0),y+p.get("J",0)
                a0=math.atan2(y-cy,x-cx); a1=math.atan2(ny-cy,nx-cx); r=math.hypot(x-cx,y-cy)
                if g=="G3" and a1<=a0: a1+=2*math.pi
                if g=="G2" and a1>=a0: a1-=2*math.pi
                n=max(2,int(abs(a1-a0)*r/0.2)); px,py=x,y
                for i in range(1,n+1):
                    a=a0+(a1-a0)*i/n; qx,qy=cx+r*math.cos(a),cy+r*math.sin(a)
                    segs.append((round(nz,3),tipo,px,py,qx,qy)); px,py=qx,qy
            else:
                segs.append((round(nz,3),tipo,x,y,nx,ny))
        x,y,z=nx,ny,nz
    return segs
