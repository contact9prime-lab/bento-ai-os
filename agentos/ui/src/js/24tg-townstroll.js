/* ================= Off duty in the Town =================
   Asked for as "show in regular that agents are roaming around next to their house in idle mode".
   An agent with nothing to do comes out of its own house (one in its department's district) and
   strolls close by: a few steps, a stop, a look round. The moment anything happens to it (work, a
   word, a visit, a walk to a colleague) it runs home and is at its desk.

   - **Off duty is not work, and never looks like it.** A stroller keeps to its own district, goes
     slowly, wears its name in a pale tag with "off duty", and opens no building. Work still opens
     a room, lights its windows and makes its chimneys smoke.
   - **The office knows nothing of it.** The person's place in the plan (p.x, p.y) stays the desk,
     so hand-overs, papers and visits are decided as ever; only where it is DRAWN changes (p.off).
   - A room you look into has its people at their desks. Nobody strolls with reduced motion: they
     stand by their door. No strollers in the 3D or the flat office, where people sit. */
var STROLL={max:22,speed:.34,run:2.6,wait:7000};
function islHomes(){
  // each room's houses, with the spot in front of the door
  const by={};(ISL.houses||[]).forEach(h=>{(by[h.room]=by[h.room]||[]).push(h)});return by;
}
function strollFree(x,z){
  const w=ISL.walk;return !!w&&w.dist(x,z)<-.32&&w.offRail(x,z,.3)&&!w.solid.some(o=>o.rect?Math.abs(x-o.rect.cx)<o.rect.hx+.18&&Math.abs(z-o.rect.cz)<o.rect.hz+.18:Math.hypot(x-o.x,z-o.z)<o.r+.12)
    &&!(typeof TG==='object'&&TG.build&&TG.build.items.some(i=>!tgType(i.t).flat&&tgIn(i,x,z,.12)));
}
function strollClear(a,b){const l=Math.hypot(b.x-a.x,b.z-a.z),n=Math.ceil(l/.14);for(let k=1;k<=n;k++)if(!strollFree(a.x+(b.x-a.x)*k/n,a.z+(b.z-a.z)*k/n))return false;return true}
/* Can you see somebody standing here? Buildings are about a unit high, and the camera looks down
   at a slant, so whoever is behind one is a name with nobody under it. */
function strollSeen(x,z){
  const d=of3Basis().d,k=Math.hypot(d.x,d.z),tall=1.15,n=Math.ceil(tall/d.y*k/.12);
  for(let i=1;i<=n;i++){const t=i*.12/k,y=.18+d.y*t,px=x+d.x*t,pz=z+d.z*t;
    if(ISL.walk.solid.some(o=>o.rect?y<1.15&&Math.abs(px-o.rect.cx)<o.rect.hx&&Math.abs(pz-o.rect.cz)<o.rect.hz:y<1.05&&Math.hypot(px-o.x,pz-o.z)<o.r))return false}
  return true;
}
/* Where somebody comes out: at the door, or the nearest spot to it that you can see. */
function strollDoor(h){
  if(h.at!==undefined)return h.at;h.at=null;
  for(let i=0;i<150&&!h.at;i++){const a=i*2.4,r=i*.017,x=h.x+Math.cos(a)*r,z=h.z+Math.sin(a)*r;if(strollFree(x,z)&&strollSeen(x,z))h.at={x,z,yaw:h.yaw}}
  return h.at;
}
/* Has this person anything on? Then it belongs at its desk. */
function strollIdle(p,now){
  if(p.busy||p.say||p.hop||p.hand||p.visit||p.stuck||p.mode!=='seat')return false;
  if(p.room&&(OF3.focus===p.room.name||OF3.follow===p.room.name))return false;
  return now-(p.quiet||0)>STROLL.wait;
}
function islStroll(now,dt){
  const O=OFFICE;if(!ISL.houses||!ISL.houses.length)return;
  const homes=ISL.homes||(ISL.homes=islHomes()),nth={};let out=0;
  Object.values(O.people||{}).forEach(p=>{
    const key=p.room&&p.room.kind+':'+p.room.name,hs=homes[key];if(!hs)return;const k=nth[key]=(nth[key]===undefined?-1:nth[key])+1;
    const idle=strollIdle(p,now);if(p.quiet===undefined)p.quiet=now-STROLL.wait+300+k*500+Math.random()*2500;if(p.busy||p.say||p.visit||p.mode!=='seat')p.quiet=now;
    let s=p.off;
    if(!s){if(!idle||out>=STROLL.max)return;const h=strollDoor(hs[k%hs.length])||hs.map(strollDoor).find(Boolean);if(!h)return;
      p.off=s={home:h,x:h.x,z:h.z,yaw:h.yaw,until:now+900+Math.random()*2500,grow:0};}
    out++;s.move=0;
    if(!idle){                       // called in: home at a run, then it is at the desk
      if(!s.back){s.back=now;s.to=null}
      const d=Math.hypot(s.home.x-s.x,s.home.z-s.z),step=Math.max(STROLL.run,d/1.1)*dt;
      if(d<=step||O.static||now-s.back>1600){p.off=null;OF3.dirty=true;return}
      s.yaw=Math.atan2(s.home.x-s.x,s.home.z-s.z);s.x+=(s.home.x-s.x)/d*step;s.z+=(s.home.z-s.z)/d*step;s.move=2;return}
    s.back=0;s.grow=Math.min(1,s.grow+dt*3);if(O.static)return;
    if(s.to){const d=Math.hypot(s.to.x-s.x,s.to.z-s.z),step=STROLL.speed*dt;
      if(d<=step){s.x=s.to.x;s.z=s.to.z;s.to=null;s.until=now+2200+Math.random()*6500;s.look=Math.random()*6.283}
      else{s.yaw=Math.atan2(s.to.x-s.x,s.to.z-s.z);s.x+=(s.to.x-s.x)/d*step;s.z+=(s.to.z-s.z)/d*step;s.move=1}}
    else{
      // somebody else out here within a few steps: turn to them
      const pal=Object.values(O.people).find(q=>q!==p&&q.off&&!q.off.back&&Math.hypot(q.off.x-s.x,q.off.z-s.z)<.75);
      if(pal)s.yaw=Math.atan2(pal.off.x-s.x,pal.off.z-s.z);else if(s.look!==undefined)s.yaw=s.look;
      if(now>s.until){for(let i=0;i<9;i++){const a=Math.random()*6.283,r=.35+Math.random()*1.25,q={x:s.home.x+Math.cos(a)*r,z:s.home.z+Math.sin(a)*r};
        if(strollClear(s,q)&&strollSeen(q.x,q.z)){s.to=q;break}}if(!s.to)s.until=now+1500}}
  });
}
/* Is anybody out walking? The Town's loop draws a little oftener then. */
function islStrolling(){return OF3.island&&Object.values(OFFICE.people||{}).some(p=>p.off&&p.off.move)}
/* Where a person is drawn: their desk, or out by their house. */
function of3AtOf(p){return p.off&&OF3.island?new OF3.T.Vector3(p.off.x,ISL.top,p.off.z):of3W(p.x,p.y,OF3_SLAB)}
/* The pale name under somebody off duty. Looking at the whole Town there is only room for the ones
   that touch nothing: a department's card already says who is in it. Closer, it says why. */
function tgOffTag(p,tags){
  if(p.off.back||(OF3.cw<=640&&!OF3.focus)||(typeof TG==='object'&&TG.on))return;
  const near=OF3.ch/OF3.view.h>125,f=of3Project(of3AtOf(p)),text=p.label.length>14?p.label.slice(0,13)+'…':p.label;
  const w=(near?58:14)+text.length*5.8,y=f.y+4,now=performance.now();
  if(!tags.cards){const u=OF3.ui.getBoundingClientRect();      // read twice a second: the cards move with the view, not with people
    if(!STROLL.cards||now-STROLL.cardsAt>500){STROLL.cardsAt=now;STROLL.cards=[...OF3.ui.querySelectorAll('.of3-card,.of3-brain,.of3-files')].map(e=>{const r=e.getBoundingClientRect();return {l:r.left-u.left,r:r.right-u.left,t:r.top-u.top,b:r.bottom-u.top}})}
    tags.cards=STROLL.cards}
  const off=OF3.off||{x:0,y:0,sx:1,sy:1},X=off.x+f.x*(off.sx||1),Y=off.y+y*(off.sy||1);
  if(tags.some(q=>Math.abs(q.x-f.x)<(q.w+w)/2+3&&Math.abs(q.y-y)<17)||tags.cards.some(c=>X+w/2>c.l-2&&X-w/2<c.r+2&&Y+17>c.t&&Y<c.b+2))return;
  const e=of3Door(of3El('tag:'+p.key,'of3-tag off',esc(text)+(near?'<i>off duty</i>':'')),p.label+', off duty',()=>of3PersonOpen(OFFICE.people[p.key]||p));
  tags.push({x:f.x,y,w});of3Place(e,f.x,y,0,0,'t');
}
