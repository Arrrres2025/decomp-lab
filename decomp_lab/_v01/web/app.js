(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const main = $('#main'), modal = $('#modal');
  const data = JSON.parse($('#lab-data').textContent);
  const {methods, tasks, runs, protocol} = data;
  const live = data.mode === 'live';
  const json = v => JSON.stringify(v, null, 2);
  const str = v => typeof v === 'string' ? v : json(v) ?? '';
  const escapeMap = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'};
  const e = value => str(value).replace(/[&<>"']/g, ch => escapeMap[ch]);
  const paths = {
    flow:'M3 4h6v5H3zM15 15h6v5h-6zM6 9v5q0 3 3 3h6M11 6h4q3 0 3 3v3',
    compare:'M9 4H4v16h5M15 4h5v16h-5M12 3v18',
    audit:'m12 3 8 3v5c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6zM8.5 11.5l2.4 2.4 4.6-5',
    down:'M6 9l6 6 6-6', right:'M9 6l6 6-6 6', close:'m6 6 12 12M6 18 18 6',
    export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
    copy:'M9 9h11v12H9zM15 6V3H4v12h2',
    book:'M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1Zm0 0v14',
    task:'M6 3h9l4 4v14H6zM14 3v5h5M9 12h7M9 16h5',
    seal:'M4 8h16v13H4zM3 4h18v4H3zM10 12h4',
    expand:'M5 10V5h5m4 0h5v5M5 14v5h5m4 0h5v-5',
    swap:'M3 8h17l-4-4M21 16H4l4 4',
    info:'M12 11v6m0-10v.1M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',
    settings:'M4 6h5m5 0h6M4 12h9m5 0h2M4 18h2m5 0h9M9 4v4m7 2v4m-8 2v4',
    link:'M9 15 20 4M11 4h9v9M17 14v6H4V7h6',
  };
  const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true" class="icon" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[name]}"/></svg>`;
  const button = (action,label,glyph,cls='btn',value='') =>
    `<button class="${cls}" data-act="${action}" data-value="${e(value)}" title="${e(label)}" aria-label="${e(label)}">${glyph?icon(glyph):''}${cls==='square'?'':`<span>${e(label)}</span>`}</button>`;
  const pill = (label,cls='') => `<span class="pill ${cls}">${e(label)}</span>`;
  const pick = (id,title,entries,selected,prefix='') =>
    `<label class="select">${prefix?`<span class="prefix">${icon('task')}${e(prefix)}</span>`:''}<select class="pick" data-pick="${id}" aria-label="${e(title)}" title="${e(title)}">${entries.map(([value,text])=>`<option value="${e(value)}" ${value===selected?'selected':''}>${e(text)}</option>`).join('')}</select>${icon('down')}</label>`;
  const meta = obj => `<dl class="meta">${Object.entries(obj || {}).map(([key,val])=>`<div><dt>${e(key)}</dt><dd>${e(val)}</dd></div>`).join('')}</dl>`;
  const message = text => `<p class="empty">${e(text)}</p>`;
  if (!methods?.length || !tasks?.length) {
    main.innerHTML = message('没有可查阅的方法或验收题。');
    return;
  }
  const labels = {system:'System',user:'User',tools:'Tools',params:'参数',response:'响应',raw:'原始请求',artifact:'交付物'};
  const views = {flow:'流程与请求', compare:'方法对比', audit:'公平性核验'};
  const defaultMethod = methods.find(m=>m.id==='decomp') || methods[0];
  const state = {view:'flow', task:tasks[0].id, method:defaultMethod.id, step:0, tab:'system',
                 sides:[], diffTab:'system', onlyChanges:false};
  const byId = id => methods.find(m=>m.id===id);
  const currentTask = () => tasks.find(t=>t.id===state.task);
  const record = id => runs.find(r=>r.method===id && r.task===state.task);
  const calls = r => r?.calls || [];
  const nameFor = (c,i) => `${String(i+1).padStart(2,'0')} · ${c.label || c.role}`;
  const currentCall = () => calls(record(state.method))[state.step];
  const taskBar = () => `<div class="row task">${pick('task','选择验收题', tasks.map(t=>[t.id,t.title]),state.task,'题目')}${button('spec','查看公开规格','book','square')}</div>`;
  const heading = (name,description,extra='') => `<div class="heading between"><div><div class="methodhead"><h1>${e(name)}</h1>${extra}</div><p>${e(description)}</p></div>${taskBar()}</div>`;
  const provenance = live?'真实回执':'离线模拟';
  const definition = live?'此页展示模型对自拟验收题的真实请求与响应。验收题只用于检查实验流程，不计入正式实验。':'此页展示自拟验收题及模拟响应。请求由当前协议生成，未请求模型，不代表正式实验表现。';
  const methodsMenu = () => methods.map(m=>[m.id,m.name]);
  const valid = r => r && !r.error && !['failed','error'].includes(r.status);
  const status = r => !r ? pill('无记录') : !valid(r) ? pill('构建失败','bad') : r.artifact ? pill('已封存','good') : pill(r.status || '无交付');
  const failure = r => !r ? message('该方法在这道题上没有记录。') : valid(r)?'':`<p role="alert" class="state bad">${e(r.error || '流程失败，所保留的调用见下方。')}</p>`;
  function methodGlyph(id) {
    // A compact index mark. The full method diagram uses the exported graph.
    const shapes = {
      direct:['M6 13H22',[[5,13],[23,13]]],
      plan_and_solve:['M4 13H24',[[4,13],[14,13],[24,13]]],
      mot:['M5 13H14M14 5V21M14 5H24M14 13H24M14 21H24',[[5,13],[24,5],[24,13],[24,21]]],
      least_to_most:['M5 21V13H14V5H24',[[5,21],[14,13],[24,5]]],
      decomp:['M5 11C5 0 23 0 23 11M23 15C23 26 5 26 5 15M19 9L23 13L27 9M1 17L5 13L9 17',[]]
    };
    const [d,nodes] = Object.hasOwn(shapes,id) ? shapes[id] : shapes.direct;
    return `<span class="glyph"><svg viewBox="0 0 28 26" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/>${nodes.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2.9" fill="white"/>`).join('')}</svg></span>`;
  }
  function sidebar() {
    const config = [['model','模型'],['temperature','温度'],['top_p','Top P'],['max_tokens','最大输出'],['max_delegations','委派上限']];
    return `<aside><div class="asidehead between"><span>已注册方法</span><span class="counter">${methods.length}</span></div>
      <div class="methods" aria-label="已注册方法">${methods.map(m=>`<button class="method" data-act="method" data-value="${e(m.id)}" aria-pressed="${m.id===state.method}">${methodGlyph(m.id)}<span><strong>${e(m.name)}</strong><small>${e(m.family)}</small></span></button>`).join('')}</div>
      <div class="protocol"><div class="between"><h3>公共协议</h3>${button('protocol','查看全部','settings','text link')}</div>
      <dl>${config.filter(([k])=>protocol[k]!=null).map(([k,title])=>`<div class="between"><dt>${title}</dt><dd>${e(protocol[k])}</dd></div>`).join('')}</dl><p>${e(definition)}</p></div></aside>`;
  }

  function diagram(m) {
    const nodes = m.graph || [];
    if(!nodes.length) return message('未提供构建图。');
    const route = m.id==='decomp' && nodes.length>=4, loop = m.id==='least_to_most' && nodes.length>=3;
    const gap=route?68:64, y=route?51:20, h=y+38+(route||loop?47:20);
    let width=12;
    const boxes=nodes.map(label=>{
      const w=Math.max(90,Array.from(label).reduce((t,ch)=>t+(/[\x00-\x7f]/.test(ch)?8:14),38));
      const x=width;
      width+=w+gap;
      return {x,w,mid:x+w/2,label};
    });
    width+=12-gap;
    let wires='';
    const arrow=(d,accent=false)=>`<path d="${d}" fill="none" stroke="${accent?'#7378d3':'#98a5be'}" stroke-width="1.5" marker-end="url(#arrow${accent?1:0})"/>`;
    const note=(x,y,text)=>`<text x="${x}" y="${y}" text-anchor="middle" class="edge-label">${e(text)}</text>`;
    boxes.slice(1).forEach((b,i)=>{
      if(route && i===2) return;
      wires+=arrow(`M${boxes[i].x+boxes[i].w} ${y+19}H${b.x-5}`);
    });
    if(route) {
      const a=boxes[1].mid, b=boxes[2].mid, z=boxes[3].mid;
      wires+=arrow(`M${a} ${y}V34 Q${a} 24 ${a+10} 24 H${z-10} Q${z} 24 ${z} 34 V${y-5}`,true);
      wires+=note((a+z)/2,16,'整合');
      wires+=arrow(`M${b} ${y+38}v16 q0 10 -10 10 H${a+10} q-10 0 -10 -10 V${y+43}`,true);
      wires+=note((a+b)/2,y+80,'返回规划者');
      wires+=note((boxes[1].x+boxes[1].w+boxes[2].x)/2,y+9,'委派');
    } else if(loop) {
      const x=boxes[2].mid, z=y+38;
      wires+=arrow(`M${x+30} ${z} v14 q0 10 -10 10 h-40 q-10 0 -10 -10 V${z+5}`,true);
      wires+=note(x,z+40,'还有下一问');
    }
    const shapes=boxes.map(({x,mid,w,label},i)=>{
      const final=i===boxes.length-1, start=i===0;
      return `<rect x="${x}" y="${y}" width="${w}" height="38" rx="9" fill="${final?'#5055c4':start?'#fff':'#f1f2ff'}" stroke="${final?'#444bb2':start?'#cdd5e3':'#c9ccf7'}"/>
        <text x="${mid}" y="${y+24}" text-anchor="middle" fill="${final?'white':start?'#42506a':'#414496'}">${e(label)}</text>`;
    }).join('');
    const arrows=['#98a5be','#7378d3'].map((color,i)=>`<marker id="arrow${i}" markerWidth="7" markerHeight="7" refX="5.5" refY="3.5" orient="auto"><path d="M1 1l4 2.5L1 6" fill="none" stroke="${color}" stroke-linecap="round" stroke-linejoin="round"/></marker>`).join('');
    // Rearrange the same graph vertically on narrow screens, preserving the
    // planner's return path and its distinct edge to delivery.
    const narrow=boxes.map((b,i)=>{
      const x=route && i>=2 ? (i===2?74:226) : 150;
      const top=route && i>=2 ? 145 : 6+i*58;
      const w=Math.min(b.w,route&&i>=2?144:210);
      const start=i===0, final=i===boxes.length-1;
      let edge=i && !(route&&i>=2) ? arrow(`M150 ${top-26}V${top-4}`) : '';
      if(loop && i===2) {
        edge+=arrow(`M${150+w/2} ${top+8} h29 q8 0 8 8 q0 8 -8 8 H${154+w/2}`,true);
        edge+=note(253,top+43,'下一问');
      }
      if(route&&i===2) {
        edge+=arrow('M120 96V116 H74 V141')+note(96,111,'委派');
        edge+=arrow('M180 96V116 H226 V141',true)+note(204,111,'整合');
        edge+=arrow(`M24 145V80H${146-boxes[1].w/2}`,true)+note(43,105,'返回');
      }
      return edge+`<rect x="${x-w/2}" y="${top}" width="${w}" height="32" rx="8" fill="${final?'#5055c4':start?'white':'#f1f2ff'}" stroke="${final?'#444bb2':start?'#cdd5e3':'#c9ccf7'}"/>
        <text x="${x}" y="${top+21}" text-anchor="middle" fill="${final?'white':start?'#42506a':'#414496'}">${e(b.label)}</text>`;
    }).join('');
    const narrowHeight=route?182:boxes.length*58-14;
    return `<div class="diagram" tabindex="0" aria-label="构建流程">
      <svg class="wide" role="img" width="${width}" height="${h}" viewBox="0 0 ${width} ${h}"><title>${e(m.summary)}</title><defs>${arrows}</defs>${wires}${shapes}</svg>
      <svg class="narrow" role="img" width="300" height="${narrowHeight}" viewBox="0 0 300 ${narrowHeight}"><title>${e(m.summary)}</title><defs>${arrows.replaceAll('id="arrow','id="small-arrow')}</defs>${narrow.replaceAll('url(#arrow','url(#small-arrow')}</svg>
    </div>`;
  }
  function architecture(m,r) {
    const steps=calls(r);
    const failedCase=r?.score?.records?.findIndex(row=>row.accepted===false)??-1;
    const failedCall=steps.filter(c=>c.phase==='run')[failedCase];
    const caseLink=failedCall?button('failed-case','查看错题','right','text link',steps.indexOf(failedCall)):'';
    const usage = phase => {
      const n=steps.filter(c=>c.phase===phase).length, tokens=r?.cost?.[phase]?.total_tokens;
      return n+' 次'+(live && Number.isFinite(tokens)?' · '+tokens.toLocaleString('en-US')+' tokens':'');
    };
    const metrics=[['构建',usage('build')],['运行',usage('run')]];
    if(steps.some(c=>c.role==='answer')) metrics.push(['子问题',steps.filter(c=>c.role==='answer').length]);
    if(r?.score?.total && valid(r)) metrics.push([currentTask().kind==='text'?'答题正确':'用例通过',r.score.passed+'/'+r.score.total]);
    return `<section class="panel arch"><div class="panelhead between"><div class="group graph-title"><h2>构建流程</h2>${status(r)}${caseLink}</div>
      ${button('details','方法说明与来源','book','text link',m.id)}</div>${diagram(m)}
      <div class="between archfoot"><div class="group">${metrics.map(([label,n])=>`<span class="stat">${label} <b class="numeric">${n}</b></span>`).join('')}</div>
      ${button('compare','与其他方法对比','compare','text link')}</div></section>`;
  }

  function field(r,idx,key) {
    if(key==='artifact') return str(r?.artifact);
    const c=calls(r)[idx];
    if(!c) return '';
    const req=c.request || {};
    if(key==='system'||key==='user') return (req.messages||[]).filter(m=>m.role===key).map(m=>str(m.content)).join('\n\n');
    if(key==='raw') return json(req);
    if(key==='response') return c.response==null ? '' : json(c.response);
    const tools=['tools','tool_choice','parallel_tool_calls'];
    const subset=Object.entries(req).filter(([k])=>k!=='messages' && tools.includes(k)===(key==='tools'));
    return subset.length ? json(Object.fromEntries(subset)) : '';
  }
  const emptyField = (key,r) => !r?'未收录该方法的记录。':key==='tools'?'此步未提供工具。':key==='response'?'未收到响应。':key==='artifact'?'没有可用的交付物。':'此字段为空。';
  function highlight(text,c,key) {
    if(!c || !text) return e(text);
    const ranges=[];
    if(key==='system') {
      let start=0;
      for(const b of c.blocks||[]) {
        const pos=b.text ? text.indexOf(b.text,start) : -1;
        if(pos<0) continue;
        start=pos+b.text.length;
        if(b.scope==='method') ranges.push([pos,start,b.name]);
      }
    } else if(key==='user' && c.method_fields?.length) {
      // The protocol writes indented JSON. Retain the original bytes and whitespace.
      const fields=Array.from(text.matchAll(/^  ("(?:\\.|[^"\\])*")\s*:/gm));
      fields.forEach((match,i)=>{
        const name=c.method_fields.find(k=>JSON.stringify(k)===match[1]);
        if(name) ranges.push([match.index+2,(fields[i+1]?.index??text.lastIndexOf('}'))-1,name]);
      });
    }
    let result='', cursor=0;
    for(const [from,to,label] of ranges) {
      if(to<=from || from<cursor) continue;
      result+=e(text.slice(cursor,from))+`<mark title="${e(label)}">${e(text.slice(from,to))}</mark>`;
      cursor=to;
    }
    return result+e(text.slice(cursor));
  }
  function tabs(active,compare=false,c=null) {
    return `<div class="tabs" aria-label="查看字段">${Object.entries(labels).filter(([k])=>compare||k!=='artifact').map(([k,label])=>
      `<button data-act="${compare?'diff-tab':'tab'}" data-value="${k}" aria-pressed="${k===active}">${label}${k==='tools'&&c?.request?.tools?.length?`<span class="total">${c.request.tools.length}</span>`:''}</button>`).join('')}</div>`;
  }
  function stepList(r) {
    const items=calls(r);
    const execution=items.filter(c=>c.phase==='run');
    const html=items.map((c,i)=>{
      let group=i && items[i-1].phase===c.phase ? '' : `<div class="phase">${c.phase==='run'?'运行阶段':'构建阶段'}</div>`;
      const failed=c.phase==='run' && r.score?.records?.[execution.indexOf(c)]?.accepted===false;
      return group+`<button data-act="step" data-value="${i}" class="step" aria-pressed="${state.step===i}"><span class="sid">${String(i+1).padStart(2,'0')}</span>${e(c.label||c.role)}${failed?'<span class="dot missed" title="未通过" aria-label="未通过"></span>':''}</button>`;
    });
    if(r?.artifact) html.splice(items.findIndex(c=>c.phase==='run')<0?items.length:items.findIndex(c=>c.phase==='run'),0,
      `<button data-act="step" data-value="-1" class="step sealed" aria-pressed="${state.step===-1}">${icon('seal')}封存交付物</button>`);
    return `<section class="steps"><div class="steps-head between"><h2>调用记录</h2><span class="counter">${items.length}</span></div><div class="steplist">${html.join('')}</div></section>`;
  }
  function runCheck(r,c) {
    if(c?.phase!=='run') return '';
    const i=calls(r).filter(entry=>entry.phase==='run').indexOf(c);
    const result=r.score?.records?.find(row=>row.index===i) ?? r.score?.records?.[i];
    const item=r.cases?.[i];
    if(!item || !result) return '';
    const actual=c.response?.choices?.[0]?.message?.content;
    const badge=result.accepted===true?pill('与预期一致','good'):result.accepted===false?pill('未通过','bad'):pill('未核验');
    return `<section class="case"><div class="group"><h3>运行用例 ${i+1}</h3>${badge}<span class="muted">去除首尾空白后比对</span></div>
      <dl>${[['输入',item.args?.length===1?item.args[0]:item.args],['预期',item.expected],['实际',actual??'未收到文本']].map(([k,v])=>
       `<div><dt>${k}</dt><dd><pre>${e(v)}</pre></dd></div>`).join('')}</dl>
      ${result.error?`<p class="state bad">${e(result.error)}</p>`:''}</section>`;
  }
  function reading(r) {
    const c=currentCall(), sealed=state.step===-1;
    if(!c && !sealed) return message('尚无调用记录。');
    const k=sealed?'artifact':state.tab, text=field(r,state.step,k);
    const digest=sealed?r.seal:c.sha256;
    let legend='';
    if(k==='system'||k==='user') {
      const marked=k==='user'?c.method_fields?.length:c.blocks?.some(b=>b.scope==='method');
      legend=(c.phase==='run'&&k==='system'?'':`<span><i class="swatch"></i>${c.phase==='run'?'运行输入':k==='user'?'公开规格':'共享指令'}</span>`)+
        (marked?`<span><i class="swatch method-specific"></i>${c.phase==='run'?'封存提示词':k==='user'?'方法附加信息':'方法专属指令'}</span>`:'');
    } else if(sealed) legend=`<span>${e(r.evaluation || '已封存')}</span>`;
    else if(k==='response') legend=e(provenance)+' · 完整响应';
    else legend=e({raw:'完整请求 JSON',params:'本次调用参数',tools:'工具定义与调用规则'}[k]);
    return `<section class="reading">${sealed?'<div class="panelhead"><h2>封存交付物</h2></div>':tabs(k,false,c)}${runCheck(r,c)}
      <div class="between toolbar"><div class="legend">${legend}</div>
      <div class="row">${text?button('copy','复制','copy','text','current'):''}${button('call','查看详情','expand','text')}</div></div>
      <div class="reader" tabindex="0">${text?`<pre>${highlight(text,c,k)}</pre>`:message(emptyField(k,r))}</div>
      <div class="rawfoot">${digest?button('copy',`${sealed?'交付物':'请求'} SHA-256  ${digest.slice(0,12)}…`,'copy','hash','digest'):'<span></span>'}
      ${sealed?'':button('export','导出本步 JSON','export','text','call')}</div></section>`;
  }
  function flow() {
    const m=byId(state.method), r=record(m.id);
    return `<div class="layout">${sidebar()}<div class="content">${heading(m.name,m.summary,`<span class="version">v${e(m.version)}</span>`)}
      ${architecture(m,r)}${failure(r)}${r?`<div class="panel trace">${stepList(r)}${reading(r)}</div>`:''}</div></div>`;
  }

  function aligned(left,right,equal) {
    // Bound the LCS matrix for large model replies, then fall back to positional rows.
    const a=left?left.split('\n'):[], b=right?right.split('\n'):[];
    const n=a.length, m=b.length, result=[];
    const zip=(x,y)=>{
      for(let k=0;k<Math.max(x.length,y.length);k++) result.push([x[k],y[k]]);
    };
    if(!n||!m||n*m>500000||n+m>9000) { zip(a,b); return result; }
    const table=Array.from({length:n+1},()=>new Uint32Array(m+1));
    for(let i=n-1;i>=0;i--) for(let j=m-1;j>=0;j--) {
      table[i][j]=equal(a[i],b[j])?table[i+1][j+1]+1:Math.max(table[i+1][j],table[i][j+1]);
    }
    let x=0,y=0;
    while(x<n||y<m) {
      if(x<n && y<m && equal(a[x],b[y])) { result.push([a[x++],b[y++]]); continue; }
      const i=x,j=y;
      while((x<n || y<m) && !equal(a[x],b[y])) {
        if(y===m || (x<n && table[x+1][y]>=table[x][y+1])) x++;
        else y++;
      }
      zip(a.slice(i,x),b.slice(j,y));
    }
    return result;
  }
  function side(method) {
    const list=calls(record(method));
    const end=list.findIndex(c=>c.role==='deliver');
    return {method,step:end<0?Math.max(0,list.length-1):end};
  }
  function setComparison() {
    const other=methods.find(m=>m.id==='direct' && m.id!==state.method) || methods.find(m=>m.id!==state.method) || methods[0];
    state.sides=[side(other.id),side(state.method)];
    state.diffTab=state.step===-1?'artifact':state.tab;
    if(state.diffTab==='system' && sideText(state.sides[0])===sideText(state.sides[1])) {
      const [a,b]=state.sides.map(s=>field(record(s.method),s.step,'user'));
      if(a!==b) state.diffTab='user';
    }
    if(state.diffTab==='tools') state.sides[1].step=state.step;
    state.onlyChanges=false;
  }
  function compareColumn(s,i) {
    const m=byId(s.method), r=record(s.method), list=calls(r);
    const options=list.map((c,j)=>[j,nameFor(c,j)]);
    const where=i?'右侧':'左侧';
    return `<div class="panel column"><div class="row">${pick('method-'+i,where+'方法',methodsMenu(),s.method)}
       ${state.diffTab==='artifact'?status(r):options.length?pick('step-'+i,where+'调用',options,s.step):pill('无调用')}</div>
      <p class="mechanism">${e(m.summary)}</p>
      <div class="between group">${button('details','方法说明','book','text link',m.id)}${button('open-step','回到流程查看','right','text',i)}</div>${failure(r)}</div>`;
  }
  function sideText(s) {return field(record(s.method),s.step,state.diffTab);}
  function mechanismTable() {
    const pair=state.sides.map(s=>byId(s.method));
    const head=pair.map(m=>`<th scope="col">${e(m.name)}</th>`).join('');
    const rows=['规划','委派','信息传递','停止','组合'].map(key=>
      `<tr><th scope="row">${key}</th>${pair.map(m=>`<td>${e(m.mechanism[key])}</td>`).join('')}</tr>`).join('');
    return `<details class="panel dimensions"><summary>逐项对照拆解机制</summary><table><thead><tr><th scope="col">维度</th>${head}</tr></thead><tbody>${rows}</tbody></table></details>`;
  }
  function compare() {
    const [left,right]=state.sides.map(sideText);
    // Adding a method field appends a separator to the previous public field.
    // Normalize only structural commas, leaving both source strings untouched.
    const isObject=text=>{
      try {const val=JSON.parse(text); return val!=null && typeof val==='object' && !Array.isArray(val);}
      catch {return false;}
    };
    const objectUser=state.diffTab==='user' && isObject(left) && isObject(right);
    const equal=(a,b)=>a===b || (objectUser && typeof a==='string' && typeof b==='string' &&
      (a.endsWith(',') && a.slice(0,-1)===b || b.endsWith(',') && b.slice(0,-1)===a));
    const rows=aligned(left,right,equal), different=rows.filter(([a,b])=>!equal(a,b));
    const tab=state.diffTab, same=!different.length;
    const show=state.onlyChanges?different:rows;
    const header=state.sides.map((s,i)=>{
      const m=byId(s.method), c=calls(record(s.method))[s.step];
      return `<div class="between pair-title"><strong>${e(m.name)} · ${tab==='artifact'?'交付物':e(c?.label||'无调用')}</strong>${sideText(s)?button('copy','复制','copy','text','side'+i):''}</div>`;
    }).join('');
    const html=show.map(([a,b])=>`<div class="diffrow"><pre class="${a==null?'void':equal(a,b)?'':'minus'}">${e(a??'')}</pre><pre class="${b==null?'void':equal(a,b)?'':'plus'}">${e(b??'')}</pre></div>`).join('');
    const note=!left&&!right?'两侧均无内容':same?'两侧内容一致':!left?'左侧无内容':!right?'右侧无内容':objectUser?'按行对齐，忽略行末分隔逗号':'按行对齐';
    return `<div class="compare">${heading('方法对比','默认对齐两种方法的交付调用。可分别选择任意一步，比较同一题上的请求和响应。')}
      <div class="two">${state.sides.map(compareColumn).join('')}</div>
      ${mechanismTable()}
      <section class="panel">
        <div class="between ctools">${tabs(tab,true)}${button('swap','交换左右','swap','text')}</div>
        <div class="between toolbar"><div class="legend">${same?'':'<span><i class="swatch removed"></i>左侧差异</span><span><i class="swatch added"></i>右侧差异</span>'}<span>${note}</span></div>
          ${!same?button('difference',state.onlyChanges?'显示全部行':'仅显示差异','','text link'):''}</div>
        <div class="pairhead">${header}</div><div class="diff" tabindex="0">${html||message(note)}</div>
      </section></div>`;
  }
  function checks(items) {
    if(!items?.length) return message('未提供核验记录。');
    return `<ol class="checklist">${items.map(item=>`<li><div><b>${e(item.label)}</b><p>${e(item.detail)}</p></div>${item.ok===true?pill('通过','good'):item.ok===false?pill('未通过','bad'):pill('未核验')}</li>`).join('')}</ol>`;
  }
  function audit() {
    const items=data.audit || [], pass=items.filter(c=>c.ok===true).length, all=items.length&&pass===items.length;
    const r=record(state.method);
    return `<div class="audit">${heading('公平性核验','核对共享条件和各方法的实际请求。构建调用数随方法而变，核验不代表计算成本相同。')}
      <section class="panel auditheader"><div class="stamp ${all?'good':items.length?'bad':''}">${icon('audit')}</div>
        <div><h2>${items.length?`全局检查通过 ${pass} / ${items.length} 项`:'未提供全局核验记录'}</h2><p>${e(definition)}</p>
        ${protocol.identity_note?`<p>${e(protocol.identity_note)}</p>`:''}</div>
      </section>
      <div class="two">
        <section class="panel"><div class="panelhead between"><h2>全局检查</h2>${button('protocol','公共协议','settings','text link')}</div>${checks(items)}</section>
        <section class="panel"><div class="panelhead between"><h2>当前题目与方法</h2>${pick('audit-method','核验方法',methodsMenu(),state.method)}</div>
          <div class="archfoot"><div class="group">${status(r)}<span class="muted">${e(currentTask().title)}</span></div>${r?.evaluation?`<p>${e(r.evaluation)}</p>`:''}${failure(r)}</div>${checks(r?.checks)}
          <div class="rawfoot">${button('view','查看流程与请求','flow','text link','flow')}${r?button('export','导出本条记录','export','text','run'):''}</div>
        </section>
      </div>
      <details class="panel"><summary>完整协议参数</summary><div class="box"><pre>${e(json(protocol))}</pre></div></details>
    </div>`;
  }
  function draw() {
    $('#views').innerHTML=Object.entries(views).map(([key,title])=>`<button data-act="view" data-value="${key}" aria-pressed="${key===state.view}">${icon(key)}${title}</button>`).join('');
    $('#actions').innerHTML=`<button class="pill ${live?'live':'demo'}" data-act="about" title="${e(definition)}">自拟验收 · ${provenance}</button>${button('export','导出 JSON','export','btn','all')}`;
    main.innerHTML=state.view==='flow'?flow():state.view==='compare'?compare():audit();
    document.title=`${views[state.view]} · ${byId(state.method).name} · Decomp Lab`;
    for(const el of main.querySelectorAll('button[aria-pressed=true]')) {
      const parent=el.parentElement;
      if(parent.scrollWidth>parent.clientWidth) {
        const a=el.getBoundingClientRect(), b=parent.getBoundingClientRect();
        if(a.right>b.right || a.left<b.left) parent.scrollLeft+=a.left-b.left-18;
      }
      if(parent.scrollHeight>parent.clientHeight && parent.classList.contains('steplist')) {
        const a=el.getBoundingClientRect(), b=parent.getBoundingClientRect();
        if(a.bottom>b.bottom || a.top<b.top) parent.scrollTop+=a.top-b.top-30;
      }
    }
  }
  function open(title,body) {
    modal.innerHTML=`<div class="modal-head between"><h2 id="modal-title">${e(title)}</h2>${button('close','关闭','close','square')}</div><div class="modal-body">${body}</div>`;
    modal.showModal();
    modal.scrollTop=0;
  }
  function details(m) {
    const links=(m.sources||[]).map(s=>{
      let label=e(s);
      try {
        const url=new URL(s);
        if(url.protocol==='https:') label=`<a href="${e(url.href)}" target="_blank" rel="noopener noreferrer">${e(s)} ${icon('link')}</a>`;
      } catch { /* Display non-URL sources as plain text. */ }
      return `<li>${label}</li>`;
    }).join('');
    open(m.name+' · 方法说明',`<div class="group"><span class="version">v${e(m.version)}</span><span class="muted">${e(m.family)}</span></div><p>${e(m.summary)}</p>
      ${meta(m.mechanism)}<h3>本实验的适配</h3><p>${e(m.changes)}</p>${links?`<h3>来源</h3><ul>${links}</ul>`:''}`);
  }
  function fullCall() {
    const c=currentCall(), r=record(state.method);
    if(!c) {
      open('封存交付物',`${meta({'交付物 SHA-256':r.seal,'验收说明':r.evaluation||'未提供'})}<pre>${e(r.artifact)}</pre>
        ${r.score?`<h3>验收记录</h3><pre>${e(json(r.score))}</pre>`:''}`);
      return;
    }
    const lines=(c.blocks||[]).map(b=>`<li>${e(b.name)} · ${b.scope==='method'?'方法专属':'共享'}</li>`).join('');
    open(nameFor(c,state.step),`<div class="group">${pill(provenance,live?'live':'demo')}${button('export','导出本步 JSON','export','btn','call')}</div>
      ${meta({'请求 SHA-256':c.sha256||'未提供','响应 SHA-256':c.response_sha256||'未提供'})}
      ${lines?`<h3>System 模块顺序</h3><ol>${lines}</ol>`:''}
      ${c.reused?'<p>已复用上一版的真实构建回执，逐项核对请求和响应。</p>':''}<h3>完整请求</h3><pre>${e(json(c.request))}</pre><h3>完整响应</h3><pre>${e(json(c.response??null))}</pre>`);
  }
  let timer;
  function toast(text) {
    const el=$('.toast');
    el.textContent=text; el.hidden=false;
    clearTimeout(timer);
    timer=setTimeout(()=>{el.hidden=true;},2200);
  }
  function copyValue(key) {
    const r=record(state.method);
    if(key==='side0'||key==='side1') return sideText(state.sides[Number(key.slice(-1))]);
    if(key==='digest') return state.step===-1?r.seal:currentCall().sha256;
    return field(r,state.step,state.step===-1?'artifact':state.tab);
  }
  async function copy(key) {
    const text=copyValue(key);
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const area=document.createElement('textarea');
      area.style.cssText='position:fixed;top:0;left:0;opacity:0;';
      document.body.append(area);
      area.value=text;
      area.select();
      let done=false;
      try { done=document.execCommand('copy'); } catch { /* manual copy below */ }
      area.remove();
      if(!done) { open('请选中并复制',`<pre>${e(text)}</pre>`); return; }
    }
    toast(key==='digest'?'已复制完整 SHA-256':'已复制到剪贴板');
  }
  function download(key) {
    const value=key==='all'?data:key==='call'?currentCall():record(state.method);
    const name=key==='all'?'review':`${state.task}-${state.method}${key==='call'?'-'+(state.step+1):''}`;
    const raw=key==='all'?$('#lab-data').textContent:json(value);
    const url=URL.createObjectURL(new Blob([raw],{type:'application/json;charset=utf-8'}));
    const a=document.createElement('a');
    a.download=`decomp-lab-${live?'live':'demo'}-${name}.json`; a.href=url;
    document.body.append(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  document.addEventListener('click',ev=>{
    if(ev.target===modal) {
      const rect=modal.getBoundingClientRect();
      if(ev.clientX<rect.left||ev.clientX>rect.right||ev.clientY<rect.top||ev.clientY>rect.bottom) modal.close();
      return;
    }
    const el=ev.target.closest('button[data-act]');
    if(!el) return;
    const {act,value:v}=el.dataset;
    let top=false;
    switch(act) {
      case 'view':
        if(v==='compare' && !state.sides.length) setComparison();
        state.view=v; top=true; break;
      case 'method': state.method=v; state.step=0; state.tab='system'; break;
      case 'step': state.step=Number(v); break;
      case 'failed-case': state.step=Number(v); state.tab='response'; break;
      case 'tab': state.tab=v; break;
      case 'compare': setComparison(); state.view='compare'; top=true; break;
      case 'diff-tab': state.diffTab=v; state.onlyChanges=false; break;
      case 'swap': state.sides.reverse(); break;
      case 'difference': state.onlyChanges=!state.onlyChanges; break;
      case 'open-step': {
        const s=state.sides[Number(v)];
        state.method=s.method; state.step=state.diffTab==='artifact'&&record(s.method)?.artifact?-1:s.step;
        state.tab=state.diffTab==='artifact'?'system':state.diffTab;
        state.view='flow'; top=true; break;
      }
      case 'details': return details(byId(v));
      case 'spec': {
        const t=currentTask();
        return open('公开规格 · '+t.title,`<div class="group">${pill(t.kind==='python'?'Python 程序':'文本求解器')}<span class="mono muted">${e(t.id)}</span></div><pre>${e(json(t.public))}</pre>`);
      }
      case 'protocol': return open('公共实验协议',`<p>${e(definition)}</p><pre>${e(json(protocol))}</pre>`);
      case 'about': return open('自拟验收 · '+provenance,`<p>${e(definition)}</p><h3>公共实验协议</h3><pre>${e(json(protocol))}</pre>`);
      case 'call': return fullCall();
      case 'copy': return copy(v);
      case 'export': return download(v);
      case 'close': return modal.close();
      default: return;
    }
    draw();
    if(act==='failed-case') $('.trace')?.scrollIntoView({block:'start'});
    if(top) window.scrollTo(0,0);
    if(ev.detail===0) {
      const target=Array.from(document.querySelectorAll('button[data-act]')).find(btn=>btn.dataset.act===act&&btn.dataset.value===v);
      (target||main).focus({preventScroll:true});
    }
  });
  document.addEventListener('change',ev=>{
    const id=ev.target.dataset.pick;
    if(!id) return;
    const v=ev.target.value;
    if(id==='task') {
      state.task=v; state.step=0;
      state.sides=state.sides.map(s=>side(s.method));
    } else if(id==='audit-method') {state.method=v; state.step=0;}
    else if(id.startsWith('method-')) state.sides[Number(id.slice(-1))]=side(v);
    else if(id.startsWith('step-')) state.sides[Number(id.slice(-1))].step=Number(v);
    draw();
    document.querySelector(`select[data-pick="${id}"]`)?.focus({preventScroll:true});
  });
  const route = new URLSearchParams(location.hash.slice(1));
  if (byId(route.get('method'))) state.method=route.get('method');
  if (tasks.some(t=>t.id===route.get('task'))) state.task=route.get('task');
  if (route.get('view')==='compare') {
    state.view='compare'; setComparison();
    if(byId(route.get('with'))) state.sides[0]=side(route.get('with'));
  } else if(route.get('view')==='audit') state.view='audit';
  draw();
})();
