// Resource ownership for isolated static Three.js environment leases.
// Extends #608's distinct-resource traversal to overlapping area lifetimes.
// Excludes skinned/morphing/shader-managed meshes until their owners are qualified.
export function createAreaResources({isBitmap = x => typeof ImageBitmap !== 'undefined' && x instanceof ImageBitmap} = {}) {
  const counts = new Map(), retired = new WeakSet(), roots = new WeakSet();
  function acquire(root, target) {
    if (!root || typeof root.traverse !== 'function' || roots.has(root) || retired.has(root)) throw Error('fresh root required');
    const resources = new Map();
    function add(x, method = 'dispose') {
      if (!x || typeof x[method] !== 'function' || retired.has(x)) throw Error('invalid or retired resource');
      if (resources.has(x) && resources.get(x) !== method) throw Error('conflicting disposal contract');
      resources.set(x, method);
    }
    function texture(t) {
      add(t);
      const image = t.source?.data;
      for (const item of Array.isArray(image) ? image : [image]) if (isBitmap(item)) add(item, 'close');
    }
    root.traverse(o => {
      if (o.skeleton || o.isSkinnedMesh || o.morphTexture || o.morphTargetInfluences?.length) throw Error('unsupported animated resource');
      if (o.isInstancedMesh) add(o);
      if (o.geometry) add(o.geometry);
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (!m) continue;
        if (m.isShaderMaterial || m.isRawShaderMaterial || m.uniforms) throw Error('shader-managed resources need a qualified owner');
        add(m);
        for (const v of Object.values(m)) if (v?.isTexture) texture(v);
      }
    });
    // Do not take partial ownership if discovery fails.
    for (const [x, method] of resources) if (counts.has(x) && counts.get(x).method !== method) throw Error('conflicting shared resource');
    roots.add(root);
    for (const [x, method] of resources) {
      const old = counts.get(x);
      if (old) old.refs++;
      else counts.set(x, {refs:1,method});
    }
    let released = false;
    return Object.freeze({root,target,release() {
      if (released) return;
      released = true; retired.add(root);
      const due = [], errors = [];
      for (const x of resources.keys()) {
        const state = counts.get(x);
        if (!state || state.refs < 1) { errors.push(Error('resource reference underflow')); continue; }
        if (--state.refs === 0) { counts.delete(x); retired.add(x); due.push([x,state.method]); }
      }
      // Dispose GPU-facing texture/material/geometry objects before closing shared bitmap data.
      due.sort((a,b) => Number(a[1]==='close') - Number(b[1]==='close'));
      for (const [x,method] of due) { try { x[method](); } catch(e) { errors.push(e); } }
      if (errors.length) throw new AggregateError(errors,'area resource release failed');
    }});
  }
  return Object.freeze({acquire,get resourceCount(){return counts.size;},refs(x){return counts.get(x)?.refs??0;}});
}
