'use strict';
const fs=require('node:fs'),path=require('node:path');
function uiVerify(sources){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify({a,b}));n++};
 const make=new Function(`
 let gold=100,storyStage=15,battleItems={potion:2,ether:0};let activeElement=null,modal=null;const window={dispatchEvent(){},FieldTalk:{flag:()=>false},Quest:{state:()=>''}};const FieldTalk=window.FieldTalk,Quest=window.Quest,CustomEvent=function(){};let Inventory,EquipmentManager,Shop;
 function button(key,val,disabled=false){return {dataset:{[key]:val},disabled,focus(){activeElement=this},onclick:null}}
 function createModal(){return {id:'',style:{},setAttribute(){},buttons:[],set innerHTML(v){this.html=v;this.buttons=[button('shopClose',''),...Array.from(v.matchAll(/data-shop-mode="([^"]+)"/g),m=>button('shopMode',m[1])),...Array.from(v.matchAll(/data-shop-buy="([^"]+)"\\s*([^>]*)>/g),m=>button('shopBuy',m[1],m[2].includes('disabled')))]},get innerHTML(){return this.html},querySelectorAll(q){if(q==='[data-shop-mode]')return this.buttons.filter(b=>'shopMode'in b.dataset);if(q==='[data-shop-buy]')return this.buttons.filter(b=>'shopBuy'in b.dataset);if(q==='button:not([disabled])')return this.buttons.filter(b=>!b.disabled);return []},querySelector(q){if(q==='[data-shop-close]')return this.buttons[0];if(q==='[data-shop-buy]:not([disabled])')return this.buttons.find(b=>'shopBuy'in b.dataset&&!b.disabled);const m=q.match(/data-shop-mode="([^"]+)"/);return m?this.buttons.find(b=>b.dataset.shopMode===m[1]):null}}}
 const document={getElementById:()=>modal,createElement:()=>createModal(),body:{append(m){modal=m}},get activeElement(){return activeElement}};
 ${sources[3]}\n${sources[4]}\n${sources[5]}\n${sources[2]}\nInventory=window.Inventory;\n${sources[0]}\nEquipmentManager=window.EquipmentManager;\n${sources[1]}\nShop=window.Shop;return {Shop,Inventory,get gold(){return gold},get modal(){return modal},get activeElement(){return activeElement}};`);
 const x=make();eq(x.Shop.open('rilde_general'),true);eq(x.modal.style.display,'block');
 let b=x.modal.buttons.find(b=>b.dataset.shopBuy==='potion');b.onclick();eq(x.gold,80);eq(x.Inventory.count('potion'),3);b.onclick();eq(x.gold,80);
 x.modal.buttons.find(b=>b.dataset.shopMode==='sell').onclick();eq(x.modal.innerHTML.includes('aria-pressed="true">売る'),true);eq(x.activeElement.dataset.shopMode,'sell');
 b=x.modal.buttons.find(b=>b.dataset.shopBuy==='potion');b.onclick();eq(x.gold,90);eq(x.Inventory.count('potion'),2);b.onclick();eq(x.gold,90);
 eq(x.modal.buttons.some(b=>b.dataset.shopBuy==='ether'),false);x.modal.onkeydown({key:'Escape'});eq(x.modal.style.display,'none');x.Shop.open('rilde_general');eq(x.modal.innerHTML.includes('aria-pressed="true">買う'),true);return n;
}
const sources=["js/equipment.js","js/shop.js","js/inventory.js","js/data/equipment-data.js","js/data/item-data.js","js/data/shop-data.js"].map(p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8'));
console.log('GAMEPLAY-R09 simulated shop modal assertions PASS: '+uiVerify(sources));
