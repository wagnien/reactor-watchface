"""Build an animated HTML preview of Reactor (build/preview/preview.html) and render drawable preview.png.

The page mirrors gen_wff.py's layout by hand, so keep the two in step.
"""
import base64, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from art import BEZEL, GAUGE, HR_C, WX_C, RING, STEPS_BAR, GEARS, HANDS, PIVOT, SUN_PILLS
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "app", "src", "main", "res")
WORK = os.path.join(ROOT, "build", "preview")
CHROMIUM = os.environ.get("CHROMIUM") or ("/opt/pw-browsers/chromium" if os.path.exists("/opt/pw-browsers/chromium") else None)

def b64(p): return base64.b64encode(open(p, "rb").read()).decode()
PNG = sorted(f[:-4] for f in os.listdir(f"{RES}/drawable-nodpi") if f.endswith(".png") and f != "preview.png")
IMG = {n: "data:image/png;base64," + b64(f"{RES}/drawable-nodpi/{n}.png") for n in PNG}
FONTS = {n: b64(f"{RES}/font/{n}.ttf") for n in ("orbitron_500", "inter_600", "inter_500")}
GEO = dict(PIVOT=PIVOT, SUN_PILLS=SUN_PILLS, BEZEL=BEZEL, GAUGE=GAUGE, HR_C=HR_C, WX_C=WX_C, RING=RING, STEPS_BAR=STEPS_BAR, GEARS=GEARS, HANDS=HANDS)

HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reactor watch face preview</title>
<style>
@font-face{font-family:Orb;src:url(data:font/ttf;base64,__ORB__)}
@font-face{font-family:Int;src:url(data:font/ttf;base64,__INT__)}@font-face{font-family:Int5;src:url(data:font/ttf;base64,__INT5__)}
:root{color-scheme:dark}
body{margin:0;min-height:100vh;background:#070a09;color:#d8e2df;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center;gap:18px;padding:28px 12px;box-sizing:border-box}
h1{font-family:Orb;font-weight:normal;letter-spacing:.2em;color:#3dff6e;margin:0;font-size:24px}
p.sub{margin:0;color:#8d9a97;font-size:14px;text-align:center;max-width:540px;line-height:1.45}
.watch{width:min(450px,88vw);aspect-ratio:1;position:relative;border-radius:50%;box-shadow:0 0 0 10px #1b1f1e,0 0 0 13px #343a39,0 20px 60px #000c}
.face{position:absolute;left:0;top:0;width:450px;height:450px;transform-origin:0 0;border-radius:50%;overflow:hidden;background:#000}
.face>*{position:absolute}
.t{text-align:center;white-space:nowrap;line-height:1;display:flex;align-items:center;justify-content:center}
.amb .live{display:none} .face:not(.amb) .aod{display:none}
.slot{width:70px;height:34px}
.slot svg{position:absolute;left:27px;top:0}
.slot div{position:absolute;left:0;right:0;top:15px;font:19px Int;color:#f4f7f6;text-align:center;line-height:1}
.glow{text-shadow:0 0 7px #3dff6ecc}
.face .t:not(.glow){text-shadow:1px 2px 3px #000e}
.controls{display:flex;flex-wrap:wrap;gap:12px;justify-content:center;max-width:560px}
button{font:14px system-ui;background:#121816;color:#d8e2df;border:1px solid #2d6b4a;border-radius:8px;padding:9px 14px;cursor:pointer;min-height:40px}
button[aria-pressed=true]{background:#35f28a;color:#04110a}
label{font-size:13px;color:#8d9a97;display:flex;align-items:center;gap:6px}
select{background:#121816;color:#d8e2df;border:1px solid #2d6b4a;border-radius:6px;padding:6px}
</style></head><body>
<h1>REACTOR</h1>
<p class="sub">Animated preview for the OnePlus Watch 3 (Wear OS 5, Watch Face Format 2). The gears turn, the bezel fills with the seconds, the second hand sweeps and the heart beats at your pulse. The numbers below are sample values; on the watch they come from its sensors and the weather service.</p>
<div class="watch" id="watch"><div class="face" id="face"></div></div>
<div class="controls">
  <button id="aod" aria-pressed="false">Always-on mode</button>
  <label>Heart <input id="inHr" type="range" min="0" max="180" value="72"></label>
  <label>Battery <input id="inBatt" type="range" min="1" max="100" value="82"></label>
  <label>Steps <input id="inSteps" type="range" min="0" max="12000" value="6482"></label>
  <label>Weather <select id="inWx"><option value="wx_pc_day">Partly cloudy</option><option value="wx_sun">Sunny</option><option value="wx_moon">Clear night</option><option value="wx_cloud">Cloudy</option><option value="wx_rain">Rain</option><option value="wx_storm">Storm</option><option value="wx_snow">Snow</option><option value="wx_fog">Fog</option><option value="wx_wind">Windy</option></select></label>
</div>
<script>
const IMG=__IMG__, G=__GEO__;
const face=document.getElementById('face'),watch=document.getElementById('watch');
const NS='http://www.w3.org/2000/svg';
function el(tag,css,cls,html){const e=document.createElement(tag);if(css)e.style.cssText=css;if(cls)e.className=cls;if(html!=null)e.innerHTML=html;face.appendChild(e);return e}
function img(n,x,y,w,h,cls){const e=el('img',`left:${x}px;top:${y}px;width:${w}px;height:${h}px`,cls);e.src=IMG[n];return e}
function txt(x,y,w,h,font,color,align,cls){return el('div',`left:${x}px;top:${y}px;width:${w}px;height:${h}px;font:${font};color:${color};justify-content:${align||'center'}`,'t '+(cls||''))}
const gears={};
img('bg',0,0,450,450,'live');
for(const [n,[c,r]] of Object.entries(G.GEARS)){const s=2*r+8;gears[n]=img(n,c[0]-s/2,c[1]-s/2,s,s,'live')}
const svg=document.createElementNS(NS,'svg');svg.setAttribute('width',450);svg.setAttribute('height',450);svg.style.cssText='position:absolute;left:0;top:0';svg.classList.add('live');face.appendChild(svg);
function arcPath(cx,cy,r,a0,a1){if(a1-a0<0.01)return'';a1=Math.min(a1,a0+359.99);const p=a=>[cx+r*Math.sin(a*Math.PI/180),cy-r*Math.cos(a*Math.PI/180)];const[x0,y0]=p(a0),[x1,y1]=p(a1);return`M${x0} ${y0}A${r} ${r} 0 ${a1-a0>180?1:0} 1 ${x1} ${y1}`}
function mk(color,w){const p=document.createElementNS(NS,'path');p.setAttribute('fill','none');p.setAttribute('stroke',color);p.setAttribute('stroke-width',w);svg.appendChild(p);return p}
const GR='#3DFF6E', bez=mk('#18A246',G.BEZEL[1]-G.BEZEL[0]+2), bat=mk(GR,G.GAUGE[3]-G.GAUGE[2]+3);
const rm=(G.RING[0]+G.RING[1])/2, rt=G.RING[1]-G.RING[0]+3, hrA=mk('#FF2E3C',rt), wxA=mk(GR,rt);
const sb=document.createElementNS(NS,'rect');sb.setAttribute('x',G.STEPS_BAR[0]);sb.setAttribute('y',G.STEPS_BAR[1]);sb.setAttribute('height',G.STEPS_BAR[3]);sb.setAttribute('fill',GR);svg.appendChild(sb);
img('plate',0,0,450,450,'live'); img('bg_aod',0,0,450,450,'aod');
const [gx,gy]=[G.GAUGE[0],G.GAUGE[1]];
img('ic_battery',gx-16,gy-42,32,17,'live');
const battV=txt(gx-62,gy-26,68,36,'29px Int','#F4F7F6','flex-end','live'); txt(gx+6,gy-26,32,36,'29px Int','#F4F7F6','flex-start','live').textContent='%';
const [hx,hy]=G.HR_C; const heart=img('ic_heart',hx-15,hy-35,30,28,'live');
const hrV=txt(hx-36,hy-16,72,38,'34px Int','#F4F7F6','','live'); txt(hx-30,hy+19,60,16,'14px Int5','#F4F7F6','','live').textContent='BPM';
const [wx,wy]=G.WX_C; const wxI=img('wx_pc_day',wx-20,wy-41,40,40,'live');
const wxT=txt(wx-42,wy-1,84,36,'30px Int','#F4F7F6','','live');
img('ic_steps',171,360,22,22,'live'); const stepsV=txt(193,357,92,29,'24px Int','#F4F7F6','','live');
const hm=txt(125,278,160,50,'42px Orb','#E2FFE8','flex-end','glow'), sec=txt(287,292,44,30,'23px Orb','#3DFF6E','flex-start','live glow');
const wd=txt(137,326,68,23,'18px Int','#F4F7F6','flex-end'), dd=txt(205,324,42,26,'21px Orb','#3DFF6E','','glow'), mo=txt(247,326,68,23,'18px Int','#F4F7F6','flex-start');
const sun=c=>`<svg width="15" height="15" viewBox="0 0 24 24"><path d="M2 19h20M6 19a6 6 0 0 1 12 0M12 5v3M4.5 10.5l2 1.5M19.5 10.5l-2 1.5" stroke="${c}" stroke-width="2.4" fill="none" stroke-linecap="round"/></svg>`;
el('div',`left:${G.SUN_PILLS[0][0]+3}px;top:${G.SUN_PILLS[0][1]+2}px`,'slot live',sun('#FFC72C')+'<div>07:05</div>'); el('div',`left:${G.SUN_PILLS[1][0]+3}px;top:${G.SUN_PILLS[1][1]+2}px`,'slot live',sun('#FF9A1F')+'<div>16:23</div>');
function hand(n,cls){const [w,h,py]=G.HANDS[n];const e=img(n,G.PIVOT[0]-w/2,G.PIVOT[1]-py,w,h,cls);e.style.transformOrigin=`50% ${py/h*100}%`;return e}
const hh=hand('hand_hour'),mh=hand('hand_minute'),sh=hand('hand_second','live'); img('cap',G.PIVOT[0]-13,G.PIVOT[1]-13,26,26,'live');
function fit(){face.style.transform='scale('+watch.clientWidth/450+')'} addEventListener('resize',fit);fit();
let amb=false,fixed=null,t0=performance.now();
const pad=n=>String(n).padStart(2,'0');
function frame(now){
  const d=fixed?new Date(fixed.getTime()+(fixed.running?now-t0:0)):new Date();
  const s=d.getSeconds()+d.getMilliseconds()/1000, m=d.getMinutes()+s/60, h=d.getHours()%12+m/60, T=d.getMinutes()*60+s;
  hh.style.transform=`rotate(${h*30}deg)`; mh.style.transform=`rotate(${m*6}deg)`; sh.style.transform=`rotate(${s*6}deg)`;
  gears.gear_ring.style.transform=`rotate(${T*3}deg)`; gears.gear_hub.style.transform=`rotate(${-T*12}deg)`; gears.gear_left.style.transform=`rotate(${T*9}deg)`; gears.gear_right.style.transform=`rotate(${-T*9}deg)`;
  bez.setAttribute('d',arcPath(225,225,(G.BEZEL[0]+G.BEZEL[1])/2,0,s*6));
  const hr=+inHr.value, bpm=Math.min(Math.max(hr,40),180), pulse=hr>0?1+0.2*Math.min(Math.max(1-((s*bpm/60)%1)*5,0),1):1;
  heart.style.transform=`scale(${pulse})`; heart.style.opacity=hr>0?1:.55;
  hm.textContent=pad(d.getHours())+':'+pad(d.getMinutes()); sec.textContent=pad(d.getSeconds());
  wd.textContent=d.toLocaleDateString('en-US',{weekday:'short'}).toUpperCase(); dd.textContent=pad(d.getDate()); mo.textContent=d.toLocaleDateString('en-US',{month:'short'}).toUpperCase();
  if(!fixed||fixed.running)requestAnimationFrame(frame);
}
function data(){
  const b=+inBatt.value,hr=+inHr.value,st=+inSteps.value;
  battV.textContent=b; bat.setAttribute('stroke',b<=20?'#FF3B4E':'#35F28A');
  bat.setAttribute('d',arcPath(G.GAUGE[0],G.GAUGE[1],(G.GAUGE[2]+G.GAUGE[3])/2,G.GAUGE[4],G.GAUGE[4]+(G.GAUGE[5]-G.GAUGE[4])*b/100));
  hrV.textContent=hr>0?hr:'--'; hrA.setAttribute('d',arcPath(hx,hy,rm,0,360*Math.min(Math.max((hr-40)/140,0),1)));
  wxI.src=IMG[inWx.value]; wxT.textContent='42°F'; wxA.setAttribute('d',arcPath(wx,wy,rm,0,3.6*30));
  stepsV.textContent=st; sb.setAttribute('width',(G.STEPS_BAR[2]+4)*Math.min(st/10000,1));
}
function setAmb(v){amb=v;face.classList.toggle('amb',v);aod.setAttribute('aria-pressed',v);
  hh.src=IMG[v?'hand_hour_aod':'hand_hour'];mh.src=IMG[v?'hand_minute_aod':'hand_minute'];
  hm.style.color=v?'#B8C2C0':'#E2FFE8';for(const e of [wd,mo])e.style.color=v?'#B8C2C0':'#F4F7F6'; dd.style.color=v?'#2E9E63':'#3DFF6E';for(const e of [hm,dd])e.classList.toggle('glow',!v);}
aod.onclick=()=>setAmb(!amb);
[inHr,inBatt,inSteps,inWx].forEach(e=>e.oninput=data);
data();requestAnimationFrame(frame);
window.freeze=(iso,running)=>{fixed=new Date(iso);fixed.running=!!running;t0=performance.now();requestAnimationFrame(frame)};
</script></body></html>"""

def build():
    html = (HTML.replace("__ORB__", FONTS["orbitron_500"]).replace("__INT5__", FONTS["inter_500"]).replace("__INT__", FONTS["inter_600"])
            .replace("__IMG__", json.dumps(IMG)).replace("__GEO__", json.dumps(GEO)))
    os.makedirs(WORK, exist_ok=True)
    out = f"{WORK}/preview.html"
    open(out, "w").write(html)
    return out

if __name__ == "__main__":
    page = build()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROMIUM)
        pg = b.new_page(viewport={"width": 640, "height": 820}, device_scale_factor=1)
        pg.goto("file://" + page)
        pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
        pg.evaluate("freeze('2026-12-06T10:08:36.4')"); pg.wait_for_timeout(300)
        pg.evaluate("document.getElementById('watch').style.cssText='width:450px;box-shadow:none';fit()"); pg.wait_for_timeout(200)
        pg.locator("#face").screenshot(path=f"{RES}/drawable-nodpi/preview.png", omit_background=True)
        pg.evaluate("document.getElementById('watch').style.cssText='';fit()"); pg.wait_for_timeout(100)
        pg.screenshot(path=f"{WORK}/shot_page.png")
        pg.click("#aod"); pg.wait_for_timeout(200)
        pg.locator("#watch").screenshot(path=f"{WORK}/shot_aod.png")
        b.close()
    print("preview done:", page)
