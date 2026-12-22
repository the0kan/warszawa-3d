import * as T from 'three'
import earcut from 'earcut'
import { xy } from './geo.js'
import { elev } from './terrain.js'
import { atm } from './shaders.js'
import { extent as bounds, width, height, heights } from './towersGrid.js'
import { stationParts, mallParts, nodes, triangles, rimCount } from './towersParts.js'

// Geographic coordinates set the anchors. Mesh dimensions below are in metres.
// The skyline models share one facade program and one city-height field.
const vertex = `
attribute vec4 panel;
attribute vec3 paint;
varying vec3 worldP,worldN,tint;
varying vec4 bay;
void main(){
 worldP=(modelMatrix*vec4(position,1.)).xyz;
 worldN=mat3(modelMatrix)*normal;
 bay=panel;tint=paint;
 gl_Position=projectionMatrix*viewMatrix*vec4(worldP,1.);
}`

const fragment =
  atm +
  `
uniform sampler2D districtRoof;
uniform vec4 districtBounds;
varying vec3 worldP,worldN,tint;
varying vec4 bay;

// A ray leaving a window sees the height field of the surrounding city.
// The closest hit contributes depth, silhouette and a facade in the reflection.
vec3 cityReflection(vec3 origin,vec3 ray){
  vec3 sky=skyColor(ray);
  float distanceM=9.;
  float hit=-1.;
  vec3 q=origin;
  if(ray.z<.74){
    for(int k=0;k<33;k++){
      q=origin+ray*distanceM;
      vec2 uv=(q.xy-districtBounds.xy)/districtBounds.zw;
      if(q.z>260.||any(lessThan(uv,vec2(0.)))||any(greaterThan(uv,vec2(1.))))break;
      float roof=texture2D(districtRoof,uv).r*255.;
      if(q.z<=roof){hit=roof;break;}
      distanceM=distanceM*1.142+1.9;
    }
  }
  vec3 col=sky;
  if(hit>0.){
    vec2 hcell=vec2(dot(q.xy,vec2(.31,.28)),q.z*.29);
    float lit=hash(floor(hcell)+hit);
    vec3 reflectedWall=mix(vec3(.103,.133,.16),vec3(.39,.405,.42),day);
    col=reflectedWall*(.74+.39*lit+.25*hash(vec2(hit,hit*.27)));
    col+=night*vec3(.47,.33,.15)*step(.81,lit);
    col=mix(col,sky,clamp(distanceM/1400.,.04,.89));
  } else if(ray.z<0.){
    float grime=noise(q.xy*.027)*.48+noise(q.xy*.2)*.19;
    vec3 ground=mix(vec3(.043,.061,.084),vec3(.34,.362,.377),day)*(.68+grime);
    ground+=vec3(.37,.19,.055)*night*smoothstep(.86,1.,noise(q.xy*.042));
    col=mix(ground,sky,smoothstep(-.24,.01,ray.z)*.69);
  } else {
    vec2 clouds=ray.xy/(.10+ray.z);
    col=mix(sky,vec3(.9,.91,.92),.33*day*smoothstep(.53,.86,noise(clouds*4.)));
  }
  return col;
}
float lineAA(float d,float halfWidth,float px){
 return 1.-smoothstep(halfWidth-px,halfWidth+px,d);
}
void main(){
 vec3 n=normalize(worldN),eye=normalize(cameraPosition-worldP);
 if(dot(n,eye)<0.)n=-n;
 float shade=shadow(worldP);
 float light=max(0.,dot(n,sun))*shade;
 vec3 diff=vec3(.108,.151,.208)+vec3(.49,.54,.575)*day
         +dusk*vec3(.186,.158,.149)+day*light*vec3(.59,.495,.387);
 vec3 c=tint*diff*(.83+.14*n.z+.05*n.y+.055*n.x);
 float kind=bay.z;
 if(kind>5.5){
   // Each roof pane is a physical triangle. Barycentric coordinates keep
   // the steel joints visible without building thousands of extra tubes.
   vec3 bary=vec3(bay.xy,1.-bay.x-bay.y);
   vec3 dx=max(fwidth(bary),vec3(.001));
   vec3 ribs=1.-smoothstep(.032-dx*.55,.032+dx*.55,bary);
   float seen=1.-smoothstep(.40,1.3,dx.x+dx.y);
   float rib=mix(.16,max(ribs.x,max(ribs.y,ribs.z)),seen);
   float rng=hash(vec2(floor(bay.w+.5),24.));
   vec3 ray=reflect(-eye,n);
   vec3 ref=cityReflection(worldP+n*3.,ray);
   float fr=pow(1.-clamp(dot(n,eye),0.,1.),3.);
   float atrium=.41+.59*noise((worldP.xy-eye.xy*5.)*.17);
   vec3 interior=mix(vec3(.09,.17,.22),vec3(.93,.68,.39)*atrium,night);
   c=mix(interior,ref*tint*(.94+.10*rng),.58+.35*fr-.24*night);
   c+=vec3(1.,.92,.76)*(.55*day+.24*dusk)*shade*pow(max(0.,dot(ray,sun)),170.);
   vec3 steel=vec3(.61,.70,.74)*diff+night*vec3(.19,.21,.23);
   c=mix(c,steel,rib*.91);
 }else if(kind<.5){
   float power=bay.w;
   if(power>2.5)power=.72+1.26*smoothstep(.75,1.,sin(moveT*3.2));
   c+=night*power*tint;
   c+=.16*day*pow(max(0.,dot(reflect(-eye,n),sun)),45.)*shade;
 } else {
   bool sail=kind>1.5&&kind<2.5;
   bool hotel=kind>2.5&&kind<3.5;
   bool spire=kind>3.5&&kind<4.5;
   bool crown=kind>4.5;
   vec2 cv=fract(bay.xy),id=floor(bay.xy);
   vec2 px=max(.56*fwidth(bay.xy),vec2(.003));
   float nearDetail=1.-smoothstep(.20,1.12,px.x+px.y);
   float rng=hash(id+bay.w*193.);
   float row=hash(vec2(id.y,bay.w*37.));
   float room=hash(vec2(floor(id.x*.25)+bay.w*23.,id.y));
   float angle=max(0.,dot(eye,n));
   vec3 tangent=normalize(vec3(-n.y,n.x,.0001));
   float parallax=dot(eye,tangent)/max(.37,angle);
   vec3 reflected=reflect(-eye,normalize(n+tangent*(rng-.5)*.021+vec3(0.,0.,(row-.5)*.014)));
   vec3 scenery=cityReflection(worldP+n*2.,reflected);
   vec3 glass=scenery*(.81+.12*rng+.094*row)*tint+vec3(.017,.041,.061)*(.75+.25*day);
   float slabDist=min(cv.y,1.-cv.y);
   float sideDist=min(cv.x,1.-cv.x);
   float slab=lineAA(slabDist,hotel?.117:sail?.099:spire?.077:.067,px.y);
   float mullion=lineAA(sideDist,hotel?.092:.034,px.x);
   float crossbar=lineAA(slabDist,.012,px.y);
   float blindHeight=.55+.65*hash(id+vec2(bay.w,51.));
   float curtain=smoothstep(blindHeight-.02,blindHeight+.02,cv.y);
   float divider=lineAA(abs(fract(.25*(bay.x+parallax*1.16))-.5),.03,px.x*.25);
   float lampStripe=lineAA(abs(fract((bay.x+parallax*.87)*.54)-.5),.091,px.x*.44)*
      smoothstep(.50,.83,cv.y)*(1.-smoothstep(.88,.96,cv.y));
   float ceiling=.69+.24*cv.y+.32*lampStripe;
   vec3 farRoom=vec3(.104,.145,.165)*(.6+row*.43)*(1.-.41*divider);
   float roomOn=hotel?step(.61,room*.63+rng*.37):sail?step(.64,room*.68+rng*.32):
     step(.587,room*.44+row*.45+rng*.11);
   vec3 warmth=mix(vec3(1.,.62,.35),vec3(1.,.86,.68),room);
   if(!sail&&!hotel)warmth=mix(warmth,vec3(.83,.933,1.),.37+.54*row);
   float luminance=(.61+.28*room+.16*rng)*mix(.13,1.,night);
   float occupancy=roomOn*luminance;
   vec3 contents=mix(farRoom,warmth*ceiling*(1.-.44*divider),occupancy);
   contents=mix(contents,vec3(.73,.71,.64)*(.14+.42*day+.35*roomOn*night),curtain*.78);
   float fresnel=pow(1.-angle,3.);
   c=mix(glass,contents,clamp((.35+.46*roomOn*night)*(1.-.88*fresnel),0.,1.));
   c+=vec3(1.,.8,.56)*shade*pow(max(0.,dot(reflected,sun)),365.)*(day+.41*dusk);
   vec3 frame=diff*vec3(.27,.317,.35);
   vec3 fascia=glass*.66+frame*.32;
   if(sail){
     vec3 silver=diff*vec3(.94,.965,.977)*(.92+.08*rng);
     float flank=step(.73,hash(vec2(floor(id.x*.55)+bay.w,id.y)))*
        step(.23,hash(vec2(floor(id.y*.36),bay.w)));
     c=mix(c,silver,flank*.87);
     frame=silver*.85;
     fascia=silver*.82;
   }
   if(hotel){
     frame=diff*vec3(.87,.86,.794);
     fascia=diff*vec3(.74,.754,.718);
     c=mix(c,frame,.10);
   }
   if(spire)fascia=mix(glass*.75,vec3(.44,.55,.69)*diff,.37);
   if(crown){
     float vents=.5+.5*cos(bay.y*83.);
     c=mix(glass,vec3(.483,.53,.57)*diff*(.7+vents*.36),.79);
   }
   c=mix(c,fascia,slab*nearDetail);
   c=mix(c,frame,(.85*mullion+.14*crossbar)*nearDetail);
   c+=vec3(.045,.054,.062)*nearDetail*lineAA(abs(slabDist-.10),.011,px.y);
   c*=.81+.19*smoothstep(.0,24.,worldP.z);
 }
 gl_FragColor=vec4(aerial(c,worldP),1.);
}`

const TAU = Math.PI * 2
const { sin, cos, hypot } = Math
const nv = (x) => new T.Vector3(...x)
const point = (p, z) => [p[0], p[1], z]
const length = (p, q) => hypot(p[0] - q[0], p[1] - q[1])
const rgb = (hex) => [(hex >> 16) / 255, ((hex >> 8) & 255) / 255, (hex & 255) / 255]
const colorCache = new Map()
const shades = (hex) => {
  if (!colorCache.has(hex)) colorCache.set(hex, rgb(hex))
  return colorCache.get(hex)
}
const interval = (a, b, t) => a + (b - a) * t
const loc = (a, b, t) => a.map((x, i) => interval(x, b[i], t))

class Model {
  constructor() {
    this.pos = []
    this.attrib = []
    this.tint = []
  }
  put(p, paint, type, seed, u, v) {
    this.pos.push(...p)
    this.attrib.push(u, v, type, seed)
    this.tint.push(...shades(paint))
  }
  face(a, b, c, d, paint, seed = 0, type = 0, u0 = 0, u1 = 1, v0 = 0, v1 = 1) {
    this.put(a, paint, type, seed, u0, v0)
    this.put(b, paint, type, seed, u1, v0)
    this.put(c, paint, type, seed, u1, v1)
    this.put(a, paint, type, seed, u0, v0)
    this.put(c, paint, type, seed, u1, v1)
    this.put(d, paint, type, seed, u0, v1)
  }
  slab(loop, z, paint, emission = 0) {
    const indices = earcut(loop.flat())
    for (let id of indices) this.put(point(loop[id], z), paint, 0, emission, 0, 0)
  }
  walls(loop, lo, hi, paint, type = 0, seed = 0, cols = 1.5, pitch = 4.1, offset = 0) {
    for (let i = 0; i < loop.length; i++) {
      const a = loop[i],
        b = loop[(i + 1) % loop.length]
      const count = Math.max(1, Math.round(length(a, b) / cols))
      this.face(
        point(a, lo),
        point(b, lo),
        point(b, hi),
        point(a, hi),
        paint,
        type ? seed + i * 0.11 : seed,
        type,
        0,
        count,
        (lo - offset) / pitch,
        (hi - offset) / pitch
      )
    }
  }
  prism(loop, lo, hi, paint, type = 0, seed = 0, cols = 1.5, pitch = 4.1, offset = 0, roof = 0x788087) {
    this.walls(loop, lo, hi, paint, type, seed, cols, pitch, offset)
    this.slab(loop, hi, type ? roof : paint)
    if (lo > 0) this.slab(loop, lo, type ? 0x464e54 : paint)
  }
  block(x, y, z, w, d, h, paint, emission = 0, rotation = 0) {
    const loop = [
      [-w, -d],
      [w, -d],
      [w, d],
      [-w, d]
    ].map(([u, v]) => [
      x + (u * cos(rotation) - v * sin(rotation)) / 2,
      y + (u * sin(rotation) + v * cos(rotation)) / 2
    ])
    this.prism(loop, z - h * 0.5, z + h * 0.5, paint, 0, emission)
  }
  tube(a, b, r, paint, emission = 0, rt = r, count = 5) {
    const v = nv(b).sub(nv(a)).normalize()
    const s = new T.Vector3(-v.y, v.x, 0)
    if (s.lengthSq() < 0.0001) s.set(1, 0, 0)
    s.normalize()
    const t = v.clone().cross(s)
    const circle = (p, r, i) =>
      nv(p)
        .addScaledVector(s, r * cos((i * TAU) / count))
        .addScaledVector(t, r * sin((i * TAU) / count))
        .toArray()
    let p = circle(a, r, 0),
      q = circle(b, rt, 0)
    for (let i = 1; i <= count; i++) {
      const p2 = circle(a, r, i),
        q2 = circle(b, rt, i)
      this.face(p, p2, q2, q, paint, emission)
      if (i > 1 && i < count) {
        for (const pt of [circle(b, rt, 0), q, q2]) this.put(pt, paint, 0, emission, 0, 0)
      }
      p = p2
      q = q2
    }
  }
  rail(loop, z, r, paint, emission = 0) {
    for (let i = 0; i < loop.length; i++)
      this.tube(point(loop[i], z), point(loop[(i + 1) % loop.length], z), r, paint, emission, r, 4)
  }
  finish(material, lon, lat, rotation, poiId, name) {
    const geo = new T.BufferGeometry()
    geo.setAttribute('position', new T.Float32BufferAttribute(this.pos, 3))
    geo.setAttribute('panel', new T.Float32BufferAttribute(this.attrib, 4))
    geo.setAttribute('paint', new T.Float32BufferAttribute(this.tint, 3))
    geo.computeVertexNormals()
    geo.computeBoundingSphere()
    const mesh = new T.Mesh(geo, material)
    const p = xy(lon, lat)
    mesh.position.set(...p, elev(...p))
    mesh.rotation.z = rotation
    mesh.userData.poiId = poiId
    mesh.name = name
    mesh.layers.enable(2)
    return mesh
  }
}

const steel = 0xa7b0b4,
  graphite = 0x323d46,
  silver = 0xe1e7e8,
  limestone = 0xcecabe,
  red = 0xff371d
function deckGarden(g, x, y, h, s) {
  const stem = 1.84 + 0.5 * sin(s * 4.8)
  const size = 1.19 + 0.23 * cos(s * 5.2)
  g.tube([x, y, h], [x, y, h + stem], 0.113, 0x645749, 0, 0.084)
  const mid = [x + 0.09 * sin(s), y + 0.08 * cos(s), h + stem + 0.84]
  const green = [0x3f5841, 0x5d783e, 0x506942, 0x627743][s % 4]
  g.tube([x, y, h + stem - 0.91], mid, 0.57, green, 0.096, size, 7)
  g.tube(mid, [x + 0.22 * sin(s), y, h + stem + 2.01], size, green, 0.096, 0.57, 7)
}

// Source outlines are reduced from the three structural parts of OSM way 693894333.
// The 205 m terrace, 230 m lookout and 80 m mast are separate physical surfaces.
function varso(material) {
  const g = new Model()
  const low = [
    [-28, 18],
    [-8.5, 3.3],
    [-25, -3],
    [-28, -3],
    [-45, 18.6],
    [-29, 26]
  ]
  const north = [
    [-31.9, 33.5],
    [3.1, 46.6],
    [5.3, 46],
    [29.1, 27.7],
    [29, 26.2],
    [21.2, 23.3],
    [2.5, 37.4],
    [-28.8, 25.9]
  ]
  const skyGarden = [
    [-27.6, 18],
    [-17, 22],
    [-17.9, 22.9],
    [-23.7, 20.6],
    [-26, 26.7],
    [2.5, 37.6],
    [21.2, 23.3],
    [26.8, 24.3],
    [29.3, 17.8],
    [24.4, 16],
    [24.8, 15.2],
    [32.6, 18.2],
    [35.3, 11],
    [1.2, -1.7],
    [-2.8, -0.6]
  ]
  const summit = [
    [-27.6, 18],
    [-17, 22],
    [-0.9, 9.3],
    [3.5, 8.9],
    [24.1, 16.6],
    [24.5, 15.1],
    [32.5, 18.1],
    [35.3, 11],
    [1.2, -1.7],
    [-2.8, -0.6]
  ]
  const glass = 0x9ec5df
  g.prism(low, -2.4, 11.8, 0xb7d0cf, 1, 1.12, 1.65, 5.9)
  g.prism(north, -2.4, 177, glass, 1, 1.21, 1.48, 4.11, 0.26)
  g.prism(skyGarden, -2.5, 205, glass, 1, 0.42, 1.49, 4.11, 0.26, 0x8e9b86)
  g.prism(summit, 205, 230, glass, 1, 0.42, 1.49, 4.11, 0.26, 0x7d8f99)
  // Long vertical structural reveals follow the rotated facade axes.
  for (const [a, b, z, count] of [
    [north[0], north[1], 181, 5],
    [north[2], north[3], 181, 4],
    [summit[7], summit[8], 234, 5],
    [summit[9], summit[0], 234, 4],
    [north[3], north[4], 181, 1],
    [skyGarden[4], skyGarden[5], 209, 4],
    [skyGarden[5], skyGarden[6], 209, 3]
  ]) {
    const phi = Math.atan2(b[1] - a[1], b[0] - a[0])
    for (let i = 0; i <= count; i++) {
      const [x, y] = loc(a, b, i / count)
      g.block(x, y, z / 2, 0.67, 0.95, z, graphite, 0.055, phi)
      g.block(x + 0.06 * cos(phi), y + 0.06 * sin(phi), z / 2, 0.15, 1.01, z - 0.13, steel, 0.14, phi)
    }
  }
  for (const [edge, z] of [
    [north, 177],
    [skyGarden, 205],
    [summit, 230]
  ]) {
    g.rail(edge, z, 0.29, steel, 0.38)
    g.rail(edge, z + 3.62, 0.12, graphite, 0.19)
    for (let j = 0; j < edge.length; j++) {
      const a = edge[j],
        b = edge[(j + 1) % edge.length],
        n = Math.ceil(length(a, b) / 2.3)
      for (let i = 0; i < n; i++) {
        const pt = loc(a, b, i / n)
        g.tube(point(pt, z), point(pt, z + 3.62), 0.068, steel, 0.18, 0.068, 4)
      }
    }
  }
  // The planted lookout has sixteen trees. Trunks and crowns vary within the row.
  for (let i = 0; i < 16; i++) {
    let a = i < 8 ? [-22.4, 25.6] : [3, 33]
    let b = i < 8 ? [0.9, 34.4] : [22, 20.1]
    let [x, y] = loc(a, b, ((i % 8) + 0.38) / 8)
    g.block(x, y, 205.47, 1.97, 1.8, 0.92, 0x88816a, 0.04)
    deckGarden(g, x, y, 205.91, i)
  }
  for (const [x, y, angle] of [
    [11, 10.36, 0.355],
    [-9.2, 13.4, -0.658]
  ]) {
    g.block(x, y, 230.86, 8.8, 2.4, 1.7, 0x535f65, 0.05, angle)
    g.block(x, y, 231.75, 9.1, 2.45, 0.12, steel, 0.22, angle)
  }
  g.block(0.4, 4.35, 232.15, 3.8, 8.3, 4.3, 0x536064, 0.12, -0.136)
  g.block(0, 0.1, 232.1, 3.15, 3.15, 4.2, steel, 0.17, -0.136)
  g.tube([0, 0, 234], [0, 0, 260], 1.53, steel, 0.12, 1.04, 3)
  g.tube([0, 0, 260], [0, 0, 310], 0.8, 0xbbc5c6, 0.35, 0.27, 12)
  for (let z of [239.6, 249.6, 259.6, 273.6, 293.6]) {
    const r = z > 260 ? 0.92 : 1.75
    g.tube([0, 0, z], [0, 0, z + 0.4], r, graphite, 0.12, r, 12)
    g.tube([0, 0, z + 0.4], [0, 0, z + 0.48], r, silver, 0.55, r, 12)
  }
  g.tube([0, 0, 309.2], [0, 0, 310], 0.44, red, 3)
  // Lobby canopy and ceramic perimeter around the lower wing.
  g.prism(
    [
      [-8.4, 3.7],
      [-3, -0.6],
      [-21, -8.2],
      [-25.4, -2.3]
    ],
    11.35,
    12.01,
    0x7a8584,
    0,
    0.1
  )
  for (let k = 0; k < 6; k++) {
    const p = loc(low[1], low[2], k / 5)
    g.tube(point(p, 0), point(p, 11.6), 0.21, limestone, 0.39)
  }
  return g.finish(material, 21.000156, 52.228657, 0, 1, 'Varso Tower')
}

// The east wall is a series of curved floor edges. The outer envelope tapers
// inward above the waist, then rises to a sloping glazed ridge over the roof.
function zlota(material) {
  const g = new Model()
  const podium = [
    [-26.6, -19.9],
    [-26.5, 18.7],
    [30.2, 18.9],
    [25.6, -19.9]
  ]
  const upper = [
    [-26.5, -19.9],
    [-26.5, 18.7],
    [13, 18.1],
    [18.8, -19.8]
  ]
  g.prism(podium, -2.5, 28, 0xc4d8da, 2, 0.56, 1.56, 3.54)
  g.prism(upper, 28, 32, 0xc6d8dd, 2, 0.65, 1.57, 3.54)
  for (const h of [5.4, 8.9, 12.4, 15.9, 19.4, 22.9, 26.4, 27.92]) g.rail(podium, h, 0.12, silver, 0.16)
  g.rail(upper, 32, 0.21, silver, 0.21)
  for (const x of [9.5, 14.4, 19.3, 24.2]) g.block(x, -21.5, 6.6, 4.7, 3.5, 0.27, 0xd5dadd, 0.24)
  const glass = 0xb3d5db
  const rear = [
    [-26.5, -19.9],
    [-26.5, 18.7],
    [-5.5, 17.4],
    [0.4, 15.65],
    [-2.2, -19.9]
  ]
  g.prism(rear, 32, 178.7, glass, 2, 2.1, 1.44, 3.26, 32, 0x828786)
  g.rail(rear, 178.8, 0.22, silver, 0.38)
  g.block(-15, -2.4, 181.85, 7.53, 14.15, 6.3, 0x787e85, 0.19)
  for (let i = 0; i < 5; i++) g.block(-15, -8.6 + 3 * i, 185.1, 6.5, 1.8, 0.58, 0xbec5c8, 0.27)
  // The 2012 laser-derived levels constrain how the unwrapped sail meets the roof.
  const south = (t) => 192 - 9.76 * t - 15.31 * t * t
  const wing = (u, v) => {
    const z = interval(32, south(u), v)
    const belt = Math.min(1, Math.max(0, (z - 32) / 160))
    const arc = 4.1 * Math.sin(Math.PI * belt)
    const x = -0.13 + u * 2.35 + u * u * 3.13 + arc + 1.55 * belt - 6.1 * u * belt * belt
    const y = -22.25 + u * 39.4 - belt * 1.28 + u * belt * 1.16
    return [x, y, z]
  }
  const frame = (u, v) => [...wing(u, v)]
  const segments = 19,
    levels = 49
  for (let k = 0; k < segments; k++) {
    let u = k / segments,
      U = (k + 1) / segments
    for (let j = 0; j < levels; j++) {
      let v = j / levels,
        V = (j + 1) / levels
      const a = wing(u, v),
        b = wing(U, v),
        c = wing(U, V),
        d = wing(u, V)
      g.face(a, b, c, d, 0xbfdfeb, 1.031, 2, u * 29, U * 29, (a[2] - 32) / 3.26, (d[2] - 32) / 3.26)
      if (j % 7 === 0) g.tube(a, b, 0.055, silver, 0.19, 0.055, 4)
      if (k === 0 || k === segments - 1) {
        const left = k === 0,
          edge = left ? a : b,
          top = left ? d : c
        const x = left ? -19.46 : -6
        const y = left ? -21.54 : 17.44
        const lo = [x, y, edge[2]],
          hi = [x, y, top[2]]
        const setback = [x, left ? -19.89 : 16.05, edge[2]],
          rise = [x, left ? -19.89 : 16.05, top[2]]
        g.face(
          lo,
          edge,
          top,
          hi,
          glass,
          0.874,
          2,
          0,
          left ? 15 : 9,
          (edge[2] - 32) / 3.26,
          (top[2] - 32) / 3.26
        )
        g.face(lo, hi, rise, setback, 0xe4e7e4, 0.19)
        g.tube(edge, top, 0.238, silver, 0.82, 0.238, 5)
        if (left) g.tube(lo, hi, 0.18, silver, 0.63, 0.18, 4)
      }
    }
    const a = frame(u, 1),
      b = frame(U, 1)
    g.tube(a, b, 0.36, silver, 1.02, 0.36, 5)
    const c = [-19.46 + 13.46 * U, -21.54 + 38.98 * U, b[2]]
    const d = [-19.46 + 13.46 * u, -21.54 + 38.98 * u, a[2]]
    g.face(a, b, c, d, 0xc3cccc, 0.19)
    g.face(c, d, [d[0], d[1], 164], [c[0], c[1], 164], silver, 0.16)
    g.tube(c, d, 0.16, silver, 0.51, 0.16, 4)
  }
  const tip = wing(0, 1)
  g.tube([tip[0], tip[1], 191.8], [tip[0], tip[1], 192.4], 0.24, red, 3)
  for (let j = 0; j < 5; j++) {
    const h = 32 + 3.26 * j
    g.block(-26.61, 0, h, 0.28, 9.3, 0.57, silver, 0.23)
  }
  return g.finish(material, 21.00244, 52.23122, 0.335, 10, 'Złota 44')
}

function intercontinental(material) {
  const g = new Model()
  const base = [
    [-21.3, -21],
    [-21.1, 20.9],
    [21.5, 21],
    [21.3, -20.5]
  ]
  const lower = [
    [-11.7, -12.9],
    [-12.2, 18.7],
    [3, 19],
    [18.2, -12.3]
  ]
  const pier = [
    [20, 14.1],
    [15.2, 19.2],
    [19.9, 19.3]
  ]
  const upper = [
    [-11.7, -12.9],
    [-12.2, 18.7],
    [19.9, 19.3],
    [20.5, -11.7]
  ]
  const glass = 0xb4d5dc
  g.prism(base, -2.5, 15.25, glass, 3, 0.18, 2.44, 3.85)
  g.rail(base, 15.16, 0.41, limestone, 0.34)
  g.prism(lower, 15.25, 64.05, glass, 3, 0.99, 2.1, 3.26, 15.25)
  g.prism(pier, 15.25, 64.05, limestone, 0, 0.12)
  g.prism(upper, 64.05, 154, glass, 3, 0.99, 2.1, 3.26, 15.25)
  g.rail(upper, 64.1, 0.59, limestone, 0.35)
  g.rail(upper, 153.7, 0.45, limestone, 0.47)
  for (const [x, y] of upper) {
    g.block(x, y, 109, 0.72, 0.72, 90, limestone, 0.17)
  }
  for (let z = 18.6; z < 153; z += 6.52) g.rail(z < 64.04 ? lower : upper, z, 0.095, limestone, 0.14)
  const blade = [
    [18.2, -12.3],
    [3, 19],
    [3.58, 19],
    [18.73, -12.13]
  ]
  g.prism(blade, 15.25, 164, 0xc7c8c0, 0, 0.32)
  g.rail(blade, 164, 0.18, silver, 0.84)
  g.block(-3, 1, 156, 16.9, 18.2, 4, 0x919796, 0.13)
  for (let j = 0; j < 5; j++) g.block(-3, -6 + j * 3.5, 158.25, 15.3, 2.6, 0.6, steel, 0.14)
  for (let j = 0; j < 5; j++) g.block(-10 + 5.9 * j, -20.9, 3.5, 0.45, 0.45, 7, limestone, 0.35)
  g.block(3, -22, 5, 21, 3.5, 0.45, limestone, 0.65)
  return g.finish(material, 21.00247105, 52.2323492, 0.335, 17, 'InterContinental')
}

// Both outer glass shells open toward the top of the courtyard. The separate
// plant deck and two antenna shafts preserve the landmark's forked silhouette.
function spire(material) {
  const g = new Model()
  const blue = 0x9ac4df
  const side = (a, z, factor = 1) => {
    const u = (z - 82) / 104
    const x = (17.85 + 2.6 * u * u) * factor * cos(a)
    const y = (28.52 + 4.4 * u * u) * factor * sin(a)
    return [x, y, z]
  }
  const total = 72
  for (let k = 0; k < total; k++) {
    let a = (k * TAU) / total,
      b = ((k + 1) * TAU) / total
    for (let j = 0; j < 20; j++) {
      let z = interval(-1, 180, j / 20),
        Z = interval(-1, 180, (j + 1) / 20)
      g.face(
        side(a, z),
        side(b, z),
        side(b, Z),
        side(a, Z),
        blue,
        0.896,
        4,
        k * 1.5,
        (k + 1) * 1.5,
        z / 3.83,
        Z / 3.83
      )
    }
    if (k % 2 === 0) g.tube(side(a, 180), side(a, 184, 0.94), 0.108, steel, 0.24)
  }
  const top = Array.from({ length: total }, (_, i) => side((i * TAU) / total, 180).slice(0, 2))
  g.slab(top, 180, 0x75818c)
  g.rail(top, 180, 0.34, silver, 0.84)
  const plant = Array.from({ length: 40 }, (_, k) => [
    13.3 * cos((k * TAU) / 40),
    22.56 * sin((k * TAU) / 40)
  ])
  g.prism(plant, 180, 190, 0xbcc7cc, 5, 1.14, 1.87, 3.8)
  g.rail(plant, 190, 0.22, silver, 0.74)
  for (const s of [-1, 1]) {
    const x = s * 5.96,
      y = 16.21
    g.tube([x, y, 190], [x, y, 220], 0.81, silver, 0.66, 0.29, 10)
    g.tube([x, y, 219.35], [x, y, 220], 0.38, red, 3)
    const surface = (k, t) => {
      const a = interval(-1.07, 1.07, k / 30) + (s < 0 ? Math.PI : 0)
      const z = 5 + (174.7 + 6.85 * (1 - Math.abs(cos(a)))) * t
      return side(a, z, 1.012 + 0.115 * t * t * t)
    }
    for (let k = 0; k < 30; k++) {
      for (let i = 0; i < 16; i++) {
        const lo = i / 16,
          hi = (i + 1) / 16
        const a = surface(k, lo),
          b = surface(k + 1, lo),
          c = surface(k + 1, hi),
          d = surface(k, hi)
        g.face(a, b, c, d, 0x9ac3e0, 0.761, 4, 1.8 * k, 1.8 * (k + 1), a[2] / 3.83, d[2] / 3.83)
        if (k === 0 || k === 29) g.tube(k === 0 ? a : b, k === 0 ? d : c, 0.37, silver, 1.16, 0.37, 4)
        if (i === 15) g.tube(d, c, 0.28, steel, 0.95, 0.28, 4)
      }
    }
  }
  return g.finish(material, 20.98409, 52.232177, -Math.PI / 8, 2, 'Warsaw Spire')
}

export function towers(u) {
  const districtRoof = new T.DataTexture(heights(), width, height, T.RedFormat)
  districtRoof.magFilter = T.NearestFilter
  districtRoof.minFilter = T.NearestFilter
  districtRoof.generateMipmaps = false
  districtRoof.needsUpdate = true
  const mat = new T.ShaderMaterial({
    uniforms: {
      ...u,
      districtRoof: { value: districtRoof },
      districtBounds: { value: new T.Vector4(...bounds) }
    },
    vertexShader: vertex,
    fragmentShader: fragment,
    side: T.DoubleSide
  })
  const group = new T.Group()
  group.name = 'Warsaw landmark towers'
  group.add(varso(mat), zlota(mat), spire(mat), intercontinental(mat), centralna(mat), tarasy(mat))
  return group
}

// Expand the wall ribbon a few centimetres beyond the glazing. The outline
// is convex along both office crescents except at their inner arc.
function ribbon(g, loop, z, h, paint, emissive = 0) {
  const area = loop.reduce(
    (a, p, i) => a + p[0] * loop[(i + 1) % loop.length][1] - p[1] * loop[(i + 1) % loop.length][0],
    0
  )
  const rim = loop.map((p, i) => {
    const a = loop[(i + loop.length - 1) % loop.length],
      b = loop[(i + 1) % loop.length]
    const k = (Math.sign(area) * 0.13) / Math.max(0.05, length(a, b))
    return [p[0] + k * (b[1] - a[1]), p[1] - k * (b[0] - a[0])]
  })
  g.walls(rim, z, z + h, paint, 0, emissive)
}

function tarasy(material) {
  const g = new Model()
  for (const [id, lo, hi, loop] of mallParts) {
    const base = lo || -2
    if ([178730038, 178730040, 178730042].includes(id)) {
      // The Skylight tower faces Emilii Plater. Lumen follows the curved
      // northern edge of the mall in two separated office crescents.
      const tall = id === 178730042
      const pitch = (hi - lo) / (tall ? 26 : 10)
      g.prism(loop, base, hi, tall ? 0xabcee1 : 0xaccad8, 4, 1.82, 1.35, pitch, lo, 0x89959f)
      for (let z = lo + pitch; z < hi - 0.4; z += pitch)
        ribbon(g, loop, z - 0.2, 0.32, tall ? 0xa2adb3 : 0x9ca8af, 0.065)
      ribbon(g, loop, hi - 0.65, 0.99, silver, 0.18)
      g.rail(loop, hi + 0.34, 0.13, steel, 0.14)
      continue
    }
    if (id === 475082808) {
      // Circular entrance pavilion and recessed upper lights.
      g.prism(loop, base, hi, 0x9cb4bf, 1, 1.6, 1.35, 5, 0, 0xd4d8d6)
      for (let z = 5; z <= 30; z += 5) ribbon(g, loop, z - 0.41, 0.46, silver, 0.23)
      continue
    }
    if (id === 479443060) {
      g.prism(loop, lo, hi, 0x859eab, 1, 1.2, 1.5, 2, lo, 0x526978)
      g.rail(loop, hi, 0.123, silver, 0.28)
      continue
    }
    if (id === 475149146) {
      g.prism(loop, base, hi, 0x71777c)
      continue
    }
    if (id === 479443038 || id === 479443064) {
      g.prism(loop, base, hi, id === 479443038 ? 0x8c9793 : 0xc2c3bd, 5, 0.79, 1.07, 5, lo, 0x969c80)
      for (const z of [14.2, 17.4, 32.5, 34.8]) ribbon(g, loop, z, 0.48, silver, 0.12)
      continue
    }
    if (id === 2902321688) {
      g.prism(loop, lo, hi, 0x829394, 5, 1.7, 1.44, 4, lo, 0xabc6c5)
      ribbon(g, loop, hi - 0.29, 0.42, silver)
      continue
    }
    if ([479443036, 476634556, 476634546, 476634554, 1966536264, 475133564, 2902321726].includes(id)) {
      if (!lo) g.prism(loop, base, 4.2, 0xa5ccdc, 1, 2.4, 1.35, 4.2)
      g.prism(loop, lo || 4.2, hi, 0xc0b4a1, 0, 0.08)
      for (let z = 4.4; z < hi; z += 4.2) ribbon(g, loop, z - 0.19, 0.28, 0x6a6e6c, 0.15)
      continue
    }
    g.prism(loop, base, hi, 0x899899, hi - lo > 6 ? 1 : 0, 0.085, 1.63, 3.98, lo)
  }
  g.block(89, -8.1, 106.24, 39, 16.3, 2.46, 0x65727b)
  for (let i = 0; i < 6; i++) {
    const x = 75 + i * 5.4
    g.block(x, -7.75, 107.78, 4.7, 10.75, 0.9, steel)
    for (const y of [-10.2, -5.3]) g.tube([x, y, 108.18], [x, y, 108.37], 1.61, graphite, 0, 1.58, 8)
  }
  for (const [x, y, a] of [
    [-52, 47, -0.79],
    [-24, 65, -0.48],
    [47, 68, -0.46],
    [77, 47, -0.84]
  ]) {
    g.block(x, y, 55.8, 18, 8, 1.63, 0x687275, 0.05, a)
    for (let i = -1; i < 2; i++)
      g.block(x + i * 5.2 * cos(a), y + i * 5.2 * sin(a), 56.87, 4.5, 6.91, 0.54, steel, 0.01, a)
  }
  // Faceted double-curved gridshell and tapered glass skirt down to the
  // pedestrian entrance. Each panel normal comes from its own three joints.
  for (let i = 0; i < triangles.length; i++) {
    const [a, b, c] = triangles[i]
    g.put(nodes[a], 0xa4cde4, 6, i, 0, 0)
    g.put(nodes[b], 0xa4cde4, 6, i, 1, 0)
    g.put(nodes[c], 0xa4cde4, 6, i, 0, 1)
  }
  for (let i = 0; i < rimCount; i++) {
    const a = nodes[i],
      b = nodes[(i + 1) % rimCount]
    g.face(point(a, 2.96), point(b, 2.96), b, a, 0x9ecfd6, 1.3, 1, 0, 1, 0, (a[2] + b[2] - 6) / 8)
    g.tube(a, b, 0.13, steel, 0.28, 0.13, 4)
    if (i % 3 === 0) g.tube(point(a, 2.9), a, 0.116, silver, 0.16, 0.12, 4)
  }
  return g.finish(material, 21.00244, 52.22998, 0.335, 18, 'Złote Tarasy')
}

function stationLetters(g, side, z) {
  const strokes = {
    W: [
      [
        [0, 1],
        [0.2, 0],
        [0.5, 0.72],
        [0.8, 0],
        [1, 1]
      ]
    ],
    A: [
      [
        [0, 0],
        [0.5, 1],
        [1, 0]
      ],
      [
        [0.19, 0.4],
        [0.81, 0.4]
      ]
    ],
    R: [
      [
        [0, 0],
        [0, 1],
        [0.69, 1],
        [0.96, 0.89],
        [0.96, 0.64],
        [0.69, 0.51],
        [0, 0.51]
      ],
      [
        [0.52, 0.51],
        [1, 0]
      ]
    ],
    S: [
      [
        [1, 0.88],
        [0.82, 1],
        [0.17, 1],
        [0, 0.86],
        [0, 0.61],
        [0.17, 0.5],
        [0.82, 0.5],
        [1, 0.39],
        [1, 0.14],
        [0.82, 0],
        [0.17, 0],
        [0, 0.12]
      ]
    ],
    Z: [
      [
        [0, 1],
        [1, 1],
        [0, 0],
        [1, 0]
      ]
    ],
    C: [
      [
        [1, 0.84],
        [0.81, 1],
        [0.22, 1],
        [0, 0.81],
        [0, 0.19],
        [0.22, 0],
        [0.81, 0],
        [1, 0.16]
      ]
    ],
    E: [
      [
        [1, 1],
        [0, 1],
        [0, 0],
        [1, 0]
      ],
      [
        [0, 0.5],
        [0.86, 0.5]
      ]
    ],
    N: [
      [
        [0, 0],
        [0, 1],
        [1, 0],
        [1, 1]
      ]
    ],
    T: [
      [
        [0, 1],
        [1, 1]
      ],
      [
        [0.5, 1],
        [0.5, 0]
      ]
    ],
    L: [
      [
        [0, 1],
        [0, 0],
        [1, 0]
      ]
    ]
  }
  const msg = 'WARSZAWA CENTRALNA'
  for (let i = 0; i < msg.length; i++) {
    const x = 3 - side * (i - msg.length / 2) * 3.05
    const p = ([u, v]) => [x - side * 2.08 * u, 1.2 + 43.1 * side, z + 0.4 + 2.68 * v]
    for (const stroke of strokes[msg[i]] || [])
      for (let k = 1; k < stroke.length; k++)
        g.tube(p(stroke[k - 1]), p(stroke[k]), 0.166, 0xf5f8ff, 1.16, 0.166, 4)
    if (msg[i] !== ' ') g.block(x - side, 1.2 + 43 * side, z + 0.31, 0.103, 0.15, 0.68, graphite)
  }
}

function centralna(material) {
  const g = new Model()
  for (const [id, lo, hi, loop] of stationParts) {
    const base = lo || -2
    if (id === 419379096) continue
    if (id === 453545660) {
      g.prism(loop, lo, hi, 0x5e676a, 0.0, 0.09)
      continue
    }
    if (id === 452312116 || id === 452312118) {
      g.prism(loop, lo, hi, 0xabaea9, 5, 1.6, 1.32, 4.1, lo)
      for (const z of [3.3, 7.27, 11.31]) ribbon(g, loop, z, 0.22, silver, 0.21)
      continue
    }
    if (id === 452312110 || hi <= 3.3) {
      g.prism(loop, base, hi, 0xb7d2dc, 1, 1.43, 1.54, id === 452312110 ? 5.85 : 3.3, lo)
      ribbon(g, loop, hi - 0.33, 0.34, graphite, 0.27)
      continue
    }
    g.prism(loop, base, hi, lo ? 0x6f7473 : 0xc3bfb3, 0, 0.095)
  }
  for (const side of [-1, 1]) {
    const y = 1.1 + side * 25.8
    for (let i = -23; i <= 23; i++) g.block(1 + i * 1.52, y, 9.17, 0.091, 0.14, 11.68, 0x363f45, 0.11)
    for (const z of [3.38, 7.28, 11.18, 14.89]) g.block(1, y, z, 70.67, 0.24, 0.21, graphite, 0.12)
    for (const x of [-7, 13]) {
      g.block(x, y + side * 0.65, 3.54, 11.69, 2.16, 0.38, 0xc1c5c6, 0.35)
      g.block(x, y + side * 1.8, 3.46, 10.8, 0.14, 0.15, 0xffedcf, 1.06)
    }
  }
  // The mapped eaves describe the actual change of width at each fold.
  // Intersect each surveyed cross-section with the two edges. Curved margins
  // cantilever outward from the hall, with thin standing seams on the top.
  const outline = stationParts.find(([id]) => id === 419379096)[3]
  const sections = [...new Set(outline.map(([, y]) => y))].sort((a, b) => a - b)
  const span = (y) => {
    const xs = []
    for (let i = 0; i < outline.length; i++) {
      const a = outline[i],
        b = outline[(i + 1) % outline.length]
      if (y === a[1]) xs.push(a[0])
      else if ((a[1] < y && b[1] > y) || (a[1] > y && b[1] < y))
        xs.push(interval(a[0], b[0], (y - a[1]) / (b[1] - a[1])))
    }
    return [Math.min(...xs), Math.max(...xs)]
  }
  // End edges are nearly parallel in the local axes. Align their extrema to
  // the measured corner sections to avoid any sliver at the parapet.
  const h = (y) => 18.38 + 2.38 * Math.pow(Math.max(0, (Math.abs(y - 1.2) - 25.2) / 18), 1.68)
  const roof = (y) => {
    const [l, r] = y <= -41.84 ? [-63.04, 69.05] : y >= 44.26 ? [-62.94, 69.15] : span(y)
    return [
      [l, y, h(y)],
      [r, y, h(y)],
      [r, y, h(y) - 1.78],
      [l, y, h(y) - 1.78]
    ]
  }
  const ys = [sections[0], ...sections.filter((y) => y > -41.84 && y < 44.26), sections.at(-1)]
  const strips = ys.map(roof)
  for (let j = 1; j < strips.length; j++) {
    const a = strips[j - 1],
      b = strips[j]
    g.face(a[0], a[1], b[1], b[0], 0xbdc7ce, 0.055)
    g.face(a[2], a[3], b[3], b[2], 0x7d807b, 0.126)
    for (const k of [0, 1]) {
      g.face(a[k], b[k], b[3 - k], a[3 - k], steel, 0.18)
      g.tube(a[k], b[k], 0.17, silver, 0.23, 0.17, 4)
    }
  }
  for (const side of [-1, 1]) {
    const [a, b, c, d] = side === -1 ? strips[0] : strips.at(-1)
    g.face(a, b, c, d, 0xaab4be, 0.22)
    g.tube(a, b, 0.19, silver, 0.17, 0.19, 4)
    g.tube(c, d, 0.156, 0xe9ebee, 0.69, 0.156, 4)
    stationLetters(g, side, a[2])
  }
  for (let i = -19; i <= 19; i++) {
    const y = 1.2 + i * 2.14
    const [l, r] = span(y)
    const major = i % 6 === 0
    g.block(
      (l + r) * 0.5,
      y,
      h(y) + 0.042,
      r - l - 0.38,
      major ? 0.31 : 0.11,
      major ? 0.176 : 0.092,
      major ? 0x86939e : 0x9eabb3,
      0.07
    )
  }
  return g.finish(material, 21.00314, 52.2288, 0.335, 6, 'Warszawa Centralna')
}
