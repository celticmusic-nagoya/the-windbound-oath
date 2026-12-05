// Local provisional exclusion query. No placement authorization or world conversion.
export function buildMasks(audit, params) {
  if(audit.schema!=="two.build.scenic_interface_audit.v1" || params.frame!=="PROVISIONAL_V11_LOCAL_BU") throw Error("unqualified frame");
  for(const k of ["buildingMarginBU","roadHalfWidthBU","doorHalfWidthBU"])if(!Number.isFinite(params[k])||params[k]<0)throw Error("explicit nonnegative local parameter required");
  const phases=["peaceful","burning","ruin"], keys=Object.keys(audit.states.peaceful.buildings).sort();
  const boxes=[];
  for(const key of keys){
    const records=phases.map(s=>audit.states[s].buildings[key]);
    if(records.some(x=>!x))throw Error("missing phase");
    const a=[0,1].map(i=>Math.min(...records.map(x=>x.render_bounds[0][i]))-params.buildingMarginBU);
    const b=[0,1].map(i=>Math.max(...records.map(x=>x.render_bounds[1][i]))+params.buildingMarginBU);
    boxes.push({id:"BUILD:"+key,lo:a,hi:b});
    const ext=Object.entries(records[0].door_anchors).find(([n])=>n.endsWith("_EXT"));
    if(!ext)throw Error("missing external anchor");
    const [x,y]=ext[1].matrix_world.slice(0,2).map(row=>row[3]);
    const w=params.doorHalfWidthBU;
    boxes.push({id:"APPROACH:"+key,lo:[x-w,Math.min(0,y)-w],hi:[x+w,Math.max(0,y)+w]});
  }
  boxes.push({id:"ROAD:CENTRAL_ONLY",lo:[-32.5,-params.roadHalfWidthBU],hi:[42.5,params.roadHalfWidthBU]});
  return {frame:params.frame,params,boxes,status:"LOCAL_PARTIAL_MASK_ONLY",missing:["HOME measured envelope","actual terrain and route polygon","water","slope","world unit conversion","ECO actual footprint and root contact"]};
}

export function classifyPlant(mask, plant) {
  if(plant.frame!==mask.frame || ![plant.x,plant.y,plant.radius].every(Number.isFinite)||plant.radius<0) return {status:"HOLD_INVALID_FRAME_OR_FOOTPRINT",hits:[]};
  const hits=mask.boxes.filter(b=>Math.hypot(Math.max(b.lo[0]-plant.x,0,plant.x-b.hi[0]),Math.max(b.lo[1]-plant.y,0,plant.y-b.hi[1]))<=plant.radius).map(b=>b.id);
  return {status:hits.length?"EXCLUDE":"CLEAR_PARTIAL_MASK_ONLY",hits};
}
