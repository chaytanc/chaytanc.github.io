import * as THREE from 'three';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js';
import {ShaderPass} from 'three/examples/jsm/postprocessing/ShaderPass.js';
import {UnrealBloomPass} from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {Reflector} from 'three/examples/jsm/objects/Reflector.js';

addEventListener('error',e=>{const l=document.getElementById('load');if(l)l.textContent='Could not start the 3D scene: '+(e.message||e)});
const $=id=>document.getElementById(id),B=document.body,SITE='https://chaytanc.github.io';
const reduce=matchMedia('(prefers-reduced-motion:reduce)').matches;

/* ================= renderer, scene, camera ================= */
const R=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
R.setPixelRatio(Math.min(devicePixelRatio,1.75));R.setSize(innerWidth,innerHeight);
R.toneMapping=THREE.ACESFilmicToneMapping;R.toneMappingExposure=.95;R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFSoftShadowMap;
$('stage').append(R.domElement);
const S=new THREE.Scene();S.background=new THREE.Color(0x05070d);const FOG=new THREE.FogExp2(0x0a0e1a,.045);S.fog=FOG;
const pm=new THREE.PMREMGenerator(R);S.environment=pm.fromScene(new RoomEnvironment(),.04).texture;
const C=new THREE.PerspectiveCamera(38,innerWidth/innerHeight,.1,1200);C.layers.enable(1);

/* ================= procedural textures ================= */
const rng=s=>()=>((s=Math.imul(s^s>>>15,1|s)+0x6d2b79f5|0)>>>0)/4294967296;
function grime(seed,base=185,size=512){const c=document.createElement('canvas');c.width=c.height=size;const g=c.getContext('2d'),r=rng(seed);
 g.fillStyle=`rgb(${base},${base},${base})`;g.fillRect(0,0,size,size);
 for(let i=0;i<90;i++){const x=r()*size,y=r()*size,rad=8+r()*70,v=r()<.55?255:40,gr=g.createRadialGradient(x,y,0,x,y,rad);gr.addColorStop(0,`rgba(${v},${v},${v},${.06+r()*.14})`);gr.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=gr;g.fillRect(x-rad,y-rad,rad*2,rad*2)}
 for(let i=0;i<260;i++){const x=r()*size,y=r()*size,a=r()*6.28,l=4+r()*36;g.strokeStyle=`rgba(${r()<.5?255:30},${r()<.5?255:30},255,${.08+r()*.22})`;g.lineWidth=.6+r();g.beginPath();g.moveTo(x,y);g.lineTo(x+Math.cos(a)*l,y+Math.sin(a)*l);g.stroke()}
 const d=g.getImageData(0,0,size,size);for(let i=0;i<d.data.length;i+=4){const n=(r()-.5)*22;d.data[i]+=n;d.data[i+1]+=n;d.data[i+2]+=n}g.putImageData(d,0,0);
 const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;return t}
function seams(seed){const c=document.createElement('canvas');c.width=c.height=512;const g=c.getContext('2d'),r=rng(seed);g.fillStyle='#b4b4b4';g.fillRect(0,0,512,512);
 g.strokeStyle='#202020';g.lineWidth=5;for(let y=0;y<=512;y+=128){g.beginPath();g.moveTo(0,y);g.lineTo(512,y);g.stroke()}for(let i=0;i<14;i++){const x=Math.floor(r()*4)*128+64,y=Math.floor(r()*4)*128;g.beginPath();g.moveTo(x,y);g.lineTo(x,y+128);g.stroke()}
 g.fillStyle='#e8e8e8';for(let y=0;y<512;y+=128)for(let x=10;x<512;x+=40){g.beginPath();g.arc(x,y+12,3.5,0,7);g.fill();g.beginPath();g.arc(x,y+116,3.5,0,7);g.fill()}
 const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;return t}
function hazard(){const c=document.createElement('canvas');c.width=c.height=256;const g=c.getContext('2d');g.fillStyle='#16181d';g.fillRect(0,0,256,256);g.fillStyle='#e8a91c';
 for(let i=-256;i<512;i+=64){g.beginPath();g.moveTo(i,0);g.lineTo(i+32,0);g.lineTo(i+32-256,256);g.lineTo(i-256,256);g.closePath();g.fill()}
 const r=rng(5);g.globalCompositeOperation='multiply';for(let i=0;i<300;i++){g.fillStyle=`rgba(60,60,60,${r()*.5})`;g.fillRect(r()*256,r()*256,1+r()*8,1+r()*3)}
 const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.colorSpace=THREE.SRGBColorSpace;return t}
const gA=grime(7),gB=grime(19,160),gS=seams(3);
/* rust grows where water is trapped: around bolts and rivets, along ring edges, and most of all on the bottom arcs; stains run down below */
function weatherTex(seed){const N=1024,S=5.2,r=rng(seed);const perm=new Uint8Array(512);for(let i=0;i<256;i++)perm[i]=i;for(let i=255;i>0;i--){const j=Math.floor(r()*(i+1));[perm[i],perm[j]]=[perm[j],perm[i]]}for(let i=0;i<256;i++)perm[i+256]=perm[i];
 const vn=(x,y)=>{const X=Math.floor(x),Y=Math.floor(y),fx=x-X,fy=y-Y,u=fx*fx*(3-2*fx),v=fy*fy*(3-2*fy),h=(a,b)=>perm[(perm[a&255]+b)&255]/255;return h(X,Y)*(1-u)*(1-v)+h(X+1,Y)*u*(1-v)+h(X,Y+1)*(1-u)*v+h(X+1,Y+1)*u*v};
 const fbm=(x,y,o)=>{let s=0,a=.5,t=0;for(let i=0;i<o;i++){s+=a*vn(x,y);t+=a;x*=2.03;y*=2.03;a*=.5}return s/t};
 const P=new Float32Array(N*N),ST=new Float32Array(N*N),toPx=v=>(v+S/2)/S*N;
 const splat=(sx,sy,rad,amp)=>{const cx=toPx(sx),cy=toPx(-sy),R=rad/S*N*2.5;for(let y=Math.max(0,cy-R|0);y<Math.min(N,cy+R);y++)for(let x=Math.max(0,cx-R|0);x<Math.min(N,cx+R);x++){const dy=y-cy,dx=x-cx,ang=Math.atan2(dy,dx),lob=.55+.45*vn(ang*2.2+sx*13,sy*7)+(dy>0?.7*Math.min(1,dy/(rad/S*N*1.6)):0);const d=Math.hypot(dx,dy*(dy>0?.55:1.25))/(rad/S*N*lob);P[y*N+x]+=amp*Math.exp(-d*d)}};
 const streak=(sx,sy,len,wid,amp)=>{const cx=toPx(sx),cy=toPx(-sy),L=len/S*N,Wd=wid/S*N;for(let y=cy|0;y<Math.min(N,cy+L);y++){const t=(y-cy)/L,wob=(vn(sx*9,y*.05)-.5)*Wd*1.5,w=Wd*(1+t*.6);for(let x=Math.max(0,cx+wob-w*2|0);x<Math.min(N,cx+wob+w*2);x++){const d=(x-cx-wob)/w;ST[y*N+x]+=amp*Math.exp(-d*d)*(1-t)*(.6+.4*vn(x*.3,y*.08))}}};
 const src=[];for(let i=0;i<24;i++){const a=i/24*Math.PI*2;src.push([Math.cos(a)*2.18,Math.sin(a)*2.18,.12,1])}for(let i=0;i<40;i++){const a=i/40*Math.PI*2;src.push([Math.cos(a)*1.4,Math.sin(a)*1.4,.065,.75])}
 for(const [x,y,rad,w] of src){const low=Math.max(0,-y/2.2);const amp=w*(.25+.9*low)*(.2+1.3*r()*r());splat(x,y,rad*(1+low*.8),amp);if(r()<.35+low*.5)streak(x,y-rad*.6,.35+r()*1.3*(.4+low),.018+r()*.02,.5+.6*r())}
 const img=new ImageData(N,N),rough=new ImageData(N,N),bump=new ImageData(N,N);
 for(let j=0;j<N;j++)for(let i=0;i<N;i++){const x=i/N*S-S/2,y=S/2-j/N*S,rad=Math.hypot(x,y),k=j*N+i;const low=Math.max(0,-y/rad||0);
  let p=P[k];for(const [R,w] of [[2.55,.09],[1.66,.06],[1.6,.07]]){const e=(rad-R)/w;p+=Math.exp(-e*e)*(.12+.95*Math.pow(low,1.5))}p+=Math.max(0,-y-1.6)*.25;
  const n=fbm(x*4.2,y*4.2,4),n2=fbm(x*17+7,y*17,3),n3=vn(x*60,y*60);
  const rust=Math.min(1,Math.max(0,(p*(.45+.95*n)+n2*.18-.55)/.3)),flake=Math.min(1,Math.max(0,(p*(.45+.95*n)+n2*.18-.38)/.17))-rust,stain=Math.min(1,ST[k]*(.6+.5*n));
  let R=150,G=156,B=172;const dirt=1-.28*Math.max(0,-y/S*2)*n-.1*n2;R*=dirt;G*=dirt;B*=dirt;
  if(flake>.15&&n3>.45){const bare=n2>.55;R=bare?188:64;G=bare?190:66;B=bare?192:72}
  const mx=(a,b,t)=>a+(b-a)*t;if(stain>0){R=mx(R,112,stain*.7);G=mx(G,58,stain*.7);B=mx(B,30,stain*.7)}
  if(rust>0){const t=n2*.7+n3*.3;let rr=t<.45?[70,32,14]:t<.7?[132,60,22]:[176,88,34];if(n3>.82)rr=[40,20,10];R=mx(R,rr[0],rust);G=mx(G,rr[1],rust);B=mx(B,rr[2],rust)}
  const o=k*4;img.data.set([R,G,B,255],o);const ro=118+rust*120+flake*30+stain*20;rough.data.set([ro,ro,ro,255],o);const bu=128+rust*(50*n2+40*n3)-flake*30;bump.data.set([bu,bu,bu,255],o)}
 const mkT=(d,srgb)=>{const c=document.createElement('canvas');c.width=c.height=N;c.getContext('2d').putImageData(d,0,0);const t=new THREE.CanvasTexture(c);if(srgb)t.colorSpace=THREE.SRGBColorSpace;t.repeat.set(1/S,1/S);t.offset.set(.5,.5);return t};
 return{map:mkT(img,true),rough:mkT(rough),bump:mkT(bump)}}
const WX=weatherTex(23);
const mk=(o,rep=.35)=>{const m=new THREE.MeshPhysicalMaterial(o);for(const k of ['roughnessMap','bumpMap','map'])if(m[k]){m[k]=m[k].clone();m[k].repeat.set(rep,rep);m[k].needsUpdate=true}return m};
const M={
 paint:new THREE.MeshPhysicalMaterial({color:0xffffff,map:WX.map,metalness:.4,roughness:1,roughnessMap:WX.rough,bumpMap:WX.bump,bumpScale:2.2,clearcoat:.2,clearcoatRoughness:.5,envMapIntensity:.7}),
 steel:mk({color:0x8a93a3,metalness:.95,roughness:.32,roughnessMap:gB,bumpMap:gB,bumpScale:.4,envMapIntensity:1}),
 dark:mk({color:0x2c323e,metalness:.8,roughness:.42,roughnessMap:gA,bumpMap:gA,bumpScale:.5,envMapIntensity:.7}),
 wall:mk({color:0x2a2f3b,metalness:.55,roughness:.62,roughnessMap:gB,bumpMap:gS,bumpScale:2.5,envMapIntensity:.5},.25),
 plate:mk({color:0x9097a8,metalness:.75,roughness:.35,roughnessMap:gA,bumpMap:gS,bumpScale:1.6,clearcoat:.6,clearcoatRoughness:.15,envMapIntensity:.9},.45),
 haz:mk({map:hazard(),metalness:.4,roughness:.55,roughnessMap:gA,bumpMap:gA,bumpScale:.5,clearcoat:.3},1.2),
 cyan:new THREE.MeshStandardMaterial({color:0,emissive:0x5ff6ff,emissiveIntensity:4,toneMapped:false}),
 cyanDim:new THREE.MeshStandardMaterial({color:0,emissive:0x2fb6d0,emissiveIntensity:1.6,toneMapped:false}),
 white:new THREE.MeshStandardMaterial({color:0,emissive:0xdff8ff,emissiveIntensity:3,toneMapped:false}),
 amber:new THREE.MeshStandardMaterial({color:0,emissive:0xff9a2a,emissiveIntensity:3.5,toneMapped:false})};
const shade=(m,cast=true,recv=true)=>{m.castShadow=cast;m.receiveShadow=recv;return m};
const ring=(ro,ri)=>{const s=new THREE.Shape();s.absarc(0,0,ro,0,Math.PI*2,false);const h=new THREE.Path();h.absarc(0,0,ri,0,Math.PI*2,true);s.holes.push(h);return s};
const disc=r=>{const s=new THREE.Shape();s.absarc(0,0,r,0,Math.PI*2,false);return s};
const ext=(sh,depth,bev,seg=5)=>new THREE.ExtrudeGeometry(sh,{depth,bevelEnabled:true,bevelThickness:bev,bevelSize:bev,bevelSegments:seg,curveSegments:160});

/* ================= THE BAY ================= */
const bay=new THREE.Group();S.add(bay);const FLOORSET=[],FLOATSET=[];
const PC=new THREE.Vector3(0,2.55,0);
const portal=new THREE.Group();portal.position.copy(PC);bay.add(portal);
{const s=new THREE.Shape();s.moveTo(-24,-2.55);s.lineTo(24,-2.55);s.lineTo(24,20);s.lineTo(-24,20);s.closePath();const h=new THREE.Path();h.absarc(0,0,2.5,0,Math.PI*2,true);s.holes.push(h);
 const w=shade(new THREE.Mesh(ext(s,.5,.04,2),M.wall));w.position.z=-.75;portal.add(w);FLOORSET.push(w)}
{const c=shade(new THREE.Mesh(ext(ring(2.55,1.66),.62,.16),M.paint));c.position.z=-.5;portal.add(c);
 const st=shade(new THREE.Mesh(ext(ring(1.8,1.52),.86,.05,3),M.steel));st.position.z=-.6;portal.add(st);
 const bk=shade(new THREE.Mesh(ext(ring(2.9,2.45),.3,.06,3),M.dark));bk.position.z=-.62;portal.add(bk);
 const t=new THREE.Mesh(new THREE.CylinderGeometry(1.52,1.52,2.2,96,1,true),M.dark.clone());t.material.side=THREE.BackSide;t.rotation.x=Math.PI/2;t.position.z=-1.1;shade(t,false,true);portal.add(t)}
for(let k=0;k<2;k++)for(let i=0;i<14;i++){const a=i/14*Math.PI*2+.11,b=new THREE.Mesh(new RoundedBoxGeometry(.42,.07,.07,2,.03),k?M.cyanDim:M.cyan);b.position.set(Math.cos(a)*1.47,Math.sin(a)*1.47,k?-1.55:-.12);b.rotation.z=a+Math.PI/2;portal.add(b)}
{const tr=new THREE.Mesh(new THREE.TorusGeometry(1.5,.018,8,200),M.cyan);tr.position.z=-.02;portal.add(tr)}
{const g=new THREE.CylinderGeometry(.07,.07,.07,20),ib=new THREE.InstancedMesh(g,M.steel,24),o=new THREE.Object3D();for(let i=0;i<24;i++){const a=i/24*Math.PI*2;o.position.set(Math.cos(a)*2.18,Math.sin(a)*2.18,.3);o.rotation.set(Math.PI/2,0,0);o.updateMatrix();ib.setMatrixAt(i,o.matrix)}portal.add(shade(ib))}
for(const a of [.6,2.55]){const l=new THREE.Mesh(new RoundedBoxGeometry(.22,.09,.06,2,.03),M.amber);l.position.set(Math.cos(a)*2.0,Math.sin(a)*2.0,.29);l.rotation.z=a+Math.PI/2;portal.add(l)}
{const p=shade(new THREE.Mesh(new RoundedBoxGeometry(4.6,.2,2.8,4,.06),M.plate));p.position.set(0,.1,1.25);bay.add(p);
 const l=new THREE.Mesh(new RoundedBoxGeometry(4.2,.025,.04,2,.01),M.cyanDim);l.position.set(0,.2,2.56);bay.add(l)}
const reflector=new Reflector(new THREE.PlaneGeometry(80,42),{textureWidth:innerWidth*.5,textureHeight:innerHeight*.5,color:0x2c3038});reflector.rotation.x=-Math.PI/2;reflector.position.set(0,-.002,20.2);bay.add(reflector);FLOORSET.push(reflector);
{const fm=mk({color:0x161a24,metalness:.4,roughness:.55,roughnessMap:gB,bumpMap:gS,bumpScale:1.2,transparent:true,opacity:.92,envMapIntensity:.4},2.5);const f=new THREE.Mesh(new THREE.PlaneGeometry(80,42),fm);f.rotation.x=-Math.PI/2;f.position.z=20.2;f.receiveShadow=true;bay.add(f);FLOORSET.push(f)}
/* membrane across the opening */
const membrane=new THREE.Mesh(new THREE.CircleGeometry(1.5,96),new THREE.ShaderMaterial({uniforms:{t:{value:0},open:{value:0}},transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,
 vertexShader:`varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`varying vec2 v;uniform float t,open;void main(){vec2 p=v-.5;float r=length(p)*2.;float scan=.5+.5*sin(v.y*420.-t*6.);float rip=.5+.5*sin(r*30.-t*4.);
  float edge=smoothstep(.75,1.,r);gl_FragColor=vec4(vec3(.35,.95,1.)*(edge*.9+scan*.04+rip*.03*(1.-r))*open,1.);}`}));
membrane.position.z=-.3;portal.add(membrane);
/* the vault door */
const pivot=new THREE.Group();pivot.position.set(1.74,0,.12);portal.add(pivot);
const leaf=new THREE.Group();leaf.position.set(-1.74,0,0);pivot.add(leaf);let hub;
{const lbody=shade(new THREE.Mesh(ext(disc(1.6),.3,.09),M.paint));lbody.position.z=-.28;leaf.add(lbody);
 const rimR=shade(new THREE.Mesh(ext(ring(1.52,1.24),.06,.035,3),M.steel));rimR.position.z=.1;leaf.add(rimR);
 const dish=shade(new THREE.Mesh(ext(ring(1.2,.66),.03,.02,3),M.dark));dish.position.z=.07;leaf.add(dish);
 hub=new THREE.Group();hub.position.z=.2;leaf.add(hub);
 const h1=shade(new THREE.Mesh(new THREE.CylinderGeometry(.56,.62,.26,96),M.steel));h1.rotation.x=Math.PI/2;hub.add(h1);
 const h2=shade(new THREE.Mesh(new THREE.CylinderGeometry(.36,.4,.12,96),M.dark));h2.rotation.x=Math.PI/2;h2.position.z=.16;hub.add(h2);
 {const c=document.createElement('canvas');c.width=c.height=512;const g=c.getContext('2d');const draw=()=>{g.clearRect(0,0,512,512);g.textAlign='center';g.textBaseline='middle';g.font='400 400px "Tilt Neon",system-ui,sans-serif';g.shadowColor='#ff3d9a';g.shadowBlur=50;g.fillStyle='#ff3d9a';g.fillText(':)',256,280);g.shadowBlur=14;g.fillText(':)',256,280);g.shadowBlur=0;g.fillStyle='#ffe3f0';g.globalAlpha=.9;g.fillText(':)',256,280);g.globalAlpha=1;smT.needsUpdate=true};
 const smT=new THREE.CanvasTexture(c);smT.colorSpace=THREE.SRGBColorSpace;draw();document.fonts&&document.fonts.load('300px "Tilt Neon"').then(draw).catch(()=>{});
 const sm=new THREE.Mesh(new THREE.PlaneGeometry(1.05,1.05),new THREE.MeshBasicMaterial({map:smT,transparent:true,toneMapped:false,depthWrite:false}));sm.material.color.setScalar(2.6);sm.position.z=.25;hub.add(sm);
 const smL=new THREE.PointLight(0xff3d9a,1.6,3,2);smL.position.z=.6;hub.add(smL)}
 for(let i=0;i<6;i++){const a=i/6*Math.PI*2+Math.PI/6,sp=shade(new THREE.Mesh(new RoundedBoxGeometry(.66,.13,.1,3,.035),M.steel));sp.position.set(Math.cos(a)*.93,Math.sin(a)*.93,-.04);sp.rotation.z=a;hub.add(sp)}
 const rg=new THREE.SphereGeometry(.032,16,12),riv=new THREE.InstancedMesh(rg,M.steel,40),o=new THREE.Object3D();for(let i=0;i<40;i++){const a=i/40*Math.PI*2;o.position.set(Math.cos(a)*1.4,Math.sin(a)*1.4,.17);o.updateMatrix();riv.setMatrixAt(i,o.matrix)}leaf.add(riv);
 for(const a of [Math.PI*.25,Math.PI*1.25]){const l=new THREE.Mesh(new RoundedBoxGeometry(.24,.07,.05,2,.02),M.amber);l.position.set(Math.cos(a)*1.38,Math.sin(a)*1.38,.19);l.rotation.z=a+Math.PI/2;leaf.add(l)}}
const bolts=[];for(let i=0;i<8;i++){const a=i/8*Math.PI*2,b=shade(new THREE.Mesh(new RoundedBoxGeometry(.42,.17,.17,3,.05),M.steel));b.userData.a=a;b.rotation.z=a;leaf.add(b);bolts.push(b)}
for(const y of [-.95,.95]){const h=shade(new THREE.Mesh(new THREE.CylinderGeometry(.16,.16,.62,48),M.steel));h.position.set(.02,y,0);pivot.add(h);const arm=shade(new THREE.Mesh(new RoundedBoxGeometry(.62,.26,.16,3,.05),M.dark));arm.position.set(-.3,y,.05);pivot.add(arm)}
/* the floor hatch below the door: the way to somewhere random */
const HP=new THREE.Vector3(0,0,3.75);
const hatch=new THREE.Group();hatch.position.copy(HP);hatch.scale.setScalar(.72);bay.add(hatch);let lidPivot,vortexMat;
{const rim=shade(new THREE.Mesh(ext(ring(1.15,.82),.1,.04,3),M.haz));rim.rotation.x=-Math.PI/2;rim.position.y=.0;hatch.add(rim);
 const inner=shade(new THREE.Mesh(ext(ring(.84,.74),.12,.02,2),M.steel));inner.rotation.x=-Math.PI/2;hatch.add(inner);
 const g=new THREE.CylinderGeometry(.045,.045,.05,16),ib=new THREE.InstancedMesh(g,M.steel,16),o=new THREE.Object3D();for(let i=0;i<16;i++){const a=i/16*Math.PI*2;o.position.set(Math.cos(a)*1.06,.15,Math.sin(a)*1.06);o.updateMatrix();ib.setMatrixAt(i,o.matrix)}hatch.add(ib);
 for(let i=0;i<4;i++){const a=i/4*Math.PI*2+Math.PI/4,l=new THREE.Mesh(new RoundedBoxGeometry(.2,.05,.08,2,.02),M.amber);l.position.set(Math.cos(a)*.98,.15,Math.sin(a)*.98);l.rotation.y=-a;hatch.add(l)}
 vortexMat=new THREE.ShaderMaterial({uniforms:{t:{value:0},o:{value:0}},toneMapped:false,
  vertexShader:`varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`varying vec2 v;uniform float t,o;void main(){vec2 p=(v-.5)*2.;float r=length(p),a=atan(p.y,p.x);float sw=sin(a*5.+log(r+.02)*9.-t*5.);
   vec3 c=mix(vec3(.25,.95,1.),vec3(.8,.3,1.),.5+.5*sin(r*6.-t*2.))*(.25+.75*smoothstep(-.2,1.,sw))*(1.-r*.6)+vec3(1.)*exp(-r*7.)*2.;gl_FragColor=vec4(c*(.25+o*1.8),1.);}`});
 const vor=new THREE.Mesh(new THREE.CircleGeometry(.76,96),vortexMat);vor.rotation.x=-Math.PI/2;vor.position.y=.06;hatch.add(vor);
 lidPivot=new THREE.Group();lidPivot.position.set(0,.14,-.76);hatch.add(lidPivot);
 const lid=new THREE.Group();lid.position.set(0,0,.76);lidPivot.add(lid);
 const lb=shade(new THREE.Mesh(ext(disc(.76),.06,.025,3),M.paint));lb.rotation.x=-Math.PI/2;lid.add(lb);
 for(let i=0;i<8;i++){const a=i/8*Math.PI*2,rb=shade(new THREE.Mesh(new RoundedBoxGeometry(.42,.04,.07,2,.02),M.steel));rb.position.set(Math.cos(a)*.42,.1,Math.sin(a)*.42);rb.rotation.y=-a;lid.add(rb)}
 const hc=new THREE.Mesh(new THREE.CylinderGeometry(.14,.14,.05,48),M.cyan);hc.position.y=.11;lid.add(hc);
 const hr=new THREE.Mesh(new THREE.TorusGeometry(.26,.02,8,64),M.cyan);hr.rotation.x=-Math.PI/2;hr.position.y=.11;lid.add(hr)}
/* bay lights */
S.add(new THREE.HemisphereLight(0x33406a,0x07080c,.6));
const key=new THREE.SpotLight(0xcfd8ff,70,40,.55,.7,1.6);key.position.set(-5,9,8);key.target.position.set(0,1.5,1.5);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0004;bay.add(key,key.target);
const pl=new THREE.PointLight(0x55eeff,4,16,1.8);pl.position.set(0,2.55,.7);bay.add(pl);
const pl2=new THREE.PointLight(0x55eeff,0,10,1.6);pl2.position.set(0,.8,1.2);bay.add(pl2);
const hl=new THREE.PointLight(0x7af2ff,1.5,6,1.8);hl.position.set(0,.6,4.4);bay.add(hl);
{const b=new THREE.PointLight(0x8aa0ff,18,14,1.6);b.position.set(4.5,5,-1);bay.add(b)}
const RN=1400,rp=new Float32Array(RN*6),rv=new Float32Array(RN);{const r=rng(42);for(let i=0;i<RN;i++){const x=(r()-.5)*16,y=r()*9,z=(r()-.5)*10+3;rp.set([x,y,z,x+.03,y-.35,z],i*6);rv[i]=8+r()*5}}
const rainG=new THREE.BufferGeometry();rainG.setAttribute('position',new THREE.BufferAttribute(rp,3));
FLOORSET.push(bay.children[bay.children.push(new THREE.LineSegments(rainG,new THREE.LineBasicMaterial({color:0x9fb8ff,transparent:true,opacity:.14,blending:THREE.AdditiveBlending,depthWrite:false})))-1]);

/* ================= THE UNIVERSE (behind the wall) ================= */
const U=new THREE.Vector3(4,0,-120),SUN=new THREE.Vector3(30,70,-260);
const uni=new THREE.Group();S.add(uni);
const L1=o=>{o.traverse(c=>{c.layers.set(1)});return o};
const NOISE=`
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float h1(float x){return fract(sin(x*12.9898)*43758.5453);}
float h31(vec3 p){p=fract(p*.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
float n3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm2(vec2 p){float s=0.,a=.5;for(int i=0;i<5;i++){s+=a*n2(p);p=p*2.03+vec2(17.1,9.2);a*=.5;}return s;}
float fbmO(vec3 p,int o){float s=0.,a=.5,t=0.;for(int i=0;i<7;i++){if(i>=o)break;s+=a*n3(p);t+=a;p=p*2.07+vec3(3.1,7.7,1.3);a*=.5;}return s/t;}
vec3 vor3(vec3 p){vec3 i=floor(p),f=fract(p);float d1=8.,d2=8.,id=0.;for(int z=-1;z<=1;z++)for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec3 g=vec3(x,y,z);vec3 r=g+vec3(h31(i+g),h31(i+g+17.3),h31(i+g+41.7))-f;float d=dot(r,r);if(d<d1){d2=d1;d1=d;id=h31(i+g+91.1);}else if(d<d2)d2=d;}d1=sqrt(d1);d2=sqrt(d2);return vec3(d1,d2-d1,id);}
vec3 galCol(float g){return g<.5?vec3(.3,1.,.92):g<1.5?vec3(1.,.4,.14):g<2.5?vec3(1.,.72,.25):g<3.5?vec3(.95,.38,1.):vec3(.75,.7,1.);}`;
/* sky: nebula and stars on a huge inside-out sphere */
{const m=new THREE.ShaderMaterial({side:THREE.BackSide,depthWrite:false,toneMapped:false,uniforms:{t:{value:0}},
 vertexShader:`varying vec3 d;void main(){d=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:NOISE+`varying vec3 d;uniform float t;void main(){vec3 p=d*3.;float a=fbmO(p+vec3(t*.002,0,0),5),b=fbmO(p*2.2+a*2.,5);
  vec3 c=vec3(.006,.009,.02)+mix(mix(vec3(.08,.45,.5),vec3(.55,.15,.6),smoothstep(.3,.7,fbmO(p*.6+5.,3))),vec3(.7,.35,.1),smoothstep(.55,.8,fbmO(p*.5+11.,3)))*pow(b,3.)*1.2;
  c*=.4+.6*smoothstep(.3,.65,fbmO(p*1.7+3.,4));
  vec3 g=floor(d*420.);float s=h31(g);vec3 f=fract(d*420.)-.5;c+=vec3(.9,.95,1.)*step(.985,s)*smoothstep(.45,0.,length(f))*(1.5+sin(t*2.+s*90.));
  vec3 g2=floor(d*130.);float s2=h31(g2+7.);vec3 f2=fract(d*130.)-.5;c+=mix(vec3(.8,.9,1.),vec3(1.,.8,.6),h31(g2))*step(.993,s2)*smoothstep(.3,0.,length(f2))*3.;
  gl_FragColor=vec4(c,1.);}`});
 const sky=new THREE.Mesh(new THREE.SphereGeometry(500,64,48),m);sky.position.copy(U);sky.renderOrder=-1;uni.add(L1(sky));uni.userData.sky=m}
/* the star that lights every world */
{const c=document.createElement('canvas');c.width=c.height=256;const g=c.getContext('2d'),gr=g.createRadialGradient(128,128,0,128,128,128);gr.addColorStop(0,'rgba(255,255,255,1)');gr.addColorStop(.08,'rgba(255,240,200,1)');gr.addColorStop(.3,'rgba(255,190,110,.35)');gr.addColorStop(1,'rgba(255,150,80,0)');g.fillStyle=gr;g.fillRect(0,0,256,256);
 const sp=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(c),blending:THREE.AdditiveBlending,depthWrite:false,toneMapped:false,color:0xffffff}));sp.material.color.setScalar(3);sp.scale.set(70,70,1);sp.position.copy(SUN);uni.add(L1(sp))}

/* project data: x is time, z is topic; each project is its own world */
const GAL={ai:{t:0,cat:'AI & Research',c:'#6ffaff'},pol:{t:1,cat:'Political Analysis',c:'#ff7a3d'},lead:{t:2,cat:'Leadership',c:'#ffc24a'},fun:{t:3,cat:'Fun',c:'#f070ff'}};
const PJ=[
 ['ModelVale','ai','An open source iOS app gameifying on-device finetuning and inference of neural networks.','/projects/ModelVale',2022.75,-170,'2022',1,0,52,2],
 ['Game of Intelligent Life','ai','A CNN-based cellular automaton for exploring emergent properties of neural agents.','/projects/gil',2022.95,-340,'December 2022',0,1,50,0],
 ['Deinforcement Learning','ai',"An I2 paper rethinking reinforcement learning's reward-driven assumptions.",'/projects/deinforcement-learning/',2023.35,-60,'2023',1,2,46,0],
 ['Interactive Intelligence','lead','Founding I2, a student org making AI and neuroscience accessible.','/projects/interactive-intelligence/',2023.0,160,'2022 to 2024',1,3,52,0],
 ['Thoughts','fun','A few thoughts I wrote down here.','/projects/thoughts',2023.55,-480,'2022 to 2025',0,4,48,0],
 ['OopsGPT','pol','A lively analysis of the most potent factors in emerging AI geopolitical conflict.','/projects/oopsgpt',2024.45,170,'June 2024',0,5,56,0],
 ['Governor 2024','lead','A summary of my 2024 campaign for Governor of Washington.','/projects/governor-2024/',2024.6,440,'2024',0,6,64,0],
 ['Aiding Transgender Russians','pol','A policy brief to the European Commission.','/projects/policyBriefTransRussia',2024.85,300,'late 2024',1,7,50,0],
 ['Spatial Twitter','ai','Spatial statistics on embedded tweets to predict pro-Brexit sentiment.','/projects/spatialtwitter',2025.2,-60,'March 2025',0,8,48,1],
 ['Tracing Disinformation','ai',"Master's thesis: an LLM framework for detecting and tracing disinformation narratives.",'/projects/disinfo-research/',2025.4,120,'2025',0,9,56,0],
 ['Bible Study Wrapped','fun',"Our book club's year in review, story style.",'/projects/bible-study-wrapped',2026.95,-400,'December 2026',0,10,54,3]];
const MOONS=[['Fingertips','/fingertips'],['Feuilles','/feuilles'],['Froid Confond','/froidconfond'],['Deleuze Deluge','/eyeandmind'],['LLM Revolution','/llmrevolution'],['War and Welfare','/warandwelfare'],['Écureuil','/ecureuil']];
const YG=U.y,PH=5.5;
const PLANET_FS=NOISE+`
uniform float uT,uType,uSeed,uHot,uGal,uOct;varying vec3 vN,vL,vV;
vec3 lit(vec3 alb,vec3 n,vec3 L,vec3 V,float sk,float sh){float d=dot(n,L);float dif=smoothstep(-.12,1.,d);vec3 R=reflect(-L,n);return alb*(.025+dif*1.2)+vec3(1.,.95,.85)*pow(max(dot(R,V),0.),sh)*sk*smoothstep(-.05,.2,d);}
vec3 bumpF(vec3 n,vec3 q,float k,int oc){float e=.004;float h0=fbmO(q,oc);vec3 g=vec3(fbmO(q+vec3(e,0,0),oc)-h0,fbmO(q+vec3(0,e,0),oc)-h0,fbmO(q+vec3(0,0,e),oc)-h0)/e;g-=dot(g,n)*n;return normalize(n-k*g);}
float hFold(vec3 q){return sin((fbmO(q*1.6,4)*2.4+n3(q*.8))*22.);}
void main(){vec3 n=normalize(vN),L=normalize(vL),V=normalize(vV);vec3 q=n*2.+uSeed;int oc=int(uOct);float ty=uType;
 float fres=pow(1.-max(dot(n,V),0.),2.6),ndl=dot(n,L);vec3 col=vec3(0),em=vec3(0),atm=galCol(uGal);float alpha=1.;
 vec2 uv=vec2(atan(n.x,n.z)/6.2832+.5,asin(clamp(n.y,-1.,1.))/3.1416+.5);
 if(ty<.5){vec3 v=vor3(q*3.2);vec3 nb=bumpF(n,q*4.,.04,oc);vec3 alb=mix(vec3(.12,.17,.2),vec3(.32,.46,.5),v.z)*(.8+.4*fbmO(q*6.,oc));
  vec3 R=reflect(-V,nb);vec3 env=mix(vec3(.02,.04,.06),vec3(.35,.75,.8),smoothstep(-.4,.9,R.y));col=lit(alb,nb,L,V,1.3,40.)+env*.35*(.4+.6*smoothstep(-.2,.6,ndl));
  float edge=1.-smoothstep(0.,.045,v.y);float on=step(.74,v.z);em=vec3(.3,1.,.9)*(edge*.55+on*(1.-smoothstep(.05,.45,v.x))*(.9+.5*sin(uT*2.+v.z*40.)));}
 else if(ty<1.5){vec2 gr=vec2(72.,36.);vec2 cl=floor(uv*gr),f=fract(uv*gr);float gen=floor(uT*1.4);
  float al=step(.6,n2(cl*.28+gen*.41+uSeed)*.62+h21(cl+gen)*.38);vec3 cc=mix(vec3(.2,1.,.85),vec3(.55,1.,.35),n2(cl*.08+uSeed));cc=mix(cc,vec3(.4,.6,1.),step(.8,h21(cl*1.7)));
  float m=smoothstep(.5,.36,max(abs(f.x-.5),abs(f.y-.5)));col=lit(vec3(.02,.04,.07)+cc*.05*m,n,L,V,.6,30.);em=cc*al*m*(1.1+.3*sin(uT*3.+cl.x));}
 else if(ty<2.5){vec3 v=vor3(q*1.8),w=vor3(q*5.);float fb=fbmO(q*3.,oc);col=lit(mix(vec3(.07,.03,.11),vec3(.24,.1,.26),fb),bumpF(n,q*3.,.06,oc),L,V,.5,20.);
  float den=(1.-smoothstep(0.,.035,v.y))+(1.-smoothstep(0.,.025,w.y))*.5;float soma=smoothstep(.16,.0,v.x);float pl=fract(v.x*3.-uT*.9+v.z*5.);float fl=step(.9,h1(v.z*91.+floor(uT*1.5)));
  em=vec3(.35,.9,1.)*den*(.25+1.4*smoothstep(.85,1.,pl))+vec3(1.,.12,.2)*(soma*(.7+.3*sin(uT*3.+v.z*40.))+den*fl*1.8);}
 else if(ty<3.5){float hf=hFold(q*1.4);float e=.01;vec3 g=vec3(hFold((q+vec3(e,0,0))*1.4)-hf,hFold((q+vec3(0,e,0))*1.4)-hf,hFold((q+vec3(0,0,e))*1.4)-hf)/e;g-=dot(g,n)*n;vec3 nb=normalize(n-.012*g);
  float rid=smoothstep(-.3,.9,hf);col=lit(mix(vec3(.3,.12,.04),vec3(1.,.76,.38),rid)*(.85+.3*fbmO(q*5.,oc)),nb,L,V,.9,26.);em=vec3(1.,.7,.25)*pow(max(hf,0.),30.)*(.5+.5*sin(uT*4.+fbmO(q*2.,3)*30.))*.9+vec3(1.,.5,.1)*(1.-rid)*.06;}
 else if(ty<4.5){float sw=fbmO(q*1.2+vec3(0,uT*.05,uT*.03),oc);float hue=fres*1.8+sw*1.6+uT*.03;vec3 iri=.5+.5*cos(6.2832*(hue+vec3(0,.33,.67)));
  col=vec3(.02,.03,.07)+vec3(.3,.15,.4)*sw*.6+iri*(.12+fres*.85);float ln=1.-smoothstep(0.,.02,abs(sw-.5));em=vec3(1.,.45,.95)*ln*.7;vec3 R=reflect(-L,n);col+=vec3(1.)*pow(max(dot(R,V),0.),60.)*1.6;alpha=.55+fres*.45;atm*=.6;}
 else if(ty<5.5){vec3 v=vor3(q*1.35);vec3 tl=normalize(n+(vec3(h1(v.z*13.),h1(v.z*29.),h1(v.z*47.))-.5)*.5);vec3 nb=bumpF(tl,q*4.,.05,oc);
  float fb=fbmO(q*4.,oc);vec3 alb=vec3(.13,.1,.1)*(.55+.7*fb);alb=mix(alb,vec3(.08,.22,.18),smoothstep(.62,.78,fbmO(q*2.5,4))*.8);
  col=lit(alb,nb,L,V,.4,18.);float ch=1.-smoothstep(0.,.11+fb*.05,v.y);em=vec3(1.,.3,.05)*ch*(1.6+.5*sin(uT+v.z*10.))+vec3(1.,.85,.5)*pow(ch,5.)*2.;}
 else if(ty<6.5){float hh=fbmO(q*1.25,oc);float land=smoothstep(.5,.515,hh);vec3 nb=mix(n,bumpF(n,q*1.25,.25,oc),land);
  vec3 sea=mix(vec3(.01,.06,.18),vec3(.03,.28,.4),smoothstep(.42,.5,hh));vec3 gnd=mix(vec3(.05,.17,.06),vec3(.16,.26,.09),fbmO(q*7.,oc));gnd=mix(gnd,vec3(.36,.31,.24),smoothstep(.6,.66,hh));gnd=mix(gnd,vec3(.95),max(smoothstep(.68,.72,hh),smoothstep(.82,.9,abs(n.y))));
  col=lit(mix(sea,gnd,land),nb,L,V,mix(1.4,.15,land),mix(60.,10.,land));vec3 cq=n*2.4+vec3(uT*.02,0,uSeed);float cl=smoothstep(.55,.75,fbmO(cq,oc));float cs=smoothstep(.55,.75,fbmO(cq+L*.06,oc));
  col*=1.-cs*.45*(1.-cl);col=mix(col,lit(vec3(.95),n,L,V,0.,1.),cl*.9);atm=vec3(.35,.6,1.);}
 else if(ty<7.5){vec3 v=vor3(q*2.6);vec3 nb=bumpF(n,q*2.,.07,oc);vec3 alb=mix(vec3(.5,.66,.82),vec3(.93,.97,1.),fbmO(q*2.2,oc));alb*=1.-(1.-smoothstep(0.,.03,v.y))*.45;
  col=lit(alb,nb,L,V,.9,50.);float lat=abs(n.y);float band=smoothstep(.35,.55,lat)*smoothstep(.98,.72,lat);float lon=atan(n.x,n.z);
  float cur=pow(n2(vec2(lon*5.+uT*.25,lat*4.)),2.)*(.6+.4*sin(lon*20.+uT));float k=fract(lon/6.2832*3.+uT*.02);vec3 ac=k<.33?vec3(.36,.8,.98):k<.66?vec3(.96,.62,.72):vec3(1.);em=ac*band*cur*(1.2+.8*smoothstep(.2,-.4,ndl));atm=vec3(.6,.8,1.);}
 else if(ty<8.5){float fb=fbmO(q*1.5,oc);vec3 v=vor3(q*10.);float dt=smoothstep(.13,.05,v.x)*step(.35,v.z)*smoothstep(.45,.62,fb);float ct=1.-smoothstep(0.,.06,abs(fract(fb*9.)-.5)*2.);
  col=lit(vec3(.015,.035,.07),n,L,V,.7,40.);vec3 heat=mix(vec3(.2,.5,1.),vec3(1.,.55,.15),smoothstep(.5,.72,fb));em=heat*dt*1.8+vec3(.3,1.,.9)*ct*.12+vec3(.3,1.,.9)*(1.-smoothstep(0.,.02,abs(fb-.55)))*.5;}
 else if(ty<9.5){col=lit(vec3(.03,.03,.05)+vec3(.05,.1,.12)*fbmO(q*8.,oc),n,L,V,.3,20.);
  for(int k=0;k<11;k++){float fk=float(k);vec3 ax=normalize(vec3(h1(fk*3.1),h1(fk*7.7),h1(fk*1.3))*2.-1.);vec3 a2=normalize(cross(ax,vec3(.3,.7,.2)));float dk=dot(n,ax)+.05*sin(dot(n,a2)*7.+fk+uT*.2);float st=exp(-pow(dk/.014,2.));vec3 b=cross(ax,a2);
   float ang=atan(dot(n,b),dot(n,a2));float pu=smoothstep(.88,1.,fract(ang/6.2832*2.-uT*.25+fk*.17));vec3 sc2=k<2?vec3(1.,.22,.18):mix(vec3(.3,1.,.92),vec3(.9,1.,1.),h1(fk));em+=sc2*st*(.45+2.*pu)*(.35+.65*smoothstep(-.4,.5,ndl));}}
 else if(ty<10.5){float yb=n.y*7.+n3(n*3.)*.25;float b=floor(yb);float fy=fract(yb);float per=floor(10.+h1(b*7.)*14.);float lon=(atan(n.x,n.z)/6.2832+.5)*per;float bk=floor(lon);float fx=fract(lon);
  float pk=h1(b*13.+bk*3.7);vec3 pc=pk<.17?vec3(.45,.07,.09):pk<.34?vec3(.07,.12,.32):pk<.5?vec3(.82,.6,.15):pk<.67?vec3(.08,.38,.38):pk<.84?vec3(.88,.82,.68):vec3(.12,.3,.14);
  float gap=smoothstep(0.,.05,fx)*smoothstep(1.,.95,fx)*smoothstep(0.,.06,fy)*smoothstep(1.,.94,fy);float foil=(1.-smoothstep(0.,.03,abs(fy-.2)))+(1.-smoothstep(0.,.03,abs(fy-.8)));
  col=lit(pc*(.75+.35*fbmO(q*9.,oc))*gap,n,L,V,.5,20.)+lit(vec3(1.,.8,.35),n,L,V,1.,30.)*foil*gap*.5;em=vec3(1.,.75,.3)*foil*gap*.12;}
 else{vec3 v=vor3(q*3.);col=lit(vec3(.6,.56,.7)*(.5+.5*fbmO(q*3.,oc))*(1.-smoothstep(.35,.2,v.x)*.4),bumpF(n,q*3.,.08,oc),L,V,.2,10.);}
 col+=em+atm*fres*(.18+.75*smoothstep(-.3,.6,ndl))*(1.+uHot*.8);gl_FragColor=vec4(col,alpha);}`;
const PLANET_VS=`uniform vec3 uSun;varying vec3 vN,vL,vV;void main(){mat4 im=inverse(modelMatrix);vN=normal;vL=(im*vec4(uSun,1.)).xyz-position;vV=(im*vec4(cameraPosition,1.)).xyz-position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
const ATM=new THREE.ShaderMaterial({uniforms:{c:{value:new THREE.Color()},h:{value:0},uSun:{value:SUN}},side:THREE.BackSide,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,
 vertexShader:`varying vec3 vn,vw;void main(){vn=normalize(normalMatrix*normal);vw=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`uniform vec3 c,uSun;uniform float h;varying vec3 vn,vw;void main(){float i=pow(clamp(-vn.z,0.,1.),3.2);float side=.45+.55*clamp(dot(normalize(uSun-vw),normalize(vw-cameraPosition))*-1.+.6,0.,1.);gl_FragColor=vec4(c*i*(.9+h*1.2)*side,1.);}`});
const RING_FS=NOISE+`uniform float uT,uStyle,uSeed,uGal;varying vec3 vP;void main(){float e=length(vP.xy);float a=atan(vP.y,vP.x);vec3 gc=galCol(uGal);float fw=fwidth(e)*1.2;
 float m=smoothstep(1.35-fw,1.35+fw,e)*smoothstep(2.15+fw,2.15-fw,e);vec3 col;float al;
 if(uStyle<1.5){float band=.55+.45*sin(e*36.)*(.6+.4*n2(vec2(e*22.,uSeed)));float seg=step(.9,h21(vec2(floor(a*20.),floor(e*7.)+uSeed)));col=mix(vec3(.5,.47,.4),gc,.3)*band*.8+gc*seg*(.7+.5*sin(uT*3.+a*5.))*2.;al=m*(.6+.3*band);}
 else if(uStyle<2.5){float t=(a+3.1416)/6.2832*28.;float sg=fract(t),idx=floor(t)/28.;float gap=smoothstep(0.,.1,sg)*smoothstep(1.,.9,sg);float bd=smoothstep(1.55,1.6,e)*smoothstep(1.95,1.9,e);float on=step(idx,.78);vec3 hc=mix(vec3(.2,1.,.4),vec3(1.,.8,.2),idx/.78);
  col=mix(vec3(.2,.26,.3),hc*(1.5+.4*sin(uT*3.)),on*bd*gap);al=m*mix(.3,1.,bd*gap);}
 else{vec2 id=vec2(floor((a+3.1416)*12.),floor(e*5.));float fa=fract((a+3.1416)*12.),fe=fract(e*5.);float pr=smoothstep(.08,.16,fa)*smoothstep(.92,.84,fa)*smoothstep(.1,.2,fe)*smoothstep(.9,.8,fe)*step(.42,h21(id+uSeed));
  float tl=step(.55,fract(fe*8.))*step(.25,fa)*step(fa,.8)*.25;col=vec3(.93,.89,.8)*(1.-tl)*.8;al=m*pr;}
 gl_FragColor=vec4(col,al);}`;
const planets=PJ.map((p,i)=>{const g=GAL[p[1]],r=p[9]/16,w={t:p[0],g:p[1],d:p[2],u:SITE+p[3],when:p[6],guess:p[7],r,ring:p[10],hot:0,spin:.08+(i%4)*.05,lt:0,
  home:new THREE.Vector3(U.x+(p[4]-2024.6)*27,YG+PH,U.z+p[5]*.095),ph:i*1.7};
 const mat=new THREE.ShaderMaterial({uniforms:{uT:{value:0},uType:{value:p[8]},uSeed:{value:i*7.31+2},uHot:{value:0},uGal:{value:g.t},uOct:{value:5},uSun:{value:SUN}},vertexShader:PLANET_VS,fragmentShader:PLANET_FS,transparent:p[8]===4});
 w.mesh=new THREE.Mesh(new THREE.SphereGeometry(r,128,96),mat);w.mesh.rotation.z=(i%3-1)*.25;w.mat=mat;
 const atm=new THREE.Mesh(new THREE.SphereGeometry(r*1.28,64,48),ATM.clone());atm.material.uniforms.c.value.set(p[8]===6?'#5a9cff':g.c);w.atm=atm;
 w.group=new THREE.Group();w.group.add(w.mesh,atm);
 if(p[10]){const rm=new THREE.ShaderMaterial({uniforms:{uT:{value:0},uStyle:{value:p[10]},uSeed:{value:i},uGal:{value:g.t}},side:THREE.DoubleSide,transparent:true,depthWrite:false,toneMapped:false,
   vertexShader:`uniform float uR;varying vec3 vP;void main(){vP=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position*${(r).toFixed(3)},1.);}`,fragmentShader:RING_FS});
  const rg=new THREE.Mesh(new THREE.RingGeometry(1.3,2.2,160,4),rm);rg.rotation.x=-Math.PI/2+.35;rg.rotation.y=.2;w.group.add(rg);w.ringMat=rm}
 if(p[0]==='Thoughts'){w.moons=MOONS.map((m,k)=>{const mm=new THREE.Mesh(new THREE.SphereGeometry(.45+(k%3)*.12,48,32),new THREE.ShaderMaterial({uniforms:{uT:{value:0},uType:{value:11},uSeed:{value:k*3.7},uHot:{value:0},uGal:{value:4},uOct:{value:4},uSun:{value:SUN}},vertexShader:PLANET_VS,fragmentShader:PLANET_FS}));w.group.add(mm);return mm})}
 w.group.position.copy(w.home);uni.add(L1(w.group));w.mesh.userData.planet=w;return w});

/* a quasar: black core, blazing accretion disk, twin relativistic jets, and the deepest well on the sheet */
const QP=new THREE.Vector3(U.x-110,YG+16,U.z-80);
const quasar=new THREE.Group();quasar.position.copy(QP);uni.add(quasar);
const QUASAR={t:'Quasar',d:'The brightest thing out here. Behind it: who I am, more than you wanted to know.',u:SITE+'/about/',when:'',quasar:true,home:QP,r:9,group:quasar};
{const tilt=new THREE.Group();tilt.rotation.set(.5,0,.12);quasar.add(tilt);
 const core=new THREE.Mesh(new THREE.SphereGeometry(3.4,64,48),new THREE.MeshBasicMaterial({color:0x000000,fog:false}));core.userData.planet=QUASAR;tilt.add(core);QUASAR.mesh=core;
 const pr=new THREE.Mesh(new THREE.TorusGeometry(3.9,.16,16,200),new THREE.MeshBasicMaterial({color:new THREE.Color(1,.82,.55).multiplyScalar(3.5),toneMapped:false,fog:false}));pr.rotation.x=Math.PI/2;tilt.add(pr);
 const dm=new THREE.ShaderMaterial({uniforms:{uT:{value:0}},side:THREE.DoubleSide,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,
  vertexShader:`varying vec2 vP;void main(){vP=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:NOISE+`uniform float uT;varying vec2 vP;void main(){float r=length(vP),a=atan(vP.y,vP.x);float sp=fbm2(vec2(a*2.+log(r)*5.-uT*(9./r),r*.25+uT*.05)*1.6);
   float temp=clamp(3.2/(r-3.),0.,2.);vec3 c=mix(vec3(1.,.28,.05),vec3(1.,.92,.8),smoothstep(.15,1.1,temp));c=mix(c,vec3(.7,.85,1.),smoothstep(1.2,2.,temp));
   float dop=1.+.85*sin(a+.6);float I=pow(sp,2.)*1.35*smoothstep(26.,9.,r)*smoothstep(4.,5.,r)*dop*(.6+temp);gl_FragColor=vec4(c*I,1.);}`});
 const disk=new THREE.Mesh(new THREE.RingGeometry(4,26,256,12),dm);disk.rotation.x=-Math.PI/2;tilt.add(disk);QUASAR.disk=dm;
 const jm=new THREE.ShaderMaterial({uniforms:{uT:{value:0}},side:THREE.DoubleSide,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,
  vertexShader:`varying float vY;varying vec3 vn,vv;void main(){vY=uv.y;vn=normalize(normalMatrix*normal);vv=normalize(-(modelViewMatrix*vec4(position,1.)).xyz);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:`uniform float uT;varying float vY;varying vec3 vn,vv;void main(){float y=1.-vY;float edge=pow(abs(dot(vn,vv)),1.6);float knots=.55+.45*sin(y*55.-uT*7.);
   float I=exp(-y*2.4)*(.35+.65*knots)*edge*1.3;gl_FragColor=vec4(mix(vec3(.45,.75,1.),vec3(.9,.95,1.),exp(-y*6.))*I,1.);}`});
 for(const sgn of [1,-1]){const j=new THREE.Mesh(new THREE.CylinderGeometry(sgn>0?5:.35,sgn>0?.35:5,160,48,1,true),jm);j.position.y=sgn*82;tilt.add(j)}QUASAR.jet=jm;
 const c=document.createElement('canvas');c.width=c.height=256;const g=c.getContext('2d'),gr=g.createRadialGradient(128,128,0,128,128,128);gr.addColorStop(0,'rgba(255,240,220,1)');gr.addColorStop(.15,'rgba(255,190,120,.6)');gr.addColorStop(.5,'rgba(255,120,60,.12)');gr.addColorStop(1,'rgba(255,100,50,0)');g.fillStyle=gr;g.fillRect(0,0,256,256);
 const glow=new THREE.Sprite(new THREE.SpriteMaterial({map:new THREE.CanvasTexture(c),blending:THREE.AdditiveBlending,depthWrite:false,toneMapped:false}));glow.material.color.setScalar(.9);glow.scale.set(60,60,1);quasar.add(glow)}
L1(quasar);
/* the spacetime sheet: a real 3D rubber sheet that sinks under each world, and under your hand */
const NW=planets.length+1;
const sheetMat=new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,side:THREE.DoubleSide,extensions:{derivatives:true},
 uniforms:{uT:{value:0},uW:{value:Array.from({length:NW},()=>new THREE.Vector4())},uGC:{value:[...planets.map(p=>new THREE.Color(GAL[p.g].c)),new THREE.Color('#ff9a5a')]},uDrag:{value:new THREE.Vector4()},uCen:{value:U.clone()}},
 vertexShader:`uniform vec4 uW[${NW}];uniform vec4 uDrag;varying vec2 vXZ;varying float vD;
  void main(){vec4 wp=modelMatrix*vec4(position,1.);float d=0.;for(int i=0;i<${NW};i++){vec2 e=wp.xz-uW[i].xy;float R2=uW[i].z*uW[i].z;d+=uW[i].w*R2/(dot(e,e)+R2);}
   if(uDrag.z>.001){vec2 e=wp.xz-uDrag.xy;d+=uDrag.z*1.3*64./(dot(e,e)+64.);}
   vD=d;vXZ=wp.xz;wp.y-=d*5.;gl_Position=projectionMatrix*viewMatrix*wp;}`,
 fragmentShader:`uniform float uT;uniform vec4 uW[${NW}];uniform vec3 uGC[${NW}];uniform vec3 uCen;varying vec2 vXZ;varying float vD;
  void main(){vec2 q=vXZ;vec2 fw=fwidth(q)+1e-4;vec2 g1=abs(fract(q/3.+.5)-.5)*3.;float dl=min(g1.x/fw.x,g1.y/fw.y);vec2 g4=abs(fract(q/12.+.5)-.5)*12.;float dm=min(g4.x/fw.x,g4.y/fw.y);
   float line=(1.-smoothstep(0.,1.1,dl))*.22+(1.-smoothstep(0.,1.4,dm))*.5+exp(-dm*.5)*.12;
   vec3 c=vec3(.3,.9,1.);float bw=1e9;for(int i=0;i<${NW};i++){float dd=distance(q,uW[i].xy);if(dd<bw){bw=dd;c=uGC[i];}}
   float slow=1.-clamp(vD,0.,1.)*.8;
   float ph=exp(-g4.y/fw.y*.5)*smoothstep(.95,1.,fract(q.x/50.-uT*.18*slow+floor(q.y/12.+.5)*.37));
   float pv=exp(-g4.x/fw.x*.5)*smoothstep(.95,1.,fract(q.y/50.-uT*.14*slow+floor(q.x/12.+.5)*.53));
   float fade=smoothstep(190.,80.,length(q-uCen.xz));gl_FragColor=vec4(mix(vec3(.25,.75,.95),c,.35)*(line*(.07+vD*.7)+(ph+pv)*.9)*fade,1.);}`});
{const sh=new THREE.Mesh(new THREE.PlaneGeometry(400,280,440,310),sheetMat);sh.rotation.x=-Math.PI/2;sh.position.set(U.x,YG,U.z);uni.add(L1(sh))}
/* drifting asteroid debris */
{const g=new THREE.IcosahedronGeometry(1,2);const pos=g.attributes.position;const r=rng(77);for(let i=0;i<pos.count;i++){const v=new THREE.Vector3().fromBufferAttribute(pos,i);v.multiplyScalar(.75+n3j(v)*.5);pos.setXYZ(i,v.x,v.y,v.z)}g.computeVertexNormals();
 function n3j(v){return Math.sin(v.x*5.1+v.y*3.3)*.5+Math.sin(v.z*4.7+v.x*2.1)*.5}
 const am=new THREE.MeshStandardMaterial({color:0x3a3632,roughness:.9,metalness:.1,fog:false,emissive:0x0b0d12});const N=160,im=new THREE.InstancedMesh(g,am,N),o=new THREE.Object3D();
 for(let i=0;i<N;i++){o.position.set(U.x+(r()-.5)*170,YG+2+r()*26,U.z+(r()-.5)*110);o.rotation.set(r()*6,r()*6,r()*6);const s=.15+Math.pow(r(),3)*1.6;o.scale.set(s,s*(.6+r()*.5),s*(.7+r()*.4));o.updateMatrix();im.setMatrixAt(i,o.matrix)}
 uni.add(L1(im))}


/* ================= OUTSIDE: floating in the wild internet ================= */
/* the universe only shows through the doorway: a stencil disc marks the opening */
{const m=new THREE.MeshBasicMaterial({colorWrite:false,depthWrite:false,stencilWrite:true,stencilRef:1,stencilFunc:THREE.AlwaysStencilFunc,stencilZPass:THREE.ReplaceStencilOp});
 const d=new THREE.Mesh(new THREE.CircleGeometry(1.52,96),m);d.position.z=-.32;d.renderOrder=-100;portal.add(d)}
function uniStencil(on){uni.traverse(o=>{if(!o.material)return;for(const m of [].concat(o.material)){m.stencilWrite=on;m.stencilRef=1;m.stencilFunc=THREE.EqualStencilFunc;m.stencilFail=m.stencilZFail=m.stencilZPass=THREE.KeepStencilOp;m.needsUpdate=true}})}
const outside=new THREE.Group();bay.add(outside);
const notPortal=m=>{m.stencilWrite=true;m.stencilRef=1;m.stencilFunc=THREE.NotEqualStencilFunc;m.stencilZPass=THREE.KeepStencilOp;return m};
/* a floating slab of wall and a platform to stand on */
{const s=new THREE.Shape(),x0=-4.9,x1=4.9,y0=-3.05,y1=5.4,r=.5;s.moveTo(x0+r,y0);s.lineTo(x1-r,y0);s.quadraticCurveTo(x1,y0,x1,y0+r);s.lineTo(x1,y1-r);s.quadraticCurveTo(x1,y1,x1-r,y1);s.lineTo(x0+r,y1);s.quadraticCurveTo(x0,y1,x0,y1-r);s.lineTo(x0,y0+r);s.quadraticCurveTo(x0,y0,x0+r,y0);
 const h=new THREE.Path();h.absarc(0,0,2.5,0,Math.PI*2,true);s.holes.push(h);const w=shade(new THREE.Mesh(ext(s,.6,.08,3),M.wall));w.position.z=-.8;portal.add(w);FLOATSET.push(w);
 const pts=s.getPoints(64).map(p=>new THREE.Vector3(p.x,p.y,-.12));const ln=new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({color:new THREE.Color(.3,.9,1).multiplyScalar(2.5),toneMapped:false}));portal.add(ln);FLOATSET.push(ln)}
{const pf=shade(new THREE.Mesh(new RoundedBoxGeometry(7.6,.5,7.4,4,.12),M.dark));pf.position.set(0,-.25,2.7);bay.add(pf);FLOATSET.push(pf);
 const rim=new THREE.Mesh(new THREE.BoxGeometry(7.7,.04,7.5),new THREE.MeshBasicMaterial({color:new THREE.Color(.3,.9,1).multiplyScalar(2),toneMapped:false}));rim.position.set(0,-.08,2.7);bay.add(rim);FLOATSET.push(rim);
 for(const [x,z] of [[-3,0],[3,0],[-3,5.4],[3,5.4]]){const t=new THREE.Mesh(new THREE.CylinderGeometry(.35,.5,.3,32),M.steel);t.position.set(x,-.6,z);bay.add(t);FLOATSET.push(t);
  const g=new THREE.Mesh(new THREE.CircleGeometry(.3,32),new THREE.MeshBasicMaterial({color:new THREE.Color(.4,.95,1).multiplyScalar(4),toneMapped:false}));g.rotation.x=Math.PI/2;g.position.set(x,-.76,z);bay.add(g);FLOATSET.push(g)}}
/* your name, and what is through the door */
function neonGaps(txt,font,W,H,y,gapR){const c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d');g.font=font;g.textAlign='center';g.textBaseline='middle';g.fillStyle='#fff';g.fillText(txt,W/2,y);
 const w=W>>1,h=H>>1,m=document.createElement('canvas');m.width=w;m.height=h;const mg=m.getContext('2d');mg.drawImage(c,0,0,w,h);const D=mg.getImageData(0,0,w,h).data,A=new Uint8Array(w*h);for(let i=0;i<w*h;i++)A[i]=D[i*4+3]>110?1:0;
 const comp=new Int32Array(w*h).fill(-1);let nc=0;const st=[];for(let i=0;i<w*h;i++)if(A[i]&&comp[i]<0){comp[i]=nc;st.push(i);while(st.length){const q=st.pop(),x=q%w,yy=(q/w)|0;for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]]){const X=x+dx,Y=yy+dy;if(X<0||Y<0||X>=w||Y>=h)continue;const j=Y*w+X;if(A[j]&&comp[j]<0){comp[j]=nc;st.push(j)}}}nc++}
 /* thin to a skeleton (Zhang-Suen) to find where each tube ends */
 const S=A.slice(),nb=(x,y)=>[S[(y-1)*w+x],S[(y-1)*w+x+1],S[y*w+x+1],S[(y+1)*w+x+1],S[(y+1)*w+x],S[(y+1)*w+x-1],S[y*w+x-1],S[(y-1)*w+x-1]];
 for(let it=0;it<40;it++){let ch=false;for(const pass of [0,1]){const del=[];for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){if(!S[y*w+x])continue;const p=nb(x,y),B=p.reduce((a,b)=>a+b,0);if(B<2||B>6)continue;let T=0;for(let k=0;k<8;k++)if(!p[k]&&p[(k+1)%8])T++;if(T!==1)continue;
   if(pass===0?(p[0]*p[2]*p[4]===0&&p[2]*p[4]*p[6]===0):(p[0]*p[2]*p[6]===0&&p[0]*p[4]*p[6]===0))del.push(y*w+x)}for(const q of del)S[q]=0;if(del.length)ch=true}if(!ch)break}
 const R=Math.round(gapR*1.9/2);g.globalCompositeOperation='destination-out';
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){if(!S[y*w+x])continue;if(nb(x,y).reduce((a,b)=>a+b,0)!==1)continue;const me=comp[y*w+x];let near=false;
  for(let dy=-R;dy<=R&&!near;dy++)for(let dx=-R;dx<=R;dx++){if(dx*dx+dy*dy>R*R)continue;const X=x+dx,Y=y+dy;if(X<0||Y<0||X>=w||Y>=h)continue;const j=Y*w+X;if(A[j]&&comp[j]!==me){near=true;break}}
  if(near){g.beginPath();g.arc(x*2,y*2,gapR,0,7);g.fill()}}
 /* T-junctions: where three tube runs meet, stop the stem just short of the bar */
 const hs=gapR/2*1.25,on=(x,y)=>x>0&&y>0&&x<w-1&&y<h-1&&S[y*w+x],done=[];
 const trace=(bx,by,nx,ny)=>{let px=bx,py=by,cx=nx,cy=ny,n=1;for(;n<12;n++){let f=null;for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]]){const X=cx+dx,Y=cy+dy;if((X===px&&Y===py)||(Math.abs(X-bx)<=1&&Math.abs(Y-by)<=1))continue;if(on(X,Y)){f=[X,Y];break}}if(!f)break;px=cx;py=cy;cx=f[0];cy=f[1]}return{n,dx:cx-bx,dy:cy-by}};
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){if(!S[y*w+x])continue;const p=nb(x,y);if(p.reduce((a,b)=>a+b,0)<3)continue;if(done.some(([X,Y])=>Math.abs(X-x)<6&&Math.abs(Y-y)<6))continue;
  const br=[];for(const [dx,dy] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,-1],[1,-1],[-1,1]]){if(!on(x+dx,y+dy))continue;const t=trace(x,y,x+dx,y+dy);if(t.n>=6){const L=Math.hypot(t.dx,t.dy);if(!br.some(b=>b.ux*t.dx/L+b.uy*t.dy/L>.8))br.push({ux:t.dx/L,uy:t.dy/L})}}
  if(br.length<3)continue;done.push([x,y]);let best=null,bs=-9;for(let i=0;i<br.length;i++){let o=0;for(let j=0;j<br.length;j++)if(j!==i)o-=Math.abs(br[i].ux*br[j].ux+br[i].uy*br[j].uy);if(o>bs){bs=o;best=br[i]}}
  g.beginPath();g.arc((x+best.ux*hs*2)*2,(y+best.uy*hs*2)*2,hs*1.9,0,7);g.fill()}
 g.globalCompositeOperation='source-over';return c}
function signTex(lines,w,h){const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d');
 for(const [txt,fam,wt,size,y,col,blur] of lines){let sz=size;const mm=c.getContext('2d');mm.font=`${wt} ${sz}px "${fam}",system-ui,sans-serif`;const tw=mm.measureText(txt).width;if(tw>w*.92)sz=Math.floor(sz*w*.92/tw);
  const font=`${wt} ${sz}px "${fam}",system-ui,sans-serif`;const tube=neonGaps(txt,font,w,h,y,sz*.045);
  const tint=document.createElement('canvas');tint.width=w;tint.height=h;const tg=tint.getContext('2d');tg.drawImage(tube,0,0);tg.globalCompositeOperation='source-in';tg.fillStyle=col;tg.fillRect(0,0,w,h);
  g.shadowColor=col;g.shadowBlur=blur;g.drawImage(tint,0,0);g.shadowBlur=blur*.35;g.drawImage(tint,0,0);g.shadowBlur=0;g.globalAlpha=.4;g.drawImage(tube,0,0);g.globalAlpha=1}
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return t}
const signM=new THREE.ShaderMaterial({transparent:true,toneMapped:false,depthWrite:false,uniforms:{map:{value:null},uLo:{value:1},uHi:{value:1},uF:{value:1}},
 vertexShader:`varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`uniform sampler2D map;uniform float uLo,uHi,uF;varying vec2 vUv;void main(){vec4 c=texture2D(map,vUv);float k=(vUv.x>uLo&&vUv.x<uHi)?mix(.13,1.,uF):1.;gl_FragColor=vec4(c.rgb*1.05*k,c.a*mix(.55,1.,k));}`});
const sign=new THREE.Mesh(new THREE.PlaneGeometry(8.6,2.15),signM);sign.position.set(0,6.2,-.12);bay.add(sign);
const SIGNFONTS=[['Exo 2',800],['Bungee',400],['Tilt Neon',400],['Michroma',400],['Russo One',400],['Chakra Petch',700]];let signFont=0;
/* a stroke alphabet: each entry is one bent glass tube; [x0,y0,x1,y1] lines or ['arc',cx,cy,rx,ry,a0,a1] */
const GLY={C:{w:.8,s:[['arc',.44,.5,.42,.5,.62,5.66]]},H:{w:.72,s:[[0,0,0,1],[.72,0,.72,1],[.11,.5,.61,.5]]},A:{w:.82,s:[[0,0,.41,1],[.41,1,.82,0],[.21,.36,.61,.36]]},
 Y:{w:.82,s:[[0,1,.41,.5],[.82,1,.41,.5],[.41,.4,.41,0]]},T:{w:.78,s:[[0,1,.78,1],[.39,.88,.39,0]]},N:{w:.74,s:[[0,0,0,1],[.03,.97,.71,.03],[.74,0,.74,1]]},I:{w:.02,s:[[0,0,0,1]]},
 M:{w:.92,s:[[0,0,0,1],[.04,.97,.46,.3],[.46,.3,.88,.97],[.92,1,.92,0]]},' ':{w:.3,s:[]}};
const SIGN_TXT='CHAYTAN INMAN',SIGN_DRIPS=[];
function drawSign(){const W=2048,H=512,c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d');
 const gap=.22,lw=SIGN_TXT.split('').map(ch=>GLY[ch].w);const tot=lw.reduce((a,b)=>a+b,0)+gap*(SIGN_TXT.length-1);const k=Math.min(300,W*.9/tot),x0=(W-tot*k)/2,base=405,tw=k*.085;
 const P=(x,y)=>[x*k,base-y*k];let X=x0,lastLo=0,lastHi=1;SIGN_DRIPS.length=0;
 g.lineCap='round';g.lineJoin='round';const col='#38e8ff';
 SIGN_TXT.split('').forEach((ch,i)=>{const G=GLY[ch];if(i===SIGN_TXT.length-1)lastLo=(X-tw*1.5)/W;
  for(const st of G.s){const path=new Path2D();let ends;
   if(st[0]==='arc'){const [,cx,cy,rx,ry,a0,a1]=st;const n=48;for(let j=0;j<=n;j++){const a=a0+(a1-a0)*j/n;const [px,py]=P(cx+Math.cos(a)*rx,cy+Math.sin(a)*ry);j?path.lineTo(X+px,py):path.moveTo(X+px,py)}
    ends=[P(cx+Math.cos(a0)*rx,cy+Math.sin(a0)*ry),P(cx+Math.cos(a1)*rx,cy+Math.sin(a1)*ry)];SIGN_DRIPS.push([X+P(cx,0)[0],P(0,cy-ry)[1]])}
   else{const [ax,ay]=P(st[0],st[1]),[bx,by]=P(st[2],st[3]);path.moveTo(X+ax,ay);path.lineTo(X+bx,by);ends=[[ax,ay],[bx,by]];
    if(Math.min(st[1],st[3])<.06)SIGN_DRIPS.push([X+(st[1]<st[3]?ax:bx),Math.max(ay,by)])}
   /* a dark rim so a tube that crosses another reads as passing in front of it */
   g.shadowBlur=0;g.strokeStyle='rgba(2,6,10,.75)';g.lineWidth=tw*1.55;g.stroke(path);
   g.shadowColor=col;g.shadowBlur=42;g.strokeStyle=col;g.lineWidth=tw;g.stroke(path);g.shadowBlur=14;g.stroke(path);g.shadowBlur=0;
   g.strokeStyle='#9af4ff';g.lineWidth=tw*.55;g.stroke(path);g.strokeStyle='#f2ffff';g.lineWidth=tw*.2;g.stroke(path);
   for(const [ex,ey] of ends){const gr=g.createRadialGradient(X+ex,ey,0,X+ex,ey,tw*.75);gr.addColorStop(0,'rgba(255,255,255,.95)');gr.addColorStop(1,'rgba(120,240,255,0)');g.fillStyle=gr;g.beginPath();g.arc(X+ex,ey,tw*.75,0,7);g.fill()}}
  if(i===SIGN_TXT.length-1)lastHi=(X+G.w*k+tw*1.5)/W;X+=(G.w+gap)*k});
 if(signM.uniforms.map.value)signM.uniforms.map.value.dispose();const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;signM.uniforms.map.value=t;signM.uniforms.uLo.value=lastLo;signM.uniforms.uHi.value=lastHi;
 const sw=8.6,sh=2.15;SIGN_DRIPS.forEach(d=>{d[0]=(d[0]/W-.5)*sw;d[1]=sign.position.y+(.5-d[1]/H)*sh-.03})}
function setSignFont(i){signFont=i;const [fam,wt]=SIGNFONTS[i];(document.fonts?document.fonts.load(`${wt} 40px "${fam}"`):Promise.resolve()).then(drawSign,drawSign);document.querySelectorAll('[data-font]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.font===i)))}
document.querySelectorAll('[data-font]').forEach(b=>b.onclick=()=>setSignFont(+b.dataset.font));
setSignFont(+(location.hash.match(/font(\d)/)||[0,2])[1]);
/* the web itself: a vast graph of nodes and links, with traffic running along it */
const NET={};{const r=rng(31),N=320,pos=[],P=new Float32Array(N*3),col=new Float32Array(N*3);
 for(let i=0;i<N;i++){const th=r()*6.283,ph=Math.acos(r()*2-1),rad=28+r()*60;const v=new THREE.Vector3(Math.sin(ph)*Math.cos(th)*rad,Math.cos(ph)*rad*.7+4,Math.sin(ph)*Math.sin(th)*rad+6);pos.push(v);P.set([v.x,v.y,v.z],i*3);const c=new THREE.Color(r()<.7?0x5fd8ff:r()<.5?0xff4fae:0xffffff).multiplyScalar(1.5+r()*2);col.set([c.r,c.g,c.b],i*3)}
 const ng=new THREE.BufferGeometry();ng.setAttribute('position',new THREE.BufferAttribute(P,3));ng.setAttribute('color',new THREE.BufferAttribute(col,3));
 outside.add(new THREE.Points(ng,notPortal(new THREE.PointsMaterial({size:.35,vertexColors:true,toneMapped:false,fog:false,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}))));
 const E=[];for(let i=0;i<N;i++){const d=pos.map((v,j)=>[v.distanceToSquared(pos[i]),j]).sort((a,b)=>a[0]-b[0]);for(let k=1;k<=2;k++)E.push([i,d[k][1]])}
 const L=new Float32Array(E.length*6);E.forEach(([a,b],k)=>{L.set([pos[a].x,pos[a].y,pos[a].z,pos[b].x,pos[b].y,pos[b].z],k*6)});const lg=new THREE.BufferGeometry();lg.setAttribute('position',new THREE.BufferAttribute(L,3));
 outside.add(new THREE.LineSegments(lg,notPortal(new THREE.LineBasicMaterial({color:0x2d5a9a,transparent:true,opacity:.45,fog:false,blending:THREE.AdditiveBlending,depthWrite:false}))));
 const TN=120,TP=new Float32Array(TN*3),tg=new THREE.BufferGeometry();tg.setAttribute('position',new THREE.BufferAttribute(TP,3));
 outside.add(new THREE.Points(tg,notPortal(new THREE.PointsMaterial({size:.5,color:new THREE.Color(.6,1,1).multiplyScalar(3),toneMapped:false,fog:false,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending}))));
 Object.assign(NET,{pos,E,TP,tg,tr:Array.from({length:TN},()=>({e:Math.floor(r()*E.length),u:r(),v:.2+r()*.5}))})}
/* internet debris: invented headlines, popups and notifications that come at you and smash on the wall */
const FEED={"fetched": "2026-12-18", "quotes": [["TUCKER CARLSON", "I just think that that's insane.", "Dec 26, 2025", "on fears of 'radical Islam' in the US"], ["CANDACE OWENS", "Nick Fuentes is ironically, the Israel of the right", "Aug 13, 2025", "to Newsweek, on Nick Fuentes"], ["TUCKER CARLSON", "I love Candace Owens.", "Dec 2025", "on his show, amid the Owens–Fuentes feud"], ["JOE ROGAN", "unnecessary aggression by the United States government", "Mar 11, 2026", "calling the Iran war"], ["TUCKER CARLSON", "Shut up, b****. I don't take you seriously.", "Jun 2026", "responding to Trump's threats against Iran"], ["NICK FUENTES", "I disagree with everything she's doing right now.", "Sep 28, 2026", "on Candace Owens"], ["DONALD TRUMP", "The guy is just incompetent", "Dec 2025", "on Fed chair Jerome Powell"], ["RAY MADOFF", "This is like adding fuel to a fire", "Dec 9, 2026", "Boston College tax law professor, on how the US tax code compounds wealth inequality"], ["DANIELLE BUCK", "wants to trans our kids", "2026 midterms", "on War Room, about Texas Senate nominee James Talarico"], ["CLAUDIA SAHM", "If they end up doing a lot more cuts, then something has gone wrong.", "Dec 10, 2025", "economist, on the Fed easing into 2026"], ["MORGAN STANLEY STRATEGISTS", "With risk assets having cheapened, we embrace risk", "Nov 2026", "in their 2027 stock market outlook"], ["MICHAEL GERRARD", "we ain't seen nothing yet", "Sep 2026", "Columbia environmental law professor, on the EPA repealing power plant emission limits"], ["LEE ZELDIN", "The days of Biden and Obama working to destroy natural gas and coal are over", "Sep 14, 2026", "EPA administrator, repealing greenhouse gas limits on power plants"], ["ZEKE HAUSFATHER", "gobsmacking", "Dec 2026", "climate scientist, on November's global temperatures beating the prior record by 0.27C"], ["MARK ZUCKERBERG", "There's a lot of rhetoric that is filled with doom", "Sep 25, 2026", "to NBC News, rejecting calls for AI companies to slow down"], ["DARIO AMODEI", "We don't know how they work, right?", "Dec 13, 2026", "on 60 Minutes, about how AI models learn"], ["JENSEN HUANG", "a serious personal mistake", "Dec 10, 2026", "on his affair with a former Megaspeed executive US officials suspect of ties to Chinese intelligence"], ["SERGEY BRIN", "would've been a big mistake", "Dec 2025", "on staying retired instead of returning to work on Google's Gemini"], ["JENSEN HUANG", "poor judgment about security", "Dec 10, 2026", "apologizing to the House Intelligence Committee over Nvidia chips reaching China"]], "headlines": [["Fast Company", "Extreme wealth hits a new milestone during the cost-of-living crisis", "Dec 4, 2026"], ["NPR", "The world's billionaires are getting richer. What does that mean for everyone else?", "Dec 9, 2026"], ["Axios", "YouTube is winning the battle for the \"manosphere\"", "Dec 9, 2025"], ["UnHerd", "Joe Rogan is leading Trump's podcast bro exodus", "Dec 2, 2026"], ["Media Matters", "Podcast Wars: \"Traitor\" Tucker Carlson, \"evil\" Candace Owens, and \"pathetic\" Nick Fuentes", "Oct 9, 2026"], ["Erin in the Morning", "Trump Claims Democrats “Mutilize” Kids To “Make Them Transgender” In Ohio Rally For Jon Husted", "Oct 5, 2026"], ["Media Matters", "MAGA media: If Democrats take power in Congress, they will “trans your kids”", "Fall 2026"], ["Fortune", "Stock market correction? Whatever — Wall Street is bullish on 2027, and one chief investment officer sees the S&P 500 soaring 45% to 10,000", "Nov 21, 2026"], ["The Wealth Advisor", "Wall Street Sees Three Paths For Stocks In 2027. Morgan Stanley Likes The Boldest One.", "Nov 17, 2026"], ["Fast Company", "Jamie Dimon says these ‘dumb things’ in our current economy could point to another financial crisis", "Feb 24, 2026"], ["Carbon Brief", "Strongest El Niño on record could cost global economy $7tn, economists say", "Dec 2026"], ["NPR", "Trump's EPA repeals pollution limits on fossil fuel power plants", "Sep 15, 2026"], ["Copernicus", "November 2026 is the first month on record to exceed 2°C above pre-industrial levels", "Dec 9, 2026"], ["Bloomberg Law", "Zuckerberg Admits Meta Lacked AI Certainty on $200 Billion Bet", "Oct 13, 2026"], ["Fortune", "Google cofounder Sergey Brin said he was 'spiraling' before returning to work on Gemini—and staying retired 'would've been a big mistake'", "Dec 6, 2026"], ["Fortune", "Peter Thiel says Obama and Pope Leo are exploiting AI fears in his latest Antichrist lectures", "Oct 15, 2026"], ["AP", "Nvidia CEO Jensen Huang's apology does little to calm roiling anger on Capitol Hill", "Dec 10, 2026"], ["Fox News", "Residents told to stock up on 3 days' worth of food, toilet paper, cash amid AI-powered cyberattacks", "Dec 16, 2026"], ["PBS NewsHour", "Trump gets worst economic ratings ever in new poll as Americans worry about affordability", "Dec 17, 2026"]], "numbers": [["37%", "of assets held by top 1% · WIR 2026", "Dec 2025", "more than the bottom 50% combined"], ["3,302", "billionaires · UBS 2026", "Dec 2026", "first time the count passed 3,000"], ["+25.2%", "US billionaire wealth · UBS", "Dec 2026", "one-year rise, to $8.6 trillion"], ["10.8M", "views, Rogan election-misinfo eps · MMFA", "Jul–Sep 2026", "41% above his other episodes on average"], ["14.6B", "manosphere views · Reset Tech", "Aug 2026", "combined reach of the creators studied"], ["645", "anti-trans bills · Trans Legislation Tracker", "Feb 9, 2026", "3 passed, 17 failed so far, including bills carried over from 2025"], ["~400", "anti-LGBTQIA+ bills · ACLU", "Feb 2026", "active in state legislatures, including carryovers"], ["$180M+", "anti-trans political ads · Media Matters", "2026 midterms", "spent attacking Democratic candidates, though few voters rank trans issues as a priority"], ["$2T", "federal deficit, fiscal 2026", "FY2026", "the year's shortfall, as Dimon warns about debt"], ["8,423", "avg. S&P 500 target, end of 2027", "Dec 16, 2026", "13 Wall Street strategists, ~21% above the Dec 14 close"], ["20.92°C", "global sea surface temp · Copernicus", "Nov 2026", "record for November"], ["2.05°C", "above pre-industrial, Nov 2026 · Copernicus", "Dec 9, 2026", "first month on record past 2°C"]]};
const FEED_URL='https://raw.githubusercontent.com/chaytanc/chaytanc.github.io/wall-data/feed.json';
fetch(FEED_URL,{cache:'no-store'}).then(r=>r.ok?r.json():null).then(j=>{if(j&&j.quotes&&j.quotes.length>=3&&j.headlines&&j.headlines.length>=3){FEED.quotes=j.quotes;FEED.headlines=j.headlines;if(j.numbers&&j.numbers.length)FEED.numbers=j.numbers;FEED.fetched=j.fetched}}).catch(()=>{});
/* shuffle-bag: go through every item once before any repeats; today's items (age 0) go in twice */
const bags=new Map();const rpick=a=>{let b=bags.get(a);if(!b||!b.length){b=[];for(const x of a){b.push(x);if(x[x.length-1]===0&&a.length>1)b.push(x)}for(let i=b.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[b[i],b[j]]=[b[j],b[i]]}bags.set(a,b)}return b.pop()};
const DEBRIS=[['card'],['emoji','😂'],['card'],['num'],['card'],['emoji','😭'],['card'],['num'],['like','2.4k'],['card'],['num'],['card'],['pop','Your free trial has ended','Upgrade now'],['card']];
const tipOf=k=>k[0]==='card'?[k[2]+' \u00b7 '+k[3],k[1],'']:k[0]==='num'?[k[3],k[1]+' \u2014 '+k[2],k[4]]:k[0]==='pop'?['',k[1],'']:k[0]==='like'?['',k[1]+' likes','']:null;
const freshDeb=k=>k[0]==='card'?(h=>['card',h[1],h[0],h[2]])(rpick(FEED.headlines)):k[0]==='num'?(n=>['num',n[0],n[1],n[2],n[3]])(rpick(FEED.numbers)):k;
function face(g,cx,cy,R,kind){const gr=g.createRadialGradient(cx-R*.3,cy-R*.35,R*.1,cx,cy,R);gr.addColorStop(0,'#ffe680');gr.addColorStop(1,'#f5a623');g.fillStyle=gr;g.beginPath();g.arc(cx,cy,R,0,7);g.fill();g.lineWidth=R*.08;g.strokeStyle='#c77d10';g.stroke();
 const ink='#5a3200';g.fillStyle=ink;g.strokeStyle=ink;g.lineCap='round';
 if(kind==='lol'){g.lineWidth=R*.1;for(const s of [-1,1]){g.beginPath();g.moveTo(cx+s*R*.55,cy-R*.35);g.lineTo(cx+s*R*.25,cy-R*.22);g.lineTo(cx+s*R*.55,cy-R*.1);g.stroke()}
  g.beginPath();g.moveTo(cx-R*.55,cy+R*.1);g.quadraticCurveTo(cx,cy+R*.95,cx+R*.55,cy+R*.1);g.closePath();g.fill();g.fillStyle='#fff';g.fillRect(cx-R*.45,cy+R*.12,R*.9,R*.14);
  g.fillStyle='#5ab8ff';for(const s of [-1,1]){g.beginPath();g.ellipse(cx+s*R*.78,cy+R*.05,R*.13,R*.32,s*.3,0,7);g.fill()}}
 else if(kind==='heart'){g.fillStyle='#ff2d55';for(const s of [-1,1]){heart(g,cx+s*R*.38,cy-R*.2,R*.3)}g.lineWidth=R*.09;g.beginPath();g.arc(cx,cy+R*.15,R*.45,.2,Math.PI-.2);g.stroke()}
 else if(kind==='wow'){for(const s of [-1,1]){g.beginPath();g.ellipse(cx+s*R*.33,cy-R*.25,R*.11,R*.17,0,0,7);g.fill()}g.beginPath();g.ellipse(cx,cy+R*.42,R*.18,R*.24,0,0,7);g.fill()}
 else{g.lineWidth=R*.09;for(const s of [-1,1]){g.beginPath();g.arc(cx+s*R*.33,cy-R*.2,R*.1,0,7);g.fill()}g.beginPath();g.arc(cx,cy+R*.05,R*.5,.25,Math.PI-.25);g.stroke()}}
function heart(g,x,y,r){g.beginPath();g.moveTo(x,y+r*.9);g.bezierCurveTo(x-r*1.6,y-r*.2,x-r*.6,y-r*1.3,x,y-r*.45);g.bezierCurveTo(x+r*.6,y-r*1.3,x+r*1.6,y-r*.2,x,y+r*.9);g.fill()}
function thumb(g,x,y,k){g.save();g.translate(x,y);g.scale(k,k);g.fillStyle='#fff';g.beginPath();g.moveTo(-60,-5);g.lineTo(-20,-5);g.lineTo(5,-70);g.quadraticCurveTo(30,-80,30,-45);g.lineTo(22,-15);g.lineTo(60,-15);g.quadraticCurveTo(80,-12,74,12);g.lineTo(62,62);g.quadraticCurveTo(56,78,38,78);g.lineTo(-20,78);g.lineTo(-20,-5);g.closePath();g.fill();g.fillRect(-62,0,32,80);g.restore()}
function debrisTex([kind,a,b]){const c=document.createElement('canvas');c.width=512;c.height=kind==='badge'?256:['like','heart','emoji','num'].includes(kind)?512:kind==='card'?340:300;const g=c.getContext('2d'),W=c.width,H=c.height;
 const rr=(x,y,w,h,r)=>{g.beginPath();g.moveTo(x+r,y);g.arcTo(x+w,y,x+w,y+h,r);g.arcTo(x+w,y+h,x,y+h,r);g.arcTo(x,y+h,x,y,r);g.arcTo(x,y,x+w,y,r);g.closePath()};
 g.font='700 40px "Exo 2",system-ui,sans-serif';
 if(kind==='card'){g.font='700 34px "Tinos",serif';rr(6,6,W-12,H-12,18);g.fillStyle='#fbfcff';g.fill();g.fillStyle='#0b0d12';g.font='800 22px "Exo 2",system-ui,sans-serif';g.fillText((b||'THE WIRE').toUpperCase(),136,48);g.font='700 34px "Tinos",serif';g.fillStyle='#d42a2a';g.fillRect(28,30,90,22);g.fillStyle='#111';const words=a.split(' ');let line='',y=92;for(const w of words){if(g.measureText(line+w).width>450){g.fillText(line,28,y);line='';y+=38}line+=w+' '}g.fillText(line,28,y);g.fillStyle='#c3c8d2';for(let i=0;i<3;i++)g.fillRect(28,y+36+i*22,380-i*70,10)}
 else if(kind==='pop'){rr(6,6,W-12,H-12,20);g.fillStyle='#ffffff';g.fill();g.fillStyle='#222';g.fillText(a,34,90);g.font='500 30px "Exo 2",system-ui,sans-serif';g.fillStyle='#555';g.fillText('By continuing you agree to everything.',34,140);rr(34,190,220,64,12);g.fillStyle='#2a6df4';g.fill();g.fillStyle='#fff';g.font='700 30px "Exo 2",system-ui,sans-serif';g.fillText(b,52,232)}
 else if(kind==='cap'){rr(6,6,W-12,H-12,10);g.fillStyle='#f9f9f9';g.fill();g.strokeStyle='#bbb';g.lineWidth=4;g.strokeRect(40,110,64,64);g.fillStyle='#222';g.fillText(a,128,156)}
 else if(kind==='like'){rr(30,60,W-60,H-120,60);const gr=g.createLinearGradient(0,60,0,H-60);gr.addColorStop(0,'#3d8bff');gr.addColorStop(1,'#1f5fd6');g.fillStyle=gr;g.fill();thumb(g,175,250,1.35);g.fillStyle='#fff';g.font='800 92px "Exo 2",system-ui,sans-serif';g.fillText(a,290,290)}
 else if(kind==='heart'){g.fillStyle='#ff2d55';g.shadowColor='#ff2d55';g.shadowBlur=30;heart(g,W/2,H/2-30,150);g.shadowBlur=0;g.fillStyle='#fff';g.font='800 80px "Exo 2",system-ui,sans-serif';g.textAlign='center';g.fillText(a,W/2,H/2-20)}
 else if(kind==='emoji'){g.textAlign='center';g.textBaseline='middle';g.font='380px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';g.fillText(a,W/2,H/2+20)}
 else if(kind==='num'){g.textAlign='center';g.font='900 190px "Exo 2",system-ui,sans-serif';const col=['#6ffaff','#ff4fae','#ffd23f','#9cff6b'][a.length%4];g.shadowColor=col;g.shadowBlur=40;g.fillStyle=col;const fs=Math.min(190,190*420/Math.max(1,g.measureText(a).width));g.font=`900 ${fs}px "Exo 2",system-ui,sans-serif`;g.fillText(a,W/2,H/2+60);g.shadowBlur=0;g.fillStyle='#fff';g.globalAlpha=.85;g.fillText(a,W/2,H/2+60);g.globalAlpha=1;if(b){g.font='500 30px "Courier Prime",monospace';g.fillStyle='#cfd6dc';g.fillText(b,W/2,H/2+130)}}
 else if(kind==='badge'){g.fillStyle='#e8243c';rr(6,40,W-12,H-80,88);g.fill();g.fillStyle='#fff';g.font='800 96px "Exo 2",system-ui,sans-serif';g.textAlign='center';g.fillText(a,W/2,H/2+34)}
 else{rr(6,60,W-12,H-120,16);g.fillStyle='#1b2130';g.fill();g.strokeStyle='#4d6dff';g.lineWidth=4;g.stroke();g.fillStyle='#e8eeff';g.fillText(a,34,H/2+14)}
 const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;return [t,W/H]}
const DEB_FS=`uniform sampler2D map;uniform vec2 uRep;uniform float uChar,uBurn,uZap,uOp,uGain;varying vec2 vUv;
 float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
 float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
 float fb(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*n(p);p*=2.1;a*=.5;}return s;}
 void main(){vec4 c=texture2D(map,vUv*uRep);if(c.a<.05)discard;float f=fb(vUv*vec2(6.,3.5))+(1.-min(min(vUv.x,1.-vUv.x),min(vUv.y,1.-vUv.y))*2.)*.35;float b=uBurn*1.35;if(uBurn>0.&&f<b-.02)discard;
  float edge=(1.-smoothstep(b-.02,b+.07,f))*step(.001,uBurn);vec3 col=c.rgb*uGain;
  col=mix(col,mix(vec3(.04,.035,.03),vec3(.16,.11,.07),n(vUv*40.)),clamp(uChar*(.55+.6*fb(vUv*9.)),0.,1.));
  col=mix(col,vec3(.06,.04,.03),smoothstep(b+.22,b,f)*step(.001,uBurn));
  col+=vec3(1.,.42,.08)*edge*4.+vec3(.55,.9,1.)*uZap*2.5;gl_FragColor=vec4(col,c.a*uOp);}`;
const debris=[];{const r=rng(88);for(let i=0;i<14;i++){const kd=DEBRIS[i%DEBRIS.length];const fk=freshDeb(kd);const [tex,asp]=debrisTex(fk);const tip0=tipOf(fk);
 const m=new THREE.ShaderMaterial({uniforms:{map:{value:tex},uGain:{value:.85},uRep:{value:new THREE.Vector2(1,1)},uChar:{value:0},uBurn:{value:0},uZap:{value:0},uOp:{value:1}},side:THREE.DoubleSide,transparent:true,toneMapped:false,
  vertexShader:`varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,fragmentShader:DEB_FS});
 const sq=asp===1;const sz=(sq?1.1:.8)+r()*.9;const w=sz*asp*.6,h=sz*.6;const me=new THREE.Mesh(new THREE.PlaneGeometry(w,h),m);me.castShadow=true;outside.add(me);debris.push({me,kd,tip:tip0,u:m.uniforms,w,h,state:'wait',t:r()*6,v:new THREE.Vector3(),av:new THREE.Vector3(),r})}}
const WALLZ=-.16;const leafBox=new THREE.Box3();let swingNow=0;
/* what a flying object hits first: the open door, the portal membrane, the frame, or the wall */
function solidHit(p){if(swingNow>.05&&leafBox.containsPoint(p))return 'leaf';const r=Math.hypot(p.x,p.y-PC.y);
 if(r<1.56&&p.z<=.05)return swingNow>.3?'membrane':'leaf';if(r<2.8&&p.z<=.34){p.z=Math.max(p.z,.34);return 'frame'}if(p.z<=WALLZ&&onWall(p)){p.z=WALLZ+.02;return 'wall'}return null}
const onWall=p=>FLOAT?(Math.abs(p.x)<4.9&&p.y>PC.y-3.05&&p.y<PC.y+5.4):(p.y>0);
const onGround=p=>FLOAT?(Math.abs(p.x)<3.8&&p.z>-1.1&&p.z<6.4):true;
function launch(d){const r=d.r;if(d.kd&&(d.kd[0]==='card'||d.kd[0]==='num')){const fk=freshDeb(d.kd);d.tip=tipOf(fk);const [t2]=debrisTex(fk);d.u.map.value.dispose();d.u.map.value=t2}let tx,ty;do{tx=(r()-.5)*(FLOAT?9:13);ty=(FLOAT?PC.y-2.6:.8)+r()*(FLOAT?7.6:7.4)}while(Math.hypot(tx,ty-PC.y)<2.9);const tgt=new THREE.Vector3(tx,ty,WALLZ);
 const side=r()<.5?-1:1;const from=new THREE.Vector3(side*(10+r()*18),Math.max(1.5,PC.y+(r()-.25)*(FLOAT?18:9)),7+r()*24);d.me.position.copy(from);d.v.subVectors(tgt,from).normalize().multiplyScalar(5+r()*5);
 d.pass=r()<.38;if(d.pass){const fy=1+r()*10,ty2=Math.max(.8,fy+(r()-.5)*8),z0=1.5+r()*12;from.set(side*(16+r()*8),fy,z0);d.me.position.copy(from);const to=new THREE.Vector3(-side*(16+r()*8),ty2,Math.max(1.5,z0+(r()-.5)*10));d.v.subVectors(to,from).normalize().multiplyScalar(4+r()*5)}
 d.av.set((r()-.5)*5,(r()-.5)*5,(r()-.5)*5);d.me.scale.setScalar(1);d.u.uChar.value=0;d.u.uBurn.value=0;d.u.uZap.value=0;d.u.uOp.value=1;d.state='fly'}
function crash(d,hitAt){const me=d.me,u=d.u;const zap=hitAt==='membrane'||Math.random()<.62;d.fate=zap?'zap':'burn';d.state='fall';d.t=0;
 d.v.set(hitAt==='leaf'?-d.v.x*.25:d.v.x*.12,Math.max(0,d.v.y*.1),hitAt==='leaf'?d.v.z*.2:1.2+Math.random()*1.3);d.av.set((Math.random()-.5)*7,(Math.random()-.5)*7,(Math.random()-.5)*7);
 if(zap){zapArcs(me.position);burst(me.position,36,2);flash(me.position,0x9ff4ff,26);u.uZap.value=1}else{burst(me.position,30,1);flash(me.position,0xff7a2a,18);u.uBurn.value=.02}}
/* electric arcs for zaps */
const ARCN=12,ARCS=7,AP=new Float32Array(ARCN*ARCS*6),arcs=Array.from({length:ARCN},()=>({l:0,o:new THREE.Vector3(),d:new THREE.Vector3()}));let arcI=0;
const ag=new THREE.BufferGeometry();ag.setAttribute('position',new THREE.BufferAttribute(AP,3));
outside.add(new THREE.LineSegments(ag,new THREE.LineBasicMaterial({color:new THREE.Color(.6,.95,1).multiplyScalar(6),toneMapped:false,transparent:true,blending:THREE.AdditiveBlending,depthWrite:false})));
function zapArcs(p){for(let k=0;k<4;k++){const a=arcs[arcI=(arcI+1)%ARCN];a.l=.28+Math.random()*.15;a.o.copy(p);const an=Math.random()*6.283;a.d.set(Math.cos(an),Math.sin(an),.15).multiplyScalar(.7+Math.random()*1.1)}}
/* flash lights at impacts */
const flashes=[0,1,2].map(()=>{const l=new THREE.PointLight(0xffffff,0,7,1.8);outside.add(l);return l});let flI=0;
function flash(p,col,I){const l=flashes[flI=(flI+1)%3];l.position.copy(p).add(new THREE.Vector3(0,0,.6));l.color.set(col);l.intensity=I;l.userData.I=I}

/* word trains: a run of words from the reflections, flying nose to tail, that piles into the wall car by car */
const cars=[];const bodies=debris;
for(let i=0;i<48;i++){const c=document.createElement('canvas');c.width=1024;c.height=160;const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;
 const m=new THREE.ShaderMaterial({uniforms:{map:{value:t},uGain:{value:1.05},uRep:{value:new THREE.Vector2(1,1)},uChar:{value:0},uBurn:{value:0},uZap:{value:0},uOp:{value:1}},side:THREE.DoubleSide,transparent:true,toneMapped:false,depthWrite:false,
  vertexShader:`varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,fragmentShader:DEB_FS});
 const me=new THREE.Mesh(new THREE.PlaneGeometry(1,.3),m);me.visible=false;outside.add(me);const d={me,u:m.uniforms,cv:c,tex:t,w:1,h:.6,state:'wait',car:true,t:0,v:new THREE.Vector3(),av:new THREE.Vector3()};cars.push(d);bodies.push(d)}
const TRAIN_COLS=['#ffe9c2','#bff8ff','#ffd0ec','#d9ffc9'];
/* each train gets one typeface and one ink, like a line torn from a different page */
const CAR_STYLES=[['400 96px "Tinos"','#f1ebdd'],['italic 400 96px "Tinos"','#efe7d6'],['700 92px "Tinos"','#e9e4da'],['italic 400 84px "Libre Baskerville"','#efe6d2'],
 ['400 92px "Courier Prime"','#e6e2d6'],['400 88px "Special Elite"','#ece5d3'],
 ['600 120px "Caveat"','#dfe9f7'],['400 64px "Homemade Apple"','#f0ece4'],['400 120px "Reenie Beanie"','#e8f0ff']];
if(document.fonts)for(const [f] of CAR_STYLES)document.fonts.load(f.replace(/\d+px/,'40px')).catch(()=>{});
function setWord(d,word,cs){const g=d.cv.getContext('2d');g.clearRect(0,0,1024,160);g.font=cs[0];const w=Math.min(1010,g.measureText(word).width+40);
 g.textBaseline='middle';g.lineJoin='round';g.lineWidth=10;g.strokeStyle='rgba(6,8,12,.7)';g.strokeText(word,20,84);
 g.shadowColor='rgba(0,0,0,.6)';g.shadowBlur=10;g.shadowOffsetY=4;g.fillStyle=cs[1];g.fillText(word,20,84);g.shadowColor='transparent';
 d.tex.needsUpdate=true;d.u.uRep.value.set(w/1024,1);const ww=w/1024*3.8;d.me.scale.set(ww,1.9,1);d.w=ww;d.h=.5}
const trains=[];let trainT=1.5;window.__lt=()=>launchTrain();
let tipQ=null;function launchTrain(){const free=cars.filter(c=>c.state==='wait'&&!c.busy);const q=rpick(FEED.quotes);tipQ=q;const sent=['['+q[0]+']:'].concat(('“'+q[1]+'”').split(' '));
 if(free.length<sent.length)return;const n=sent.length;const words=sent;const col=CAR_STYLES[Math.floor(Math.random()*CAR_STYLES.length)];
 let tx,ty;do{tx=(Math.random()-.5)*12;ty=.9+Math.random()*7}while(Math.hypot(tx,ty-PC.y)<3.1);const tgt=new THREE.Vector3(tx,ty,WALLZ);
 const side=Math.random()<.5?-1:1;const from=new THREE.Vector3(side*(16+Math.random()*16),Math.max(2,PC.y+(Math.random()-.2)*10),12+Math.random()*24);
 const pass=Math.random()<.4;if(pass){const z0=1.5+Math.random()*10,y0=1+Math.random()*10;from.set(side*(20+Math.random()*6),y0,z0);tgt.set(-side*(20+Math.random()*6),Math.max(1,y0+(Math.random()-.5)*7),Math.max(1.5,z0+(Math.random()-.5)*8))}
 const dir=new THREE.Vector3().subVectors(tgt,from),len=dir.length();if(dir.x>0)words.reverse();const perp=new THREE.Vector3().crossVectors(dir,new THREE.Vector3(0,1,0)).normalize();
 const tc=words.map((w,k)=>{const d=free[k];d.busy=true;setWord(d,w,col);d.u.uChar.value=0;d.u.uBurn.value=0;d.u.uZap.value=0;d.u.uOp.value=1;d.me.scale.y=1;d.state='train';d.me.visible=false;return d});
 {const TR={tip:[tipQ[0]+' \u00b7 '+tipQ[2],'\u201c'+tipQ[1]+'\u201d',tipQ[3]],cars:tc,s:0,len,from,tgt,dir,perp,amp:1.5+Math.random()*2.5,ph:Math.random()*6.28,pass,yaw:(Math.random()-.5)*1.1,speed:3.6+Math.random()*2.2,gaps:tc.map(c=>c.w+.08)};tc.forEach(c=>c.tr=TR);trains.push(TR)}}
const TPOS=new THREE.Vector3(),TNEXT=new THREE.Vector3(),TX=new THREE.Vector3(),TY=new THREE.Vector3(),TZ=new THREE.Vector3(),TM=new THREE.Matrix4();
function trainPoint(tr,s,out){const k=Math.max(0,Math.min(1,s));out.copy(tr.from).addScaledVector(tr.dir,k);const fall=Math.pow(1-k,.8);out.addScaledVector(tr.perp,Math.sin(k*Math.PI*2.4+tr.ph)*tr.amp*fall);out.y+=Math.sin(k*Math.PI*3.1+tr.ph*1.7)*tr.amp*.4*fall;return out}
function trainTick(dt){trainT-=dt;if(trainT<=0){launchTrain();trainT=3.2+Math.random()*3.5}
 for(let i=trains.length-1;i>=0;i--){const tr=trains[i];if(tr===heldTr)continue;tr.s+=tr.speed*dt/tr.len;let back=0,alive=0;
  tr.cars.forEach((d,k)=>{back+=k?(tr.gaps[k-1]+tr.gaps[k])/2:0;if(d.state!=='train'){if(d.state!=='wait')alive++;return}alive++;const sk=tr.s-back/tr.len;if(sk<0){d.me.visible=false;return}d.me.visible=true;
   trainPoint(tr,sk,TPOS);trainPoint(tr,sk+.01,TNEXT);d.v.subVectors(TNEXT,TPOS).normalize().multiplyScalar(tr.speed);d.me.position.copy(TPOS);
   TX.copy(d.v).normalize();if(TX.x<0)TX.negate();TZ.subVectors(C.position,TPOS).normalize().multiplyScalar(.25);TZ.x+=Math.sin(tr.yaw);TZ.z+=Math.cos(tr.yaw);TZ.normalize();TY.crossVectors(TZ,TX).normalize();TZ.crossVectors(TX,TY);TM.makeBasis(TX,TY,TZ);d.me.quaternion.setFromRotationMatrix(TM);
   if(tr.pass){if(sk>=1){d.state='wait';d.me.visible=false;d.busy=false}return}
   const hitAt=sk>=1?'wall':solidHit(d.me.position);if(hitAt){if(sk>=1){d.me.position.copy(tr.tgt);d.me.position.x+=(Math.random()-.5)*.5;d.me.position.y+=(Math.random()-.5)*.4;d.me.position.z=WALLZ+.02}crash(d,hitAt);d.busy=false}});
  if(!alive){tr.cars.forEach(d=>d.busy=false);trains.splice(i,1)}}}

const SPN=2400,SP=new Float32Array(SPN*3),SC=new Float32Array(SPN*3),sparks=Array.from({length:SPN},()=>({l:0,v:new THREE.Vector3(),p:new THREE.Vector3()}));let spI=0;
const sg2=new THREE.BufferGeometry();sg2.setAttribute('position',new THREE.BufferAttribute(SP,3));sg2.setAttribute('color',new THREE.BufferAttribute(SC,3));
outside.add(new THREE.Points(sg2,new THREE.PointsMaterial({size:.08,vertexColors:true,toneMapped:false,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending})));
function burst(p,n,type){const r=Math.random;for(let i=0;i<n;i++){const s=sparks[spI=(spI+1)%SPN];s.p.copy(p);s.type=type===true?1:type===false?2:type;
 if(s.type===1){s.v.set((r()-.5)*5,(r()-.1)*5,r()*4+.5);s.l=.6+r()*1.}else if(s.type===2){s.v.set((r()-.5)*9,(r()-.3)*7,r()*4+1);s.l=.2+r()*.35}else if(s.type===3){s.v.set((r()-.5)*.6,.6+r()*1.4,(r()-.5)*.6);s.l=.5+r()*.8}else{s.v.set((r()-.5)*1.5,r()*1.2,(r()-.5)*1.5);s.l=.8+r()*.8}s.l0=s.l}}
/* comets: some streak past, some hit */
const comets=[];{for(let i=0;i<4;i++){const n=48,g=new THREE.BufferGeometry(),P=new Float32Array(n*3),Cc=new Float32Array(n*3);g.setAttribute('position',new THREE.BufferAttribute(P,3));g.setAttribute('color',new THREE.BufferAttribute(Cc,3));
 const line=new THREE.Line(g,notPortal(new THREE.LineBasicMaterial({vertexColors:true,toneMapped:false,transparent:true,blending:THREE.AdditiveBlending,depthWrite:false,fog:false})));outside.add(line);
 const head=new THREE.Mesh(new THREE.SphereGeometry(.16,16,12),new THREE.MeshBasicMaterial({color:new THREE.Color(1,.9,.7).multiplyScalar(8),toneMapped:false}));outside.add(head);
 comets.push({g,P,Cc,n,head,hist:[],v:new THREE.Vector3(),t:Math.random()*5,on:false,hit:false,col:new THREE.Color(i%2?0x7ff3ff:0xffa060)})}}
function launchComet(c){const r=Math.random;c.hit=r()<.5;const side=r()<.5?-1:1;const from=new THREE.Vector3(side*(30+r()*20),PC.y+8+r()*14,-4+r()*30);
 const tgt=c.hit?new THREE.Vector3((r()-.5)*8,Math.max(1,PC.y+(r()-.3)*6),-.1):new THREE.Vector3(-side*40,PC.y-6+r()*10,r()*20);if(c.hit&&Math.hypot(tgt.x,tgt.y-PC.y)<3)tgt.x=3.6*Math.sign(tgt.x||1);
 c.head.position.copy(from);c.v.subVectors(tgt,from).normalize().multiplyScalar(18+r()*10);c.hist=[];c.on=true}
const DRN=6,dripM=new THREE.InstancedMesh(new THREE.SphereGeometry(.016,12,8),new THREE.MeshBasicMaterial({color:new THREE.Color(.55,.95,1).multiplyScalar(1.8),toneMapped:false}),DRN);outside.add(dripM);
const drips=Array.from({length:DRN},()=>({st:'idle',t:2+Math.random()*10,p:new THREE.Vector3(),vy:0,g:0,land:0}));const DM=new THREE.Object3D();
/* what a drop falling at x hits first: the top of the door collar, or the floor */
const COLR=2.78;const dripLand=x=>Math.abs(x)<COLR?PC.y+Math.sqrt(COLR*COLR-x*x):0;
const RPN=8,ripM=new THREE.Mesh(new THREE.RingGeometry(.8,1,48),new THREE.MeshBasicMaterial({color:0x9fdfff,transparent:true,opacity:0,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false}));
const rips=Array.from({length:RPN},()=>{const m=ripM.clone();m.material=ripM.material.clone();m.rotation.x=-Math.PI/2;m.visible=false;outside.add(m);return{m,t:1}});let ripI=0;
const SPL=24,splM=new THREE.InstancedMesh(new THREE.SphereGeometry(.006,6,4),dripM.material,SPL);outside.add(splM);
const spl=Array.from({length:SPL},()=>({on:false,p:new THREE.Vector3(),v:new THREE.Vector3(),fl:0}));let splI=0;
function splash(p,floor){const n=floor?3:2;for(let k=0;k<n;k++){const s=spl[splI=(splI+1)%SPL],a=Math.random()*6.28,sp=.25+Math.random()*.45;s.on=true;s.p.copy(p);s.v.set(Math.cos(a)*sp,.6+Math.random()*.7,Math.sin(a)*sp*.6);s.fl=p.y}
 if(floor){const r=rips[ripI=(ripI+1)%RPN];r.t=0;r.m.position.set(p.x,.004,p.z);r.m.visible=true}}
function dripTick(dt){for(let i=0;i<DRN;i++){const d=drips[i];
 if(d.st==='idle'){d.t-=dt;DM.position.set(0,-50,0);DM.scale.setScalar(0);if(d.t<=0&&SIGN_DRIPS.length){const s0=SIGN_DRIPS[Math.floor(Math.random()*SIGN_DRIPS.length)];d.p.set(s0[0]+(Math.random()-.5)*.04,s0[1],-.05);d.land=dripLand(d.p.x);d.st='grow';d.g=0;d.t=2.5+Math.random()*3}}
 else if(d.st==='grow'){d.g+=dt/d.t;const k=Math.min(1,d.g);DM.position.set(d.p.x,d.p.y-k*.018,d.p.z);DM.scale.set(.5+k*.5,.5+k*.8,.5+k*.5);if(d.g>=1){d.st='fall';d.vy=0}}
 else{d.vy-=9.8*dt;d.p.y+=d.vy*dt;DM.position.copy(d.p);DM.scale.set(.8,Math.min(3,1+Math.abs(d.vy)*.18),.8);
  if(d.p.y<=d.land){d.p.y=d.land;splash(d.p,d.land===0);d.st='idle';d.t=4+Math.random()*9}}
 DM.updateMatrix();dripM.setMatrixAt(i,DM.matrix)}dripM.instanceMatrix.needsUpdate=true;
 for(let i=0;i<SPL;i++){const s=spl[i];if(s.on){s.v.y-=9.8*dt;s.p.addScaledVector(s.v,dt);if(s.p.y<s.fl-.05||s.p.y<0)s.on=false}DM.position.copy(s.on?s.p:TPOS.set(0,-50,0));DM.scale.setScalar(s.on?1:0);DM.updateMatrix();splM.setMatrixAt(i,DM.matrix)}splM.instanceMatrix.needsUpdate=true;
 for(const r of rips){if(!r.m.visible)continue;r.t+=dt/.9;const k=Math.min(1,r.t);r.m.scale.setScalar(.02+k*.22);r.m.material.opacity=.35*(1-k)*(1-k);if(k>=1)r.m.visible=false}}
const FAST=+((location.hash.match(/fast(\d+)/)||[0,/fast/.test(location.hash)?25:1])[1]);let ptrIn=false,heldD=null,heldTr=null,heldB=null,px=0,py=0;
const tipEl=document.createElement('div');tipEl.className='lab';tipEl.id='tip';tipEl.innerHTML='<i></i><span><b></b><em></em><small></small></span>';tipEl.querySelector('em').style.fontStyle='normal';document.getElementById('labs').append(tipEl);
addEventListener('pointermove',e=>{px=e.clientX;py=e.clientY});
function showTip(t){if(!t){tipEl.classList.remove('on');return}tipEl.querySelector('b').textContent=t[0]||'';tipEl.querySelector('b').style.display=t[0]?'block':'none';tipEl.querySelector('em').textContent=t[1];const sm=tipEl.querySelector('small');sm.textContent=t[2]||'';sm.style.display=t[2]?'block':'none';
 const w=tipEl.offsetWidth||300,x=px+18+w>innerWidth?px-18-w:px+18;tipEl.style.transform=`translate(${x}px,${Math.min(py+14,innerHeight-tipEl.offsetHeight-8)}px)`;tipEl.classList.add('on')}
function hoverHold(){heldD=heldTr=null;let hb=null;
 if(ptrIn&&mode==='bay'){const cand=bodies.filter(d=>d.me.visible&&(d.state==='fly'||d.state==='train')&&!(d.kd&&d.kd[0]==='emoji'));ray.setFromCamera(mouse,C);const h=ray.intersectObjects(cand.map(d=>d.me),false)[0];
  if(h){hb=cand.find(x=>x.me===h.object);if(hb.state==='train')heldTr=hb.tr;else heldD=hb}}
 if(hb!==heldB){if(heldB)heldB.u.uGain.value=heldB.g0;if(hb){if(hb.g0===undefined)hb.g0=hb.u.uGain.value;hb.u.uGain.value=hb.g0*1.3}heldB=hb;cv.style.cursor=hb?'default':cv.style.cursor}
 showTip(hb?(hb.tr?hb.tr.tip:hb.tip):null)}
window.__held=()=>heldTr?"train":heldD?"card":"";
function outsideTick(dt,t){if(!bay.visible)return;dt*=FAST;dripTick(dt);hoverHold();
 const tmpV=new THREE.Vector3();
 trainTick(dt);
 for(const d of bodies){const me=d.me,u=d.u;if(d.state==='wait'){me.visible=false;if(d.car)continue;d.t-=dt;if(d.t<=0)launch(d);continue}if(d.state==='train')continue;me.visible=true;
  if(d===heldD)continue;
  if(d.state==='fly'){me.position.addScaledVector(d.v,dt);me.rotation.x+=d.av.x*dt;me.rotation.y+=d.av.y*dt;me.rotation.z+=d.av.z*dt;
   if(d.pass){if(Math.abs(me.position.x)>26){d.state='wait';d.t=Math.random()*3}continue}
   const hitAt=solidHit(me.position);
   if(hitAt)crash(d,hitAt);
   else if(me.position.z<-8||me.position.y<-30){d.state='wait';d.t=Math.random()*2}continue}
  if(d.state==='fall'){d.t+=dt;d.v.y-=9.8*dt;d.v.multiplyScalar(1-.25*dt);me.position.addScaledVector(d.v,dt);me.rotation.x+=d.av.x*dt;me.rotation.y+=d.av.y*dt;me.rotation.z+=d.av.z*dt;
   if(me.position.z<WALLZ+.03){me.position.z=WALLZ+.03;d.v.z=Math.abs(d.v.z)*.4}
   if(d.fate==='zap'){u.uZap.value=Math.max(0,1-d.t*5)*(Math.random()<.5?1:.3);u.uChar.value=Math.min(1,d.t*4)}
   else{u.uBurn.value=Math.min(1,.02+d.t*.62);u.uChar.value=Math.min(1,d.t*1.4);
    for(let k=0;k<3;k++){tmpV.set((Math.random()-.5)*d.w,(Math.random()-.5)*d.h,0);me.localToWorld(tmpV);burst(tmpV,1,3)}if(Math.random()<.3){tmpV.set(0,0,0);me.localToWorld(tmpV);burst(tmpV,1,4)}
    if(u.uBurn.value>=1){me.visible=false;d.state='wait';d.t=.5+Math.random()*2;d.busy=false;continue}}
   const lowest=me.position.y-Math.max(d.w,d.h)*.5*Math.abs(Math.cos(me.rotation.x))*.2;
   if(me.position.y<=.03&&onGround(me.position)){me.position.y=.03;me.rotation.set(-Math.PI/2,0,me.rotation.z);d.state='dead';d.t=d.fate==='zap'?1.2+Math.random()*1.5:0;burst(me.position,8,4)}
   else if(me.position.y<-30){d.state='wait';d.t=Math.random()*2;d.busy=false}continue}
  if(d.state==='dead'){d.t-=dt;if(d.t<0){u.uOp.value=Math.max(0,u.uOp.value-dt*1.5);if(u.uOp.value<=0){d.state='wait';d.t=Math.random()*2;d.busy=false}}}}
 for(let k=0;k<ARCN;k++){const a=arcs[k];for(let j=0;j<ARCS;j++){const o=(k*ARCS+j)*6;if(a.l<=0){AP.fill(0,o,o+6);AP[o+1]=AP[o+4]=-999;continue}
   const t0=j/ARCS,t1=(j+1)/ARCS,jit=()=>(Math.random()-.5)*.35;AP.set([a.o.x+a.d.x*t0+(j?jit():0),a.o.y+a.d.y*t0+(j?jit():0),a.o.z+a.d.z*t0,a.o.x+a.d.x*t1+jit(),a.o.y+a.d.y*t1+jit(),a.o.z+a.d.z*t1],o)}a.l-=dt}
 ag.attributes.position.needsUpdate=true;
 for(const l of flashes){l.intensity*=Math.pow(.02,dt)}
 for(const c of comets){if(!c.on){c.t-=dt;if(c.t<=0)launchComet(c);c.head.visible=false;c.g.setDrawRange(0,0);continue}c.head.visible=true;c.head.position.addScaledVector(c.v,dt);c.hist.unshift(c.head.position.clone());if(c.hist.length>c.n)c.hist.pop();
  c.hist.forEach((p,k)=>{c.P.set([p.x,p.y,p.z],k*3);const f=Math.pow(1-k/c.n,2)*4;c.Cc.set([c.col.r*f,c.col.g*f,c.col.b*f],k*3)});c.g.setDrawRange(0,c.hist.length);c.g.attributes.position.needsUpdate=c.g.attributes.color.needsUpdate=true;
  if(solidHit(c.head.position)){burst(c.head.position,220,1);for(let k=0;k<60;k++)burst(c.head.position,1,3);flash(c.head.position,0xff8a3a,40);c.on=false;c.t=1.5+Math.random()*4}else if(c.head.position.length()>90){c.on=false;c.t=Math.random()*3}}
 for(let i=0;i<SPN;i++){const s=sparks[i];if(s.l>0){s.l-=dt;const f0=Math.max(0,s.l/s.l0);
   if(s.type===3){s.v.y+=1.8*dt;s.v.x+=(Math.random()-.5)*3*dt;s.p.addScaledVector(s.v,dt);const f=f0*2.2;SC.set([f*1.,f*(.25+.55*f0),f*.08],i*3)}
   else if(s.type===4){s.v.y-=2.5*dt;s.p.addScaledVector(s.v,dt);const f=f0*.35;SC.set([f,f*.5,f*.3],i*3)}
   else{s.v.y-=6*dt;s.p.addScaledVector(s.v,dt);const f=f0*3;SC.set(s.type===2?[f*.6,f*.95,f]:[f,f*.6,f*.2],i*3)}
   if(s.p.y<0&&!FLOAT){s.p.y=0;s.v.y*=-.3}SP.set([s.p.x,s.p.y,s.p.z],i*3)}else SP.set([0,-999,0],i*3)}
 sg2.attributes.position.needsUpdate=sg2.attributes.color.needsUpdate=true;
 const {E,pos,TP,tg,tr}=NET;tr.forEach((q,k)=>{q.u+=q.v*dt;if(q.u>1){q.u=0;q.e=Math.floor(Math.random()*E.length)}const [a,b]=E[q.e];TP.set([pos[a].x+(pos[b].x-pos[a].x)*q.u,pos[a].y+(pos[b].y-pos[a].y)*q.u,pos[a].z+(pos[b].z-pos[a].z)*q.u],k*3)});tg.attributes.position.needsUpdate=true}
/* the setting toggle: floating in the internet, or the original floor */
let FLOAT=/float/.test(location.hash);
function setSetting(f){FLOAT=f;FLOORSET.forEach(o=>o.visible=!f);FLOATSET.forEach(o=>o.visible=f);FOG.density=f?.012:.045;document.querySelectorAll('[data-set]').forEach(b=>b.setAttribute('aria-pressed',String((b.dataset.set==='float')===f)))}
document.querySelectorAll('[data-set]').forEach(b=>b.onclick=()=>setSetting(b.dataset.set==='float'));
/* ================= post: lensing, warp, wormhole, bloom ================= */
const LN=NW+1;/* planets, quasar, and your hand */
const lens=new ShaderPass({uniforms:{tDiffuse:{value:null},uL:{value:Array.from({length:LN},()=>new THREE.Vector4())},uAsp:{value:1},uWarp:{value:0},uTun:{value:0},uFlash:{value:0},uT:{value:0},uLensK:{value:0}},
 vertexShader:`varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`uniform sampler2D tDiffuse;uniform vec4 uL[${LN}];uniform float uAsp,uWarp,uTun,uFlash,uT,uLensK;varying vec2 vUv;
 float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
 void main(){vec2 uv=vUv;vec2 off=vec2(0);
  for(int i=0;i<${LN};i++){vec4 L=uL[i];if(L.w<=0.)continue;vec2 d=uv-L.xy;d.x*=uAsp;float r=length(d),R=L.z;if(r>R*1.04){vec2 o=normalize(d)*L.w*uLensK*.07*R*R/r*smoothstep(R*3.5,R*1.25,r);o.x/=uAsp;off+=o;}}
  vec2 c=uv-.5;c.x*=uAsp;float r=length(c);
  vec2 w=uv-off;w=.5+(w-.5)*(1.-uWarp*.5*smoothstep(0.,.9,r))*(1.+uWarp*.15);
  float ca=length(off)*.35+uWarp*.018+uTun*.03;
  vec3 col=vec3(texture2D(tDiffuse,w+(w-.5)*ca).r,texture2D(tDiffuse,w).g,texture2D(tDiffuse,w-(w-.5)*ca).b);
  if(uTun>.001){float a=atan(c.y,c.x)/6.2832+.5;float z=.18/max(r,.015)+uT*(1.5+uTun*9.);
   float lane=floor(a*160.);float s=h(vec2(lane,7.));float dash=smoothstep(.9,1.,fract(z*.35+s*13.))*step(.45,s);
   vec3 sc=mix(vec3(.3,.95,1.),mix(vec3(.85,.35,1.),vec3(1.,.75,.4),step(.8,s)),step(.65,s));
   float wall=(.5+.5*sin(z*5.+a*6.2832*3.))*.08;
   vec3 tun=sc*dash*2.4*smoothstep(.02,.25,r)+vec3(.15,.45,.6)*wall+vec3(1.)*exp(-r*9.)*2.5;
   col=mix(col,col*.25,uTun*.8)+tun*uTun;}
  col+=uFlash;gl_FragColor=vec4(col,1.);}`});
const comp=new EffectComposer(R,new THREE.WebGLRenderTarget(innerWidth*R.getPixelRatio(),innerHeight*R.getPixelRatio(),{type:THREE.HalfFloatType,stencilBuffer:true}));comp.addPass(new RenderPass(S,C));comp.addPass(lens);const bloom=new UnrealBloomPass(new THREE.Vector2(innerWidth,innerHeight),.65,.5,.9);comp.addPass(bloom);comp.addPass(new OutputPass());

/* ================= state & interaction ================= */
let mode='bay',doorT=/open/.test(location.hash)?1:0,doorP=doorT,hatchOpen=0,hatchP=0,focus=null,hover=null;
const mouse=new THREE.Vector2(),par=new THREE.Vector2(),ray=new THREE.Raycaster();ray.layers.enableAll();
const BAYCAM={p:new THREE.Vector3(4.6,3.3,17.5),t:new THREE.Vector3(.3,3.35,.5)};
const view={x:U.x-4,z:U.z+4,zoom:1.35,tx:null,tz:null,tzoom:null};
const uniCam=()=>{const z=view.zoom;return{p:new THREE.Vector3(view.x,YG+40*z,view.z+48*z),t:new THREE.Vector3(view.x,YG+2,view.z)}};
const camP=BAYCAM.p.clone(),camT=BAYCAM.t.clone();
const drag={on:false,k:0,x:0,z:0,lx:0,ly:0,moved:0,timeSlow:0};
const sheetPlane=new THREE.Plane(new THREE.Vector3(0,1,0),-YG);
const sheetHit=(cx,cy)=>{ray.setFromCamera(new THREE.Vector2(cx/innerWidth*2-1,-(cy/innerHeight)*2+1),C);const v=new THREE.Vector3();return ray.ray.intersectPlane(sheetPlane,v)?v:null};
function setMode(m){mode=m;B.dataset.mode=m}
setMode('bay');
const ease=x=>x<.5?4*x*x*x:1-(-2*x+2)**3/2;
const tween=(ms,f)=>new Promise(r=>{if(reduce){f(1);return r()}const t0=performance.now();const st=n=>{const e=Math.min(1,Math.max(0,(n-t0)/ms));f(e);e<1?requestAnimationFrame(st):r()};requestAnimationFrame(st)});
function toggleDoor(){if(mode!=='bay')return;doorT=doorT?0:1;B.classList.toggle('open',!!doorT)}
B.classList.toggle('open',!!doorT);
/* step through: the camera dives through the portal while space stretches around it */
async function stepThrough(){if(mode!=='bay'||doorP<.95)return;setMode('transit');const p0=camP.clone(),t0=camT.clone(),dest=uniCam();
 const path=new THREE.CatmullRomCurve3([p0,new THREE.Vector3(0,2.55,3.2),new THREE.Vector3(0,2.55,-1.5),new THREE.Vector3(.5,6,-30),dest.p]);
 const look=new THREE.CatmullRomCurve3([t0,new THREE.Vector3(0,2.55,-2),new THREE.Vector3(0,2.4,-20),new THREE.Vector3(dest.t.x*.6,4,-70),dest.t]);
 await tween(3200,e=>{const k=ease(e);camP.copy(path.getPoint(k));camT.copy(look.getPoint(k));const peak=Math.exp(-Math.pow((k-.33)/.12,2));
  C.fov=38+peak*42+k*8;C.updateProjectionMatrix();lens.uniforms.uWarp.value=peak;lens.uniforms.uTun.value=peak*.35;if(k>.45&&bay.visible){bay.visible=false;S.fog=null;uniStencil(false)}});
 setMode('uni')}
async function goBack(){if(mode!=='uni')return;setMode('transit');hideCard();const p0=camP.clone(),t0=camT.clone();
 const path=new THREE.CatmullRomCurve3([p0,new THREE.Vector3(.5,6,-30),new THREE.Vector3(0,2.55,-1.5),new THREE.Vector3(0,2.55,3.2),BAYCAM.p]);
 const look=new THREE.CatmullRomCurve3([t0,new THREE.Vector3(0,2.55,-10),new THREE.Vector3(0,2.55,-2),new THREE.Vector3(0,2.4,4),BAYCAM.t]);
 await tween(3000,e=>{const k=ease(e);camP.copy(path.getPoint(k));camT.copy(look.getPoint(k));const peak=Math.exp(-Math.pow((k-.62)/.12,2));C.fov=46-k*8+peak*42;C.updateProjectionMatrix();lens.uniforms.uWarp.value=peak;lens.uniforms.uTun.value=peak*.35;if(k>.55&&!bay.visible){bay.visible=true;S.fog=FOG;uniStencil(true)}});
 C.fov=38;C.updateProjectionMatrix();setMode('bay')}
/* wormhole: dive into the hatch (or open one in deep space), ride the tunnel, arrive somewhere random */
async function teleport(target){if(mode==='transit')return;const from=mode;setMode('transit');hideCard();
 let p=target&&target.home?target:null;if(!p)do p=planets[Math.floor(Math.random()*planets.length)];while(p===focus);
 if(from==='bay'){hatchOpen=1;const p0=camP.clone(),t0=camT.clone();await tween(1300,e=>{const k=ease(e);camP.lerpVectors(p0,new THREE.Vector3(HP.x,1.2,HP.z+.4),k);camT.lerpVectors(t0,new THREE.Vector3(HP.x,0,HP.z),k);lens.uniforms.uTun.value=k*k;C.fov=38+k*30;C.updateProjectionMatrix()})}
 else await tween(900,e=>{lens.uniforms.uTun.value=ease(e);C.fov=46+e*30;C.updateProjectionMatrix()});
 await tween(700,e=>{lens.uniforms.uTun.value=1;lens.uniforms.uWarp.value=e;lens.uniforms.uFlash.value=Math.pow(e,6)*2.5});
 bay.visible=false;S.fog=null;uniStencil(false);view.x=p.home.x;view.z=p.home.z-(p.quasar?34:6);view.zoom=p.quasar?1.7:.42;view.tx=view.tz=view.tzoom=null;const d=uniCam();camP.copy(d.p);camT.copy(d.t);hatchOpen=0;
 await tween(1400,e=>{const k=ease(e);lens.uniforms.uTun.value=1-k;lens.uniforms.uWarp.value=1-k;lens.uniforms.uFlash.value=2.5*Math.pow(1-e,4);C.fov=76-k*30;C.updateProjectionMatrix()});
 setMode('uni');show(p)}
function show(p){focus=p;const g=p.quasar?{c:'#ffb36b',cat:'Quasar'}:GAL[p.g];const cd=$('card');cd.style.setProperty('--c',g.c);
 $('cCat').textContent=g.cat;$('cTitle').textContent=p.t;$('cDesc').textContent=p.d;$('cWhen').textContent=p.guess?`≈ ${p.when} (date is my guess)`:p.when;$('cLink').href=p.u;$('cLink').textContent=p.quasar?'Read about me →':'Open the project →';
 const ml=$('moons');ml.hidden=!p.moons;ml.textContent='';if(p.moons)for(const m of MOONS){const li=document.createElement('li'),a=document.createElement('a');a.href=SITE+m[1];a.target='_blank';a.rel='noopener';a.textContent=m[0];li.append(a);ml.append(li)}
 cd.hidden=false}
function hideCard(){$('card').hidden=true;focus=null}
$('cardX').onclick=hideCard;$('cGo').onclick=()=>{if(focus)teleport(focus)};$('bOut').onclick=()=>{view.tx=U.x-20;view.tz=U.z-6;view.tzoom=3.2};$('bStep').onclick=stepThrough;$('bTele').onclick=()=>teleport();$('bBack').onclick=goBack;
const cv=R.domElement;
const pick=(cx,cy,objs)=>{ray.setFromCamera(new THREE.Vector2(cx/innerWidth*2-1,-(cy/innerHeight)*2+1),C);return ray.intersectObjects(objs,true)[0]};
const planetMeshes=[...planets.map(p=>p.mesh),QUASAR.mesh];
cv.addEventListener('pointerdown',e=>{if(mode!=='uni')return;cv.setPointerCapture(e.pointerId);const h=sheetHit(e.clientX,e.clientY);drag.on=true;drag.moved=0;drag.lx=e.clientX;drag.ly=e.clientY;if(h){drag.x=h.x;drag.z=h.z}view.tx=view.tz=view.tzoom=null});
cv.addEventListener('pointermove',e=>{mouse.set(e.clientX/innerWidth*2-1,-(e.clientY/innerHeight)*2+1);
 if(mode==='uni'&&!drag.on){const h=pick(e.clientX,e.clientY,planetMeshes);hover=h?h.object.userData.planet:null;cv.style.cursor=hover?'pointer':'grab'}
 if(mode==='bay'){const h=pick(e.clientX,e.clientY,[pivot,hatch]);cv.style.cursor=h?'pointer':'default'}
 if(!drag.on)return;const k=.06*view.zoom*2.2;const dx=(e.clientX-drag.lx)*k,dz=(e.clientY-drag.ly)*k;view.x-=dx;view.z-=dz;drag.lx=e.clientX;drag.ly=e.clientY;drag.moved+=Math.abs(dx)+Math.abs(dz);
 const h=sheetHit(e.clientX,e.clientY);if(h){drag.x=h.x;drag.z=h.z}});
cv.addEventListener('pointerup',e=>{if(mode==='bay'){const h=pick(e.clientX,e.clientY,[pivot,hatch]);if(h){let o=h.object,isH=false;while(o){if(o===hatch)isH=true;o=o.parent}isH?teleport():toggleDoor()}return}
 if(mode!=='uni')return;drag.on=false;if(drag.moved<.3){const h=pick(e.clientX,e.clientY,planetMeshes);if(h)show(h.object.userData.planet)}});
addEventListener('pointermove',e=>{mouse.set(e.clientX/innerWidth*2-1,-(e.clientY/innerHeight)*2+1)});cv.addEventListener('pointerenter',()=>ptrIn=true);cv.addEventListener('pointerleave',()=>ptrIn=false);
addEventListener('wheel',e=>{e.preventDefault();if(mode==='bay'&&doorP>.95&&e.deltaY<-30)stepThrough();if(mode==='uni'){view.zoom=Math.min(3.4,Math.max(.25,view.zoom*Math.exp(e.deltaY*.0012)));view.tzoom=null}},{passive:false});
window.__go=(f)=>({step:stepThrough,tele:()=>teleport(),back:goBack,door:toggleDoor,out:()=>$('bOut').onclick(),q:()=>show(QUASAR)})[f]();
addEventListener('keydown',e=>{if(e.key==='Enter'&&mode==='bay'&&document.activeElement.tagName!=='BUTTON'){doorP>.95?stepThrough():toggleDoor()}if(e.key==='Escape'){if(mode==='uni')goBack();else if(mode==='bay'&&doorT)toggleDoor()}});
addEventListener('resize',()=>{C.aspect=innerWidth/innerHeight;C.updateProjectionMatrix();R.setSize(innerWidth,innerHeight);comp.setSize(innerWidth,innerHeight)});
const labs=[...planets,QUASAR].map(p=>{const e=document.createElement('div');e.className='lab';e.innerHTML='<i></i><span></span>';e.lastChild.textContent=p.t;$('labs').append(e);return e});

/* ================= frame loop ================= */
let last=performance.now(),uT=0;const tmp=new THREE.Vector3();
function tick(now){const dt=Math.min(.05,(now-last)/1000);last=now;const t=now/1000;
 /* door and hatch */
 doorP+=Math.sign(doorT-doorP)*Math.min(Math.abs(doorT-doorP),dt/(reduce?.01:2.4));
 const unlock=ease(Math.min(1,doorP/.3)),swing=ease(Math.max(0,(doorP-.3)/.7));
 bolts.forEach(b=>{const r=1.66-unlock*.32;b.position.set(Math.cos(b.userData.a)*r,Math.sin(b.userData.a)*r,-.12)});hub.rotation.z=unlock*Math.PI*.5;pivot.rotation.y=swing*1.85;
 B.classList.toggle('ready',doorP>.95);
 pl.intensity=4+swing*26;pl2.intensity=swing*9;membrane.material.uniforms.open.value=swing;membrane.material.uniforms.t.value=t;M.cyan.emissiveIntensity=3.2+swing*2+Math.sin(t*3)*.25;
 hatchP+=(hatchOpen-hatchP)*Math.min(1,dt*5);lidPivot.rotation.x=-hatchP*1.9;vortexMat.uniforms.t.value=t;vortexMat.uniforms.o.value=hatchP;hl.intensity=1.5+hatchP*12;
 if(/noff/.test(location.hash))signM.uniforms.uF.value=0;else{const ph=t%7.3,burst=ph>5.9&&ph<6.6;signM.uniforms.uF.value=burst?(Math.sin(t*61)>.1&&Math.random()>.25?1:0):(Math.random()<.004?0:.93+.07*Math.sin(t*37));}
 swingNow=swing;if(swing>.05){leafBox.setFromObject(leaf).expandByScalar(.08)}
 outsideTick(dt,t);
 if(bay.visible&&!FLOAT){for(let i=0;i<RN;i++){const o=i*6;let y=rp[o+1]-rv[i]*dt;if(y<0)y+=9;rp[o+1]=y;rp[o+4]=y-.35}rainG.attributes.position.needsUpdate=true}
 /* time bends: holding spacetime slows the clock for everything near your hand */
 drag.k+=((drag.on?1:0)-drag.k)*Math.min(1,dt*(drag.on?3:1.5));const gdt=dt*(1-drag.k*.65);uT+=gdt;
 uni.userData.sky.uniforms.t.value=uT;sheetMat.uniforms.uT.value=uT;sheetMat.uniforms.uDrag.value.set(drag.x,drag.z,drag.k,0);
 planets.forEach((p,i)=>{const wd=drag.k>0?drag.k*64/(Math.pow(p.home.x-drag.x,2)+Math.pow(p.home.z-drag.z,2)+64):0;const ldt=gdt*(1-Math.min(.9,wd*1.5));p.lt+=ldt;
  p.group.position.set(p.home.x+Math.cos(p.lt*.3+p.ph)*.8,p.home.y+Math.sin(p.lt*.5+p.ph)*.5,p.home.z+Math.sin(p.lt*.27+p.ph)*.8);p.mesh.rotation.y+=ldt*p.spin;
  p.hot+=((p===hover||p===focus?1:0)-p.hot)*Math.min(1,dt*6);p.mat.uniforms.uT.value=p.lt;p.mat.uniforms.uHot.value=p.hot;p.atm.material.uniforms.h.value=p.hot;if(p.ringMat)p.ringMat.uniforms.uT.value=p.lt;
  sheetMat.uniforms.uW.value[i].set(p.group.position.x,p.group.position.z,p.r*2.4,.95);
  if(p.moons)p.moons.forEach((m,k)=>{const a=p.lt*.35+k/7*Math.PI*2;m.position.set(Math.cos(a)*p.r*2.1,Math.sin(a*1.3)*.6,Math.sin(a)*p.r*2.1);m.material.uniforms.uT.value=p.lt});
  tmp.copy(p.group.position).project(C);const dist=C.position.distanceTo(p.group.position);const pxr=p.r/dist/Math.tan(C.fov*Math.PI/360)*innerHeight*.5;
  p.mat.uniforms.uOct.value=Math.max(3,Math.min(7,3+Math.log2(Math.max(pxr,1)/28)));
  const on=tmp.z<1&&mode!=='bay';lens.uniforms.uL.value[i].set(tmp.x*.5+.5,tmp.y*.5+.5,pxr/innerHeight,on?1:0);
  const e=labs[i],vis=(p===hover||p===focus)&&mode==='uni'&&tmp.z<1;e.classList.toggle('on',vis);if(vis)e.style.transform=`translate(${(tmp.x*.5+.5)*innerWidth+pxr*(p.ring?2.2:1.2)+8}px,${(-tmp.y*.5+.5)*innerHeight-8}px)`});
 {const q=QUASAR;q.disk.uniforms.uT.value=uT;q.jet.uniforms.uT.value=uT;sheetMat.uniforms.uW.value[NW-1].set(QP.x,QP.z,30,2.4);
  tmp.copy(QP).project(C);const dist=C.position.distanceTo(QP);const pxr=q.r/dist/Math.tan(C.fov*Math.PI/360)*innerHeight*.5;lens.uniforms.uL.value[NW-1].set(tmp.x*.5+.5,tmp.y*.5+.5,pxr/innerHeight,tmp.z<1&&mode!=='bay'?3:0);
  const e=labs[NW-1],vis=(q===hover||q===focus)&&mode==='uni'&&tmp.z<1;e.classList.toggle('on',vis);if(vis)e.style.transform=`translate(${(tmp.x*.5+.5)*innerWidth+pxr*1.3+8}px,${(-tmp.y*.5+.5)*innerHeight-8}px)`}
 if(drag.k>.01){tmp.set(drag.x,YG,drag.z).project(C);lens.uniforms.uL.value[NW].set(tmp.x*.5+.5,tmp.y*.5+.5,.03*drag.k,1.3*drag.k)}else lens.uniforms.uL.value[NW].w=0;
 lens.uniforms.uLensK.value+=((mode==='bay'?0:.9)-lens.uniforms.uLensK.value)*Math.min(1,dt*2);lens.uniforms.uAsp.value=innerWidth/innerHeight;lens.uniforms.uT.value=t;
 /* camera */
 if(mode==='bay'){par.lerp(mouse,.04);camP.lerp(new THREE.Vector3(BAYCAM.p.x+par.x*.6,BAYCAM.p.y+par.y*.3,BAYCAM.p.z),.08);camT.lerp(BAYCAM.t,.08)}
 else if(mode==='uni'){if(view.tx!=null){view.x+=(view.tx-view.x)*Math.min(1,dt*2.5);view.z+=(view.tz-view.z)*Math.min(1,dt*2.5);if(view.tzoom!=null)view.zoom+=(view.tzoom-view.zoom)*Math.min(1,dt*2.5)}
  const d=uniCam();camP.lerp(d.p,Math.min(1,dt*6));camT.lerp(d.t,Math.min(1,dt*6));if(C.fov!==46){C.fov+=(46-C.fov)*Math.min(1,dt*4);C.updateProjectionMatrix()}}
 C.position.copy(camP);C.lookAt(camT);
 reflector.visible=bay.visible&&!FLOAT;
 comp.render();requestAnimationFrame(tick)}
setSetting(FLOAT);uniStencil(true);$('load').remove();requestAnimationFrame(tick);
if(location.hash==='#uni'){bay.visible=false;S.fog=null;uniStencil(false);setMode('uni');C.fov=46;C.updateProjectionMatrix()}
