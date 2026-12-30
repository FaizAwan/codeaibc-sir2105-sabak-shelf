/* Sabak Shelf — Dynamic UI behaviour */
(function(){
'use strict';
if(window.__dynUI)return;window.__dynUI=1;
var d=document,b=d.body;
var bar=d.createElement('div');bar.id='dyn-progress';b.appendChild(bar);
var glow=d.createElement('div');glow.id='dyn-glow';b.appendChild(glow);
[['12%','18%',70,'rgba(11,110,79,.35)','0s'],['86%','22%',90,'rgba(242,183,5,.4)','1.2s'],['78%','82%',60,'rgba(124,58,237,.3)','2s']].forEach(function(o){var s=d.createElement('span');s.className='dyn-orb';s.style.cssText='left:'+o[0]+';top:'+o[1]+';width:'+o[2]+'px;height:'+o[2]+'px;background:radial-gradient(circle at 35% 35%,#fff8,'+o[3]+');animation-delay:'+o[4];b.appendChild(s);});
function onScroll(){var h=d.documentElement;var max=h.scrollHeight-h.clientHeight;bar.style.width=(max>0?(h.scrollTop/max)*100:0)+'%';}
addEventListener('scroll',onScroll,{passive:true});onScroll();
addEventListener('pointermove',function(e){glow.style.left=e.clientX+'px';glow.style.top=e.clientY+'px';glow.style.opacity='1';},{passive:true});
/* reveal on scroll */
var els=d.querySelectorAll('section,.card,.chapter,.stat,.panel,details,.feature,.price-card');
if('IntersectionObserver' in window){var io=new IntersectionObserver(function(es){es.forEach(function(en,i){if(en.isIntersecting){setTimeout(function(){en.target.classList.add('dyn-in');},(i%4)*70);io.unobserve(en.target);}});},{threshold:.08});els.forEach(function(el){el.classList.add('dyn-reveal');io.observe(el);});}
/* 3D tilt on cards (desktop pointers only) */
if(matchMedia('(pointer:fine)').matches){d.querySelectorAll('.card,.chapter,.stat,.price-card').forEach(function(el){el.addEventListener('pointermove',function(e){var r=el.getBoundingClientRect();var x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;el.style.transform='perspective(800px) rotateY('+(x*7)+'deg) rotateX('+(-y*7)+'deg) translateY(-6px)';});el.addEventListener('pointerleave',function(){el.style.transform='';});});}
/* live search over library cards/chapters */
var items=d.querySelectorAll('#library .card,#library .chapter,.grid .card');
if(items.length>3){var inp=d.createElement('input');inp.id='dyn-search';inp.type='search';inp.placeholder='\uD83D\uDD0D  Search books, chapters, classes\u2026';inp.setAttribute('aria-label','Search books and chapters');var host=d.querySelector('#library')||items[0].parentNode;if(host&&host.parentNode){host.parentNode.insertBefore(inp,host);inp.addEventListener('input',function(){var q=inp.value.trim().toLowerCase();items.forEach(function(it){it.classList.toggle('dyn-hide',!!q&&it.textContent.toLowerCase().indexOf(q)===-1);});});}}
/* animated counters */
d.querySelectorAll('.note,.stat b,.stat strong').forEach(function(el){var m=el.textContent.match(/\d[\d,]*/);if(!m)return;var end=parseInt(m[0].replace(/,/g,''),10);if(!end||end>100000)return;var done=false;var io2=new IntersectionObserver(function(es){if(es[0].isIntersecting&&!done){done=true;var t0=performance.now();(function tick(t){var p=Math.min(1,(t-t0)/1200);el.textContent=el.textContent.replace(/\d[\d,]*/,Math.round(end*(1-Math.pow(1-p,3))).toLocaleString());if(p<1)requestAnimationFrame(tick);})(t0);io2.disconnect();}});io2.observe(el);});
/* floating tools: dark mode, calm motion, back to top */
try{if(localStorage.getItem('dyn-dark')==='1')b.classList.add('dyn-dark');}catch(e){}
var tools=d.createElement('div');tools.id='dyn-tools';
tools.innerHTML='<button type="button" id="dyn-theme">\uD83C\uDF19 Dark</button><button type="button" id="dyn-calm">\u2728 Motion</button><button type="button" id="dyn-top">\u2191 Top</button>';
b.appendChild(tools);
d.getElementById('dyn-theme').onclick=function(){b.classList.toggle('dyn-dark');try{localStorage.setItem('dyn-dark',b.classList.contains('dyn-dark')?'1':'0');}catch(e){}this.textContent=b.classList.contains('dyn-dark')?'\u2600\uFE0F Light':'\uD83C\uDF19 Dark';};
if(b.classList.contains('dyn-dark'))d.getElementById('dyn-theme').textContent='\u2600\uFE0F Light';
d.getElementById('dyn-calm').onclick=function(){b.classList.toggle('dyn-calm');};
d.getElementById('dyn-top').onclick=function(){scrollTo({top:0,behavior:'smooth'});};
/* live badge on hero */
var eye=d.querySelector('.eyebrow');if(eye&&!eye.querySelector('.dyn-badge')){var bd=d.createElement('span');bd.className='dyn-badge';bd.textContent='NEW DYNAMIC UI';eye.appendChild(bd);}
})();

/* ReadfordEdu logo 3 - favicon and gold book mark */
(function(){var s="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='12' fill='%23201C16'/%3E%3Cpath d='M32 18C28 14 20 12 10 13v34c10-1 18 1 22 5 4-4 12-6 22-5V13c-10-1-18 1-22 5Z' fill='none' stroke='%23C69A3E' stroke-width='4' stroke-linejoin='round'/%3E%3Cpath d='M32 18v34' stroke='%23C69A3E' stroke-width='4'/%3E%3C/svg%3E";var l=document.querySelector('link[rel~="icon"]')||document.createElement('link');l.rel='icon';l.type='image/svg+xml';l.href=s;document.head.appendChild(l);var book='<svg viewBox="0 0 64 64" aria-hidden="true" fill="none" stroke="#C69A3E" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M32 18C28 14 20 12 10 13v34c10-1 18 1 22 5 4-4 12-6 22-5V13c-10-1-18 1-22 5Z"/><path d="M32 18v34"/><path d="M17 22c4 0 7 1 10 3M17 30c4 0 7 1 10 3M37 25c3-2 6-3 10-3M37 33c3-2 6-3 10-3" stroke-width="3"/></svg>';document.querySelectorAll('.logo-mark').forEach(function(m){m.innerHTML=book;});})();
