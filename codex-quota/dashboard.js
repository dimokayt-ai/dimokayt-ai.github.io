"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const knownPlans=new Set(["free","go","plus","pro","business","team","enterprise","edu","unknown","pro100","pro200","pro500","businessstandard","businesspremium"]);
  let snapshot=null;
  const validNumber=(n,min,max)=>typeof n==="number"&&Number.isFinite(n)&&n>=min&&n<=max;
  function validate(raw) {
    if(!raw||raw.schema!==1||raw.source!=="codex-app-server"||!validNumber(raw.checkedAt,0,4102444800)||!Array.isArray(raw.windows)||raw.windows.length>2||!raw.windows.length) throw Error("Неверный формат снимка.");
    const windows=raw.windows.map(w=>{
      if(!w||!validNumber(w.durationMinutes,1,525600)||!validNumber(w.remainingPercent,0,100)||(w.resetsAt!==null&&!validNumber(w.resetsAt,0,4102444800)))throw Error("Некорректные данные лимита.");
      return {durationMinutes:Math.floor(w.durationMinutes),remainingPercent:w.remainingPercent,resetsAt:w.resetsAt};
    }).sort((a,b)=>a.durationMinutes-b.durationMinutes);
    return {checkedAt:raw.checkedAt,plan:knownPlans.has(raw.plan)?raw.plan:"unknown",windows};
  }
  function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
  function duration(m){if(m===300)return "5 часов";if(m===10080)return "Неделя";if(m%1440===0)return (m/1440)+" дн.";if(m%60===0)return (m/60)+" ч.";return m+" мин.";}
  function countdown(t) {if(t===null)return "Сброс неизвестен";const sec=Math.max(0,Math.ceil(t-Date.now()/1000)),d=Math.floor(sec/86400),h=Math.floor(sec/3600)%24,m=Math.floor(sec/60)%60;return sec===0?"Время сброса прошло. Обнови снимок.":"Осталось до сброса: "+(d?d+" д ":"")+h+" ч "+m+" мин";}
  function card(w,title){const a=el("article","card"),top=el("div","cardtop");
    top.append(el("h2","",title),el("span","tag",w?"ОСТАТОК":"НЕТ ДАННЫХ"));a.append(top);
    const v=el("div","value",w?String(Math.round(w.remainingPercent*10)/10):"—");v.append(el("small","","%")); a.append(v);
    const track=el("div","track"),fill=el("div","fill"+(w&&w.remainingPercent<15?" low":w&&w.remainingPercent<40?" mid":""));fill.style.width=(w?w.remainingPercent:0)+"%";track.setAttribute("role","progressbar");track.setAttribute("aria-label",title+" остаток");track.setAttribute("aria-valuemin","0");track.setAttribute("aria-valuemax","100");if(w)track.setAttribute("aria-valuenow",w.remainingPercent);track.append(fill);a.append(track);
    a.append(el("p","",w?"Использовано "+Math.round((100-w.remainingPercent)*10)/10+"%":"Пока неизвестно"));
    if(w){const t=el("p","reset",countdown(w.resetsAt));t.dataset.reset=w.resetsAt===null?"":String(w.resetsAt);a.append(t);}return a;
  }
  function render(){const cards=byId("cards");cards.replaceChildren();if(!snapshot){cards.append(card(null,"5 часов"),card(null,"Неделя"));byId("status").className="status";byId("status").textContent="Нет снимка. Открой панель из Codex или импортируй JSON.";return;}
    const ws=snapshot.windows;if(ws.length===1&&ws[0].durationMinutes===10080)cards.append(card(null,"5 часов"));ws.forEach(w=>cards.append(card(w,duration(w.durationMinutes))));if(ws.length===1&&ws[0].durationMinutes!==10080)cards.append(card(null,ws[0].durationMinutes===300?"Неделя":"Другой лимит"));
    const stale=Date.now()/1000-snapshot.checkedAt>300||snapshot.checkedAt>Date.now()/1000+60;byId("status").className="status "+(stale?"warn":"ok");byId("status").textContent=(stale?"Снимок устарел · ":"Снимок Codex · ")+(snapshot.plan==="unknown"?"":"Тариф "+snapshot.plan.toUpperCase()+" · ")+new Date(snapshot.checkedAt*1000).toLocaleString("ru-RU")+(stale?" · запроси свежие данные":"");
  }
  function error(e){snapshot=null;render();byId("status").className="status warn";byId("status").textContent=e instanceof SyntaxError?"Некорректный JSON снимка.":(e.message||"Не удалось прочитать снимок.");}
  function load(raw){snapshot=validate(raw);render()}
  function loadFragment(){try{const fragment=location.hash;if(fragment)history.replaceState(null,"",location.pathname+location.search);
    if(fragment.length>16384)throw Error("Снимок слишком большой.");
    const input=new URLSearchParams(fragment.slice(1)).get("snapshot");
    if(input===null){snapshot=null;render();return;}
    if(input.length>4096)throw Error("Снимок слишком большой.");load(JSON.parse(input));}catch(e){error(e);}}
  loadFragment();window.addEventListener("hashchange",loadFragment);
  byId("import-button").addEventListener("click",()=>byId("import-file").click());
  byId("import-file").addEventListener("change",async e=>{try{const f=e.target.files[0];if(!f)return;if(f.size>4096)throw Error("Файл слишком большой.");load(JSON.parse(await f.text()));}catch(err){error(err);}finally{e.target.value="";}});
  byId("clear").addEventListener("click",()=>{snapshot=null;render()});
  byId("copy-command").addEventListener("click",async()=>{try{await navigator.clipboard.writeText(byId("command").textContent);byId("copy-command").textContent="Скопировано";}catch{byId("copy-command").textContent="Выдели команду вручную";}});
  setInterval(()=>{if(snapshot){document.querySelectorAll("[data-reset]").forEach(e=>e.textContent=countdown(e.dataset.reset===""?null:Number(e.dataset.reset)));if(Date.now()/1000-snapshot.checkedAt>300&&byId("status").classList.contains("ok"))render();}},30000);
})();
