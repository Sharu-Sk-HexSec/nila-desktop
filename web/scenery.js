'use strict';
(() => {
  const canvas = document.getElementById('landscape'), ctx=canvas.getContext('2d');
  function paint(){
    let seed=818;
    const rand=()=>((seed=(seed*1664525+1013904223)>>>0)/4294967296);
    const w=innerWidth,h=innerHeight,scale=Math.min(devicePixelRatio||1,2);
    const home=!document.getElementById('welcome').hidden;
    canvas.width=w*scale;canvas.height=h*scale;
    ctx.scale(scale,scale);ctx.fillStyle='#F3EADB';ctx.fillRect(0,0,w,h);
    const glow=(x,y,r,tint)=>{
      const g=ctx.createRadialGradient(x,y,0,x,y,r);
      g.addColorStop(0,tint);g.addColorStop(1,tint.slice(0,7)+'00');
      ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
    };
    glow(.08*w,.68*h,w*.5,'#9eaf8940');glow(.86*w,.08*h,w*.45,'#fffdf5da');
    glow(.83*w,.88*h,w*.44,'#ff7f5033');
    const x=w*(w>900?.27:.22),y=h*(w>900?.43:.47),r=Math.min(w*.099,h*.163);
    if(home){
      glow(x,y,3.1*r,'#ff915d91');
      for(const k of [1.33,1.71,2.09]){
        ctx.beginPath();ctx.arc(x,y,k*r,0,2*Math.PI);ctx.strokeStyle='#fff8eec2';ctx.lineWidth=1;ctx.stroke();
      }
      const disc=ctx.createLinearGradient(0,y-r,0,y+r);
      disc.addColorStop(0,'#FF7F50');disc.addColorStop(1,'#ffb988');
      ctx.fillStyle=disc;ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fill();
      ctx.strokeStyle='#2D493B';ctx.lineCap='round';ctx.lineWidth=2.3;
      for(const [a,b,s] of [[-.182,-.06,10],[-.148,-.09,7],[-.117,-.055,6],[.132,-.16,11],[.173,-.127,8],[.195,-.193,6]]){
        const u=x+a*w,v=y+b*h;
        ctx.beginPath();ctx.moveTo(u-s,v-s*.4);ctx.quadraticCurveTo(u-s*.2,v,u,v+s*.3);ctx.quadraticCurveTo(u+s*.4,v-s*.6,u+s,v-s*.8);ctx.stroke();
      }
    }
    ctx.save();ctx.scale(w/1240,h/780);
    if(!home){ctx.translate(0,225);ctx.globalAlpha=.17}
    function mountains(col,points,rough,shade){
      ctx.beginPath();ctx.moveTo(-4,points[0][1]);
      for(let i=1;i<points.length;i++){
        const [x1,y1]=points[i-1],[x2,y2]=points[i];
        const count=Math.ceil(Math.abs(x2-x1)/2);
        for(let j=0;j<count;j++){
          const t=j/count,px=x1+t*(x2-x1),py=y1+(y2-y1)*(1-Math.cos(Math.PI*t))/2;
          ctx.lineTo(px,py+rough*(Math.sin(px/11)+Math.sin(px/27)+(rand()-.5)*1.7));
        }
      }
      ctx.lineTo(1243,points.at(-1)[1]);ctx.lineTo(1243,790);ctx.lineTo(-4,790);ctx.closePath();
      const g=ctx.createLinearGradient(0,Math.min(...points.map(p=>p[1])),0,575);
      g.addColorStop(0,col);g.addColorStop(1,'#d9d2b7');ctx.fillStyle=shade?g:col;ctx.fill();
    }
    mountains('#a6b097',[[0,337],[140,359],[247,433],[355,417],[450,399],[673,317],[820,412],[1060,357],[1240,320]],4,true);
    mountains('#8b9e84',[[0,385],[120,425],[210,421],[278,467],[441,460],[570,385],[645,413],[788,392],[985,478],[1240,351]],3.6,true);
    mountains('#627e6e',[[0,387],[128,442],[245,506],[380,522],[517,475],[590,480],[770,424],[940,482],[1065,438],[1240,432]],3.2,true);
    mountains('#445f51',[[0,452],[108,500],[202,540],[330,555],[490,533],[695,466],[875,503],[960,560],[1150,541],[1240,471]],2.3,true);
    if(home){
      const lake=ctx.createLinearGradient(0,556,0,780);lake.addColorStop(0,'#f5dfc1');lake.addColorStop(1,'#93ae96');
      ctx.fillStyle=lake;ctx.fillRect(0,556,1240,224);
      for(let i=0;i<246;i++){
        ctx.fillStyle=i>190?'#ff986e88':'#fff4d887';
        ctx.fillRect(i>190?251+155*rand():1240*rand(),557+222*rand(),5+72*rand(),.35+1.5*rand());
      }
      mountains('#587763',[[0,517],[158,562],[279,587],[190,617],[226,662],[390,789],[611,785],[766,662],[515,612],[691,548],[910,466],[1240,580]],1,false);
      mountains('#2D493B',[[0,582],[93,631],[190,668],[360,752],[459,790],[644,790],[800,682],[990,643],[1240,582]],2,false);
      function fir(u,v,s,colour){
        ctx.fillStyle=colour;ctx.fillRect(u-s*.009,v-s*.9,s*.018,s);
        for(let i=0;i<13;i++){
          const t=i/13,d=s*(.02+.16*t)*(.62+rand()*.64),yy=v-s+t*.75*s;
          ctx.beginPath();ctx.moveTo(u,yy);ctx.lineTo(u-d,yy+s*.18);ctx.lineTo(u,yy+s*.15);ctx.lineTo(u+d,yy+s*.18);ctx.fill();
        }
      }
      for(let i=0;i<55;i++){let a=rand()*236-25;fir(a,529+a*.24,(.4+rand()*.61)*(137-a*.51),'#587763')}
      for(let i=0;i<71;i++){let a=rand()*355-35;fir(a,601+a*.48,(.25+rand()*.8)*(252-a*.63),'#2D493B')}
    }
    ctx.restore();
  }
  window.paintNila=paint;
  let timer;
  addEventListener('resize',()=>{clearTimeout(timer);timer=setTimeout(paint,65)});
  paint();
})();
