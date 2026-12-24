/* The live Stage, drawn flat: Light. For a machine with no graphics card, a small machine's own screen, and
   a person who asked for less. The same parts in the same places as space.js, from layout.js, with every
   fact, as soft lines in one SVG. Nothing here moves by itself; it is drawn again only when the scene or
   the view changes.

   `make(L, svg)` hands back what space.js does: {set, see, draw, resize, stop}. No markup from a string:
   what a mission is called is somebody's words. */
const NS='http://www.w3.org/2000/svg';
export function make(L,svg){
  const G=L.G,uid='lv'+Math.random().toString(36).slice(2,8);let W=2,H=2,sc=null,lay=null,focus=null,drawn='';
  const el=(t,a,x)=>{const e=document.createElementNS(NS,t);for(const k in a)if(a[k]!=null){if(k==='opacity')e.style.setProperty('opacity',a[k],'important');else e.setAttribute(k,a[k])}if(x!=null)e.textContent=x;return e};
  const DASH={measured:null,told:null,estimated:'7 5',guessed:'1.5 4.5',unknown:'1.5 4.5'},sure=p=>(p.facts[0]||{}).sure||'unknown';
  const n1=x=>Math.round(x*10)/10,num=v=>v==null?'':(Math.round(v*100)/100).toLocaleString();
  function draw(c){
    const key=[c.yaw,c.pitch,c.dist,c.x,c.y,c.z].map(x=>x.toFixed(3)).join()+W+H+focus+(sc&&sc.at);if(key===drawn||!lay)return false;drawn=key;
    const P=p=>L.project(c,W,H,p),far=p=>P(p)[2],defs=el('defs',{}),all=[],add=(z,...e)=>e.forEach(x=>x&&all.push([z,x])),see=it=>!focus||focus===it.id?1:it.kind==='core'?.6:.3;
    const curve=(ps,shut)=>{const q=ps.map(P).filter(p=>p[2]>.2);if(q.length<2)return '';let d=`M${n1(q[0][0])} ${n1(q[0][1])}`;for(let i=1;i<q.length-1;i++)d+=`Q${n1(q[i][0])} ${n1(q[i][1])} ${n1((q[i][0]+q[i+1][0])/2)} ${n1((q[i][1]+q[i+1][1])/2)}`;d+=`L${n1(q[q.length-1][0])} ${n1(q[q.length-1][1])}`;return d+(shut?'Z':'')};
    const line=(ps,color,w,dash,op,fill,shut)=>el('path',{d:curve(ps,shut),fill:fill||'none',stroke:color,'stroke-width':w,'stroke-dasharray':dash,'stroke-linecap':'round','stroke-linejoin':'round',opacity:op});
    const seg=(a,b,color,w,dash,op)=>el('line',{x1:n1(a[0]),y1:n1(a[1]),x2:n1(b[0]),y2:n1(b[1]),stroke:color,'stroke-width':w,'stroke-dasharray':dash,opacity:op,'stroke-linecap':'round'});
    const put=(p,t,color,size,dy)=>{const q=P(p);return q[2]>.2?el('text',{x:n1(q[0]),y:n1(q[1]+(dy||0)),fill:color,'font-size':size,'font-weight':600,'text-anchor':'middle','dominant-baseline':'central'},t):null};
    const px=p=>H/2/Math.tan(L.FOV*Math.PI/360)/Math.max(.2,far(p));                    // one unit, in pixels, at that point
    const light=(k,color,a,b)=>{const id=uid+k;if(!defs.querySelector('#'+id)){const g=el('radialGradient',b?{id,cx:'38%',cy:'30%',r:'78%'}:{id});g.append(el('stop',{offset:0,'stop-color':color,'stop-opacity':a}),el('stop',{offset:1,'stop-color':color,'stop-opacity':b}));defs.append(g)}return `url(#${id})`};
    const bend=(q,to,k,w,dash,op)=>{const x=(q[0]+to[0])/2,y=(q[1]+to[1])/2+Math.hypot(q[0]-to[0],q[1]-to[1])*.16;return el('path',{d:`M${n1(q[0])} ${n1(q[1])}Q${n1(x)} ${n1(y)} ${n1(to[0])} ${n1(to[1])}`,fill:'none',stroke:k,'stroke-width':w,'stroke-dasharray':dash,opacity:op,'stroke-linecap':'round'})};
    const d=lay.dial,small=W<600?10:12,day=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'});
    // still water, the river, the pace it should keep and the star it is going to
    const wt=P([0,G.water,0]);add(1e6,el('ellipse',{cx:n1(wt[0]),cy:n1(wt[1]),rx:n1(px([0,G.water,0])*6.4*(lay.tall?.74:1)),ry:n1(px([0,G.water,0])*6.4*Math.sin(c.pitch)),fill:light('w','#4a52c8',.20,.02)}));
    const past=lay.river.filter(x=>x.past),fut=lay.river.filter(x=>x.deg<=G.today+.01),off=(rows,k)=>rows.map((x,i)=>{const u=i/(rows.length-1),a=Math.sin(u*Math.PI)*.20;return [x.p[0]*(1+.02*k*a),x.p[1]+a*Math.sin(u*7+k*1.7),x.p[2]*(1+.02*k*a)]});
    if(lay.band.length>1)add(8e5,line([...lay.band.map(b=>b.lo),...lay.band.map(b=>b.hi).reverse()],'none',0,null,.10,L.HUE.estimated,true),line(lay.band.map(b=>b.lo),L.HUE.estimated,1.2,DASH.estimated,.75),line(lay.band.map(b=>b.hi),L.HUE.estimated,1.2,DASH.estimated,.75));
    for(const k of [-2,-1,1,2])add(7e5,line(off(past,k),k%2?'#7d78ff':'#e58fc4',1,null,.45));
    add(7e5,line(fut.map(x=>x.p),'#a9c9ee',1.6,DASH.estimated,.7));add(6e5,line(past.map(x=>x.p),L.HUE.measured,2.8));
    const st=P(lay.star);add(5e5,el('circle',{cx:n1(st[0]),cy:n1(st[1]),r:n1(px(lay.star)*.55),fill:light('s','#ffd79a',.75,0)}),el('circle',{cx:n1(st[0]),cy:n1(st[1]),r:3.4,fill:'#fff3da'}));
    if(d.end)add(1,put(lay.star,day(d.end-1),'#ffe2b4',small+1,-px(lay.star)*.5));
    if(d.start)add(1,put(past[0].p,day(d.start),'#b9c3ea',small,px(past[0].p)*.4),put(lay.line[lay.line.length-1].p,'Today','#fff1d6',small+1,px(lay.line[lay.line.length-1].p)*.42));
    lay.weeks.forEach(w=>{const q=P(w.p);add(6e5,el('circle',{cx:n1(q[0]),cy:n1(q[1]),r:1.2,fill:w.past?'#d9cfff':'#7f8bb0'}))});
    lay.line.forEach((x,i)=>{if(!x.now&&(!i||x.n===lay.line[i-1].n))return;const q=P(x.p);add(5e5,el('circle',{cx:n1(q[0]),cy:n1(q[1]),r:x.now?5:3,fill:'#fff8ea'}))});
    for(const it of lay.items){
      const p=it.part,k=L.tint(p),z=far(it.pos),q=P(it.pos),u=px(it.pos),g=el('g',{opacity:see(it)});if(q[2]<.2)continue;
      const circle=(r,a)=>el('circle',{cx:n1(q[0]),cy:n1(q[1]),r:n1(r),fill:'none',...a});
      // a part of a ring; angles run clockwise from the top
      const arc=(r,a,b,x)=>{if(b-a>6.27)return circle(r,x);const s=[q[0]+Math.sin(a)*r,q[1]-Math.cos(a)*r],e=[q[0]+Math.sin(b)*r,q[1]-Math.cos(b)*r];return el('path',{d:`M${n1(s[0])} ${n1(s[1])}A${n1(r)} ${n1(r)} 0 ${b-a>Math.PI?1:0} 1 ${n1(e[0])} ${n1(e[1])}`,fill:'none','stroke-linecap':'round',...x})};
      if(it.kind==='core'){
        const r=G.core*u,f=d.frac,id=uid+'c',half=(R,y)=>Math.sqrt(Math.max(0,R*R-y*y));
        g.append(circle(r*1.5,{fill:light('h','#5b4bff',.30,0)}),circle(r,{fill:'#0f1330','fill-opacity':.82,stroke:'#a79bff','stroke-width':1.8}));
        if(f!=null){const cp=el('clipPath',{id});cp.append(circle(r-3,{fill:'#fff'}));defs.append(cp);const y=q[1]+r-2*r*L.clamp(f,.015,1),h=half(r-3,q[1]-y),lg=el('linearGradient',{id:uid+'l',x1:0,y1:0,x2:0,y2:1});lg.append(el('stop',{offset:0,'stop-color':'#d57ae0'}),el('stop',{offset:.35,'stop-color':'#7a52ee'}),el('stop',{offset:1,'stop-color':'#2a35b8'}));defs.append(lg);
          g.append(el('rect',{x:n1(q[0]-r),y:n1(y),width:n1(2*r),height:n1(q[1]+r-y),fill:`url(#${uid}l)`,'clip-path':`url(#${id})`}),el('ellipse',{cx:n1(q[0]),cy:n1(y),rx:n1(h),ry:n1(h*Math.max(.05,Math.sin(c.pitch))),fill:'#e6b4f4','fill-opacity':.5,stroke:'#f6dcff','stroke-width':1.6}));
          const sh=n=>L.clamp((n-d.from)/((d.to-d.from)||1),0,1);
          for(const n of [d.low,d.high])if(n!=null){const yy=q[1]+r-2*r*sh(n),e=half(r,q[1]-yy)+4;g.append(el('ellipse',{cx:n1(q[0]),cy:n1(yy),rx:n1(e),ry:n1(e*Math.max(.05,Math.sin(c.pitch))),fill:'none',stroke:L.HUE.estimated,'stroke-width':1.5,'stroke-dasharray':DASH.estimated}))}
          for(let i=0;i<=20;i++){const y=-1+i/10,a=Math.asin(L.clamp(y*G.core/(G.core+.16),-1,1)),R=(G.core+.16)*u;g.append(el('circle',{cx:n1(q[0]+Math.cos(a)*R),cy:n1(q[1]-Math.sin(a)*R),r:i%5?.9:2,fill:'#f3dcae'}));if(i%20===0)g.append(el('text',{x:n1(q[0]+Math.cos(a)*R+10),y:n1(q[1]-Math.sin(a)*R),fill:'#f3dcae','font-size':small+2,'font-weight':600,'dominant-baseline':'central'},num(i?d.to:d.from)))}}
        g.append(el('path',{d:`M${n1(q[0]-r*.62)} ${n1(q[1]-r*.5)}Q${n1(q[0]-r*.35)} ${n1(q[1]-r*.86)} ${n1(q[0]+r*.1)} ${n1(q[1]-r*.84)}`,fill:'none',stroke:'#fff','stroke-width':n1(r*.035),opacity:.55,'stroke-linecap':'round'}));
      }else if(it.kind==='drop'||it.kind==='next'){
        const r=G.step*it.scale*u,f=P(it.foot),lo=p.low==null?p.high:p.low,hi=p.high==null?p.low:p.high,vs=[lo,hi,p.actual].filter(v=>v!=null);
        g.append(bend([q[0],q[1]+r],f,k,1.3,it.kind==='next'?DASH.estimated:null,.6),circle(r,{fill:light(k.slice(1)+(it.kind==='next'?'n':'d'),k,it.kind==='next'?.10:.62,it.kind==='next'?.04:.24),stroke:k,'stroke-width':1.6,'stroke-dasharray':it.kind==='next'?DASH.estimated:null}));
        const t=it.kind==='next'?'Next':p.actual!=null?num(p.actual):{doing:'\u2026',held:'\u2016',failed:'\u2715',cut:'\u2715',skipped:'\u2715',judging:'\u25d4'}[p.state]||'\u2713';
        g.append(el('text',{x:n1(q[0]),y:n1(q[1]),fill:it.kind==='next'?k:'#fffaf0','font-size':n1(r*(t.length>2?.52:.92)),'font-weight':700,'text-anchor':'middle','dominant-baseline':'central'},t));
        if(vs.length){const R=r*1.26,mx=Math.max(...vs,1)*1.18,mn=Math.min(0,...vs),a=v=>-2.5+5*(v-mn)/(mx-mn);g.append(arc(R,-2.5,2.5,{stroke:'#cfd6ea','stroke-width':1,opacity:.45}));
          if(lo!=null)g.append(arc(R,Math.min(a(lo),a(hi)-.12),a(hi),{stroke:L.HUE.guessed,'stroke-width':3,'stroke-dasharray':DASH.guessed}));
          if(p.actual!=null)g.append(el('circle',{cx:n1(q[0]+Math.sin(a(p.actual))*R),cy:n1(q[1]-Math.cos(a(p.actual))*R),r:n1(Math.max(3,r*.1)),fill:k,stroke:'#0b1020','stroke-width':1}))}
      }else if(it.kind==='seed'){
        const n=(p.facts[0]||{}).n,s=n==null?.5:n/100,r=(.25+.13*s)*u,off=p.state==='wrong',to=P([it.pos[0]*.38,G.coreY+(it.pos[1]-G.coreY)*.38,it.pos[2]*.38]);
        g.append(bend(q,to,k,1.3,DASH[sure(p)],off?.25:.6),circle(r*2.1,{fill:off?'none':light(k.slice(1)+'g',k,.16+.42*s,0)}),el('ellipse',{cx:n1(q[0]),cy:n1(q[1]),rx:n1(r*.86),ry:n1(r*1.1),fill:off?'#2b3040':light(k.slice(1)+'b',k,.8,.3),stroke:k,'stroke-width':1.3}),circle(r+.17*u,{stroke:k,'stroke-width':1,opacity:.35}));
        if(off)g.append(seg([q[0]-r*1.1,q[1]+r*1.1],[q[0]+r*1.1,q[1]-r*1.1],L.HUE.bad,2));else g.append(circle(r*(.18+.2*s),{fill:'#fff6e8'}),arc(r+.17*u,0,Math.max(.06,s*6.283),{stroke:k,'stroke-width':2.8,'stroke-dasharray':DASH[sure(p)]}));
        if(p.alert)g.append(circle(r+.27*u,{stroke:L.HUE.you,'stroke-width':1.6,'stroke-dasharray':DASH.estimated}));
      }else if(it.kind==='spark'){const r=Math.max(3,.07*u);if(p.state==='done')g.append(circle(r*3.4,{fill:light(k.slice(1)+'g',k,.55,0)}),circle(r,{fill:'#f2fbff'}));else g.append(circle(r,{stroke:k,'stroke-width':1.4,'stroke-dasharray':p.state==='doing'?'4 3':DASH.unknown}))}
      else if(it.kind==='hollow')g.append(circle(.38*u,{fill:light('o',L.HUE.unknown,.10,.02),stroke:k,'stroke-width':1.6,'stroke-dasharray':DASH.unknown}));
      else if(it.kind==='ask'){const r=.27*u;g.append(seg([q[0],q[1]-r],[q[0],q[1]-3*u],k,5,null,.22),circle(r*3,{fill:light('a',k,.75,0)}),el('ellipse',{cx:n1(q[0]),cy:n1(q[1]),rx:n1(r*.55),ry:n1(r*.8),fill:'#fff1cf'}),circle(.46*u,{stroke:k,'stroke-width':2}))}
      else if(it.kind==='gauge'){const fx=p.facts[0]||{},s=L.clamp((fx.n||0)/(fx.of||1),0,1),run=(a,b)=>{const o=[],n=Math.max(3,Math.ceil(Math.abs(a-b)/5));for(let i=0;i<=n;i++)o.push(L.at(L.lerp(a,b,i/n),it.ring*(lay.tall?.82:1),G.water));return o};g.append(line(run(150,32),'#7f8bb0',1.4,null,.6),line(run(150,150-Math.max(2.4,118*s)),p.alert?L.HUE.you:L.HUE.measured,3.4))}
      add(it.kind==='gauge'?6e5:z,g);
    }
    svg.replaceChildren(defs,...all.sort((a,b)=>b[0]-a[0]).map(x=>x[1]));return false;
  }
  return {level:'light',name:'',soft:false,set(s,l){sc=s;lay=l;drawn=''},see(id){focus=id;drawn=''},resize(w,h){W=w;H=h;svg.setAttribute('viewBox',`0 0 ${w} ${h}`);drawn=''},draw,skip(){},bench:()=>0,info:()=>({}),stop(){svg.replaceChildren()}};
}
