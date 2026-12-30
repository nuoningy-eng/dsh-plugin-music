const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

const parseHex = s => {
  const t = typeof s === 'string' && /^#[0-9a-fA-F]{6}$/.test(s) ? s : '#087657';
  return [1, 3, 5].map(i => parseInt(t.slice(i, i + 2), 16));
};

const toHsl = rgb => {
  let [r, g, b] = rgb.map(v => v / 255);
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  if (!d) return [0, 0, l * 100];
  const s = l > .5 ? d / (2 - mx - mn) : d / (mx + mn);
  const h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [h * 60, s * 100, l * 100];
};

const toRgb = ([h, s, l]) => {
  h = ((h % 360) + 360) % 360;
  s = clamp(s, 0, 100) / 100;
  l = clamp(l, 0, 100) / 100;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs((h / 60) % 2 - 1));
  const m = l - c / 2;
  let r = 0, g = 0, b = 0;
  if (h < 60) [r, g, b] = [c, x, 0];
  else if (h < 120) [r, g, b] = [x, c, 0];
  else if (h < 180) [r, g, b] = [0, c, x];
  else if (h < 240) [r, g, b] = [0, x, c];
  else if (h < 300) [r, g, b] = [x, 0, c];
  else [r, g, b] = [c, 0, x];
  return [r + m, g + m, b + m].map(v => Math.round(clamp(v, 0, 1) * 255));
};

const lum = rgb => {
  const a = rgb.map(v => {
    v /= 255;
    return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  });
  return .2126 * a[0] + .7152 * a[1] + .0722 * a[2];
};

const contrast = (a, b) => {
  const x = lum(a), y = lum(b);
  return (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
};

const fit = (h, s, l, step, bgs) => {
  let c = toRgb([h, s, l]);
  for (let i = 0; i < 101 && !bgs.every(b => contrast(c, b) >= 4.5); i++) {
    l = clamp(l + step, 0, 100);
    c = toRgb([h, s, l]);
  }
  return c;
};

const hex = rgb => '#' + rgb.map(v => v.toString(16).padStart(2, '0')).join('');

export function palette(accent, dark) {
  const d = dark === true;
  const [h, sat] = toHsl(parseHex(accent));
  const s = sat;
  const bg = toRgb([h, Math.min(s * (d ? .22 : .18), d ? 24 : 16), d ? 8.5 : 97.5]);
  const soft = toRgb([h, Math.min(s * (d ? .26 : .22), d ? 28 : 20), d ? 12 : 94.5]);
  const pale = toRgb([h, Math.min(s * (d ? .4 : .35), d ? 42 : 35), d ? 18 : 90.5]);
  const pop = toRgb([h, Math.min(s * (d ? .16 : .12), d ? 18 : 12), d ? 11 : 99]);
  const bgs = [bg, soft, pale, pop];
  const step = d ? 1 : -1;
  const ink = fit(h, Math.min(s * .18, 18), d ? 96 : 12, step, bgs);
  const dim = fit(h, Math.min(s * .16, 16), d ? 74 : 34, step, bgs);
  const spot = fit(h, Math.min(s, 85), d ? 64 : 42, step, bgs);
  const warm = fit(28, 78, d ? 70 : 38, step, bgs);
  const line = toRgb([h, Math.min(s * .35, 30), d ? 24 : 86]);
  return {
    bg: hex(bg), ink: hex(ink), dim: hex(dim), line: hex(line),
    spot: hex(spot), pale: hex(pale), pop: hex(pop), soft: hex(soft), warm: hex(warm)
  };
}

// Vote by area in the visible part of the cover. Neighbouring hue bins share
// votes, including across red at 0/360 degrees. Tiny vivid accents stay local.
export function artworkColor(pixels,width,height){
  const bins=Array.from({length:36},()=>({weight:0,rgb:[0,0,0]}))
  for(let y=0;y<height;y++)for(let x=0;x<width;x++){
    const i=4*(y*width+x)
    const rgb=[pixels[i],pixels[i+1],pixels[i+2]]
    const spread=Math.max(...rgb)-Math.min(...rgb)
    if(pixels[i+3]<128||spread<12)continue
    const [h,s,l]=toHsl(rgb)
    if(l<6||l>94||s<10)continue
    const visible=(.65+.7*(x+.5)/width)*(1.4-.9*(y+.5)/height)
    const weight=visible*Math.min(1,spread/48)*pixels[i+3]/255
    const bin=bins[Math.round(h/10)%36]
    bin.weight+=weight
    rgb.forEach((v,k)=>bin.rgb[k]+=v*weight)
  }
  let best=0,dominant=''
  for(let i=0;i<bins.length;i++){
    const sum=[0,0,0]
    let score=0
    for(let j=-3;j<=3;j++){
      const bin=bins[(i+j+36)%36],factor=4-Math.abs(j)
      score+=bin.weight*factor
      bin.rgb.forEach((v,k)=>sum[k]+=v*factor)
    }
    if(score>best){
      best=score
      const [h,s]=toHsl(sum.map(v=>v/score))
      dominant=hex(toRgb([h,clamp(s,32,66),50]))
    }
  }
  return dominant
}
