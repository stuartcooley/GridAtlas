import {geoAlbersUsa} from 'd3-geo';import fs from 'fs';
const f='/home/claude/gridatlas/site/data/dcmap.json';const d=JSON.parse(fs.readFileSync(f));
const p=geoAlbersUsa().scale(1230.16).translate([515.77,295.52]);let miss=0;
for(const r of d.rows){const q=p([r[3],r[2]]);if(!q){miss++;r[7]=null;r[8]=null}else{r[7]=+q[0].toFixed(1);r[8]=+q[1].toFixed(1)}}
d.fields.push('x_us','y_us');d.proj='d3 geoAlbersUsa scale 1230.16 translate [515.77,295.52] (fitted to us_states.json; max error 1.3 px)';
fs.writeFileSync(f,JSON.stringify(d));console.log(d.rows.length,'missing',miss);
