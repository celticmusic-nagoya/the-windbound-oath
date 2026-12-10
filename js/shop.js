/* Shop: buying (logic) + a small modal (UI). Data: js/data/shop-data.js. Gold lives in the legacy global `gold`.
 * Shop.open(shopId) is triggered from a talk choice effect {shop:'rilde_general'} (see js/field/field-talk.js).
 * buy() -> {ok, reason?, item?}  reasons: closed | unknown | owned | gold | max */
(function () {
  'use strict';
  const D = window.ShopData, own = (o,k) => Object.prototype.hasOwnProperty.call(o,k), def = id => own(window.EquipmentData.items,id) ? window.EquipmentData.items[id] : own(window.ItemData.items,id) ? window.ItemData.items[id] : null;
  const stage = () => (typeof storyStage === 'number' ? storyStage : 0);
  const shop = id => own(D.shops,id) ? D.shops[id] : null;
  const isOpen = id => { const s = shop(id); return Boolean(s) && stage() >= s.openFrom; };
  function stock(id) {
    const s = shop(id); if (!s || !isOpen(id)) return [];
    const gate = e => (e.candidateOnly!==true || (window.WINDBOUND_DEV===true && window.GameplayCatalogTrial===true)) && (!e.joined || (typeof PartyManager !== 'undefined' && PartyManager.members?.[e.joined]?.joined===true)) && stage() >= (e.minStage ?? s.openFrom) && (!e.flag || Boolean(window.FieldTalk && FieldTalk.flag(e.flag))) && (!e.quest || (window.Quest && Quest.state(e.quest.id) === e.quest.state));
    return s.stock.filter(e => def(e.id) && gate(e)).map(e => ({...e, ...def(e.id), id: e.id, price: e.price, equip: Boolean(window.EquipmentData.items[e.id])}));
  }
  const qtyOK = n => Number.isSafeInteger(n) && n >= 1 && n <= 99;
  const moneyOK = n => Number.isSafeInteger(n) && n >= 0;
  const tradeable = e => e && moneyOK(e.price) && e.price > 0 && !e.locked && (e.equip || e.kind === 'consumable');
  function buy(shopId, itemId, quantity = 1) {
    const e = stock(shopId).find(x => x.id === itemId);
    if (!shop(shopId)) return {ok: false, reason: 'unknown'};
    if (!isOpen(shopId) || !e) return {ok: false, reason: 'closed'};
    if (!qtyOK(quantity) || !tradeable(e)) return {ok:false,reason:'invalid'};
    if (e.equip && (quantity !== 1 || EquipmentManager.owned(itemId) >= 1)) return {ok: false, reason: 'owned'};
    const count=Inventory.count(itemId), price=e.price*quantity;
    if (!moneyOK(count) || count+quantity>99) return {ok:false,reason:'max'};
    if (!moneyOK(gold) || !moneyOK(price) || gold<price) return {ok:false,reason:'gold'};
    if (!Inventory.add(itemId,quantity)) return {ok:false,reason:'invalid'};
    gold-=price;
    return {ok:true,item:itemId,price,quantity};
  }
  // R09 candidate: sell only stock currently unlocked at this shop; no quest/unique story items.
  // Half-price is provisional, not canonical balance. Same shop buy/sell cannot generate gold.
  function sellStock(id){
    return stock(id).filter(e=>tradeable(e)&&Inventory.count(e.id)>0).map(e=>({...e,price:Math.floor(e.price/2)})).filter(e=>e.price>0);
  }
  function sell(shopId,itemId,quantity=1){
    if(!shop(shopId))return {ok:false,reason:'unknown'};
    if(!isOpen(shopId))return {ok:false,reason:'closed'};
    if(!qtyOK(quantity))return {ok:false,reason:'invalid'};
    const e=sellStock(shopId).find(x=>x.id===itemId);
    if(!e)return {ok:false,reason:'not_sellable'};
    const count=Inventory.count(itemId),price=e.price*quantity;
    if(!moneyOK(count)||count<quantity)return {ok:false,reason:'not_in_bag'};
    if(!moneyOK(gold)||!moneyOK(price)||!moneyOK(gold+price))return {ok:false,reason:'gold'};
    if(!Inventory.take(itemId,quantity))return {ok:false,reason:'not_in_bag'};
    gold+=price;return {ok:true,item:itemId,price,quantity};
  }
  const REASON = {owned: 'すでに持っている。', gold: 'お金が足りない。', max: 'これ以上は持てない。', closed: '今は売っていない。', invalid:'取引条件が不正です。', not_sellable:'この店では売却できない。', not_in_bag:'バッグに必要数がない。'};
  const esc = t => String(t).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const MODS = {maxHp: 'HP', maxMp: 'MP', atk: 'ATK', def: 'DEF', mag: 'MAG', spd: 'SPD', cri: 'CRI'};
  let msg = '', mode='buy';
  function ui(id) {
    let m = document.getElementById('shopModal');
    if (!m) { m = document.createElement('div'); m.id = 'shopModal'; m.setAttribute('role', 'dialog'); m.setAttribute('aria-modal', 'true'); document.body.append(m); }
    const s = shop(id), list = mode==='sell'?sellStock(id):stock(id);
    m.innerHTML = `<div class="shopPanel"><div class="shopHead"><h3>${esc(s.name)}</h3><span class="shopGold">所持金 <b data-shop-gold>${gold}</b> G</span><button type="button" data-shop-close>閉じる</button></div>
      <div class="shopHead"><button type="button" data-shop-mode="buy" aria-pressed="${mode==='buy'}">買う</button><button type="button" data-shop-mode="sell" aria-pressed="${mode==='sell'}">売る</button></div><div class="shopList">${list.map(e => {
        const owned = mode==='buy' && e.equip && EquipmentManager.owned(e.id) >= 1, can = mode==='sell' ? Inventory.count(e.id)>0 : !owned && gold>=e.price && Inventory.count(e.id)<99;
        const mods = e.equip ? Object.entries(e.mods || {}).map(([k, v]) => MODS[k] + (v > 0 ? '+' : '') + v).join(' ') || '補正なし' : '';
        return `<div class="shopRow"><div><b>${esc(e.name)}</b>${e.equip ? ' <small>(' + esc(window.EquipmentData.slotNames[e.slot]) + ')</small>' : ' <small>所持 ' + Inventory.count(e.id) + '</small>'}<br><small>${esc(e.desc)}</small>${mods ? '<br><small>' + mods + '</small>' : ''}</div><div class="shopPrice">${e.price} G</div><button type="button" data-shop-buy="${e.id}" ${can ? '' : 'disabled'}>${owned ? '購入済み' : mode==='sell'?'売る':'買う'}</button></div>`;
      }).join('')}</div><p class="shopMsg" role="status" aria-live="polite"><small>${esc(msg)}</small></p></div>`;
    msg = ''; m.style.display = 'block';
    m.querySelector('[data-shop-close]').onclick = close;
    m.querySelectorAll('[data-shop-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.shopMode==='sell'?'sell':'buy';ui(id);m.querySelector('[data-shop-mode="'+mode+'"]').focus();});
    m.querySelectorAll('[data-shop-buy]').forEach(b => b.onclick = () => { if(b.disabled)return;b.disabled=true;const r = mode==='sell'?sell(id,b.dataset.shopBuy):buy(id, b.dataset.shopBuy); msg = r.ok ? def(r.item).name + (mode==='sell'?'を売った。':'を買った。') : REASON[r.reason] || ''; ui(id); const n = m.querySelector('[data-shop-buy]:not([disabled])') || m.querySelector('[data-shop-close]'); n.focus(); });
    m.onkeydown = e => {
      if (e.key === 'Escape') { close(); return; }
      const k = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[e.key]; if (!k) return;
      const all = [...m.querySelectorAll('button:not([disabled])')], i = all.indexOf(document.activeElement); if (i < 0) return;
      e.preventDefault(); all[(i + k + all.length) % all.length].focus();
    };
    (m.querySelector('[data-shop-buy]:not([disabled])') || m.querySelector('[data-shop-close]')).focus();
  }
  function close() { const m = document.getElementById('shopModal'); if (m) m.style.display = 'none'; window.dispatchEvent(new CustomEvent('shop-close')); }
  function open(id) { if (!isOpen(id)) return false; mode='buy'; ui(id); return true; }
  window.Shop = Object.freeze({open, close, buy, sell, sellStock, stock, isOpen});
})();
