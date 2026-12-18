'use strict';
const PINS={
  "js/data/equipment-data.js": {
    "path": "js/data/equipment-data.js",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "96a152192e48f1908645d66caae528acdfa0914f"
  },
  "js/data/item-data.js": {
    "path": "js/data/item-data.js",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "3d5fb397992fa1de5b44281810c718969b7c6e02"
  },
  "js/inventory.js": {
    "path": "js/inventory.js",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "0e29300f7667d8893dbb0e7d78f26ee2577b19ab"
  },
  "js/equipment.js": {
    "path": "js/equipment.js",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "e1d91410aca10c2a0a41d11ff1d7a5016e862982"
  },
  "tools/gameplay/field-item-victory-r31-patch.cjs": {
    "path": "tools/gameplay/field-item-victory-r31-patch.cjs",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "d54d5f9da9dee42bbf54dbe7adffc70a79fbaac3"
  },
  "tools/gameplay/field-result-recovery-r32-patch.cjs": {
    "path": "tools/gameplay/field-result-recovery-r32-patch.cjs",
    "ref": "95bfd9078b18cd4364fb19b4a99e7b4f8800557e",
    "sha": "abdbc72073f5dd25c881058992c21712dabc3c16"
  },
  "index.html": {
    "path": "index.html",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "205f0af5e238f80cab72eb29164bd089c37eaedf"
  },
  "rollback-catalog": {
    "path": "js/data/equipment-data.js",
    "ref": "6ae52ac473e0c0acb43f7a311b4ee36299a79072",
    "sha": "df15a5a0876eb339fee72b0c30760d6f16715ab9"
  },
  "js/gameover-policy.js": {
    "path": "js/gameover-policy.js",
    "ref": "fcc6dc6f2759ef806e6e65029e7571eff9e2b415",
    "sha": "70b605bc17d02acc32e649d07742c1f41fc50f7c"
  }
};

function build(files){
 const load=p=>{const m={exports:{}};new Function('module','require',files[p])(m,()=>{throw Error('unexpected require')});return m.exports};
 const html=load('tools/gameplay/field-result-recovery-r32-patch.cjs')(load('tools/gameplay/field-item-victory-r31-patch.cjs')(files['index.html']));
 const slice=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);if(i<0||j<i)throw Error('anchors');return html.slice(i,j)};
 return [
 "const window={dispatchEvent(){},LoadCoordinator:{generation:0},MossForest:{monsterResult(){}}};const CustomEvent=function(){};const MossForest=window.MossForest;let battleItems={potion:4,ether:2};",
 files['js/data/equipment-data.js'],files['js/data/item-data.js'],files['js/inventory.js'],files['js/equipment.js'],
 "const EquipmentManager=window.EquipmentManager;",
 slice('const CHARACTER_DB=','// R20 review-only'),slice('function finishAttackBattle(','$(\'#attackFiona\').onclick'),slice('function consumeBattleResult(','$(\'#resultContinue\').onclick=()=>false;'),
 files['js/gameover-policy.js']
 ].join('\n');
}
module.exports={build,PINS};
