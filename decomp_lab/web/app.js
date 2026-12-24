(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const main = $('#main'), modal = $('#modal');
  const data = JSON.parse($('#lab-data').textContent);
  const {methods, tasks, runs=[], protocol={}} = data;
  const live = data.mode === 'live';
  const json = v => JSON.stringify(v, null, 2);
  const str = v => typeof v === 'string' ? v : json(v) ?? '';
  const escapeMap = {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'};
  const e = value => str(value).replace(/[&<>"']/g, ch => escapeMap[ch]);
  const paths = {
    matrix:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    flow:'M3 4h6v5H3zM15 15h6v5h-6zM6 9v5q0 3 3 3h6M11 6h4q3 0 3 3v3',
    compare:'M9 4H4v16h5M15 4h5v16h-5M12 3v18',
    changes:'M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2',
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
  const labels = {system:'System',user:'User',tools:'Tools',params:'参数',scope:'可见信息',budget:'预算',response:'响应',raw:'原始请求',artifact:'交付物'};
  const previous = data.previous;
  const views = {matrix:'分类矩阵',flow:'流程与请求', compare:'方法对比',
                 ...(previous?{changes:'版本对照'}:{}), audit:'公平性核验'};
  const legacy = !methods.some(m=>m.timing);
  const defaultMethod = methods.find(m=>m.id===(previous?'code_as_policies':'decomp')) || methods[0];
  const state = {view:legacy?'flow':'matrix', task:tasks[0].id, method:defaultMethod.id, step:0, tab:'system',
                 rep:1,sides:[], versions:[], diffTab:'system', onlyChanges:false, modulesOpen:false, dimensionsOpen:false};
  const byId = id => methods.find(m=>m.id===id);
  const currentTask = () => tasks.find(t=>t.id===state.task);
  const keyFor = (task,method,rep) => JSON.stringify([task,method,rep]);
  const indexed = rows => new Map(rows.map(r=>[keyFor(r.task,r.method,r.repetition??1),r]));
  const index = indexed(runs), oldIndex = indexed(previous?.runs||[]);
  const record = id => index.get(keyFor(state.task,id,state.rep));
  const versionRuns = () => [oldIndex.get(keyFor(state.task,state.method,state.rep)),record(state.method)];
  const versionName = i => (i?data:previous)?.version?'v'+(i?data:previous).version:i?'当前版':'上一版';
  const reps = () => {
    const nums = new Set(runs.filter(r=>r.task===state.task).map(r=>r.repetition??1));
    for(let i=1;i<=Number(protocol.repetitions||1);i++) nums.add(i);
    return [...nums].sort((a,b)=>a-b);
  };
  const timing = m=>m.timing || (m.id==='direct'?'baseline':m.family?.includes('动态')?'dynamic':'static');
  const assembly = m=>m.assembly || 'holistic';
  const timingLabel = {static:'静态拆解',dynamic:'动态拆解',baseline:'基线'};
  const assemblyLabel = {holistic:'整体生成',modular:'局部组合'};
  const family = m=>timing(m)==='baseline'?'直接求解基线':timingLabel[timing(m)]+' × '+assemblyLabel[assembly(m)];
  const ruleName = () => {
    const rule=record(state.method)?.evaluator || currentTask().evaluator;
    if(rule && rule!=='auto') return rule;
    return currentTask().kind==='text'?'trimmed_exact_v1':legacy?'json_exact_v1':'typed_v2';
  };
  const calls = r => r?.calls || [];
  const nodeName = c=>c.node && c.node!==c.role && !c.label?.includes(c.node) ? ' · '+c.node : '';
  const nameFor = (c,i) => `${String(i+1).padStart(2,'0')} · ${c.label || c.role}${nodeName(c)}`;
  const currentCall = () => calls(record(state.method))[state.step];
  const taskBar = () => {
    const numbers=reps();
    return `<div class="row task">${pick('task','选择题目', tasks.map(t=>[t.id,t.title]),state.task,'题目')}${button('spec','查看公开规格','book','square')}
      ${numbers.length>1?pick('rep','重复编号',numbers.map(n=>[n,'第 '+n+' 次构建']),state.rep):''}</div>`;
  };
  const heading = (name,description,extra='') => `<div class="heading between"><div><div class="methodhead"><h1>${e(name)}</h1>${extra}</div><p>${e(description)}</p></div>${taskBar()}</div>`;
  const provenance = live?'真实回执':'离线模拟';
  const definition = live?'本页展示真实验收回执。核对每次请求、原始响应及交付物，验收结果不用于方法排名。':'本页使用模拟响应检查流程。请求由协议生成，未调用模型。';
  const methodsMenu = () => methods.map(m=>[m.id,m.name]);
  const valid = r => r && !r.error && !['failed','error'].includes(r.status);
  const status = r => !r ? pill('无记录') : !valid(r) ? pill('构建失败 · 未运行','bad') : r.artifact ? pill('已封存','good') : pill(r.status || '无交付');
  const failure = r => !r ? message('本次构建未收录该方法在这道题上的记录。') : valid(r)?'':`<p role="alert" class="state bad">${r.error_kind?e(r.error_kind)+' · ':''}${e(r.error || '流程失败，所保留的调用见下方。')}</p>`;
  function methodGlyph(id) {
    // A compact index mark. The full method diagram uses the exported graph.
    const shapes = {
      direct:['M6 13H22',[[5,13],[23,13]]],
      plan_and_solve:['M4 13H24',[[4,13],[14,13],[24,13]]],
      mot:['M5 13H14M14 5V21M14 5H24M14 13H24M14 21H24',[[5,13],[24,5],[24,13],[24,21]]],
      least_to_most:['M5 21V13H14V5H24',[[5,21],[14,13],[24,5]]],
      decomp:['M5 11C5 0 23 0 23 11M23 15C23 26 5 26 5 15M19 9L23 13L27 9M1 17L5 13L9 17',[]],
      parsel:['M4 13 14 4 24 13 14 22Z',[[4,13],[14,4],[24,13],[14,22]]],
      code_as_policies:['M4 5H15V20H24M4 5V20',[[4,5],[4,20],[15,5],[15,20],[24,20]]]
    };
    const [d,nodes] = Object.hasOwn(shapes,id) ? shapes[id] : shapes.direct;
    return `<span class="glyph"><svg viewBox="0 0 28 26" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/>${nodes.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="2.9" fill="white"/>`).join('')}</svg></span>`;
  }
  // Cross-method evidence is always filtered by the same task and repetition.
  const number = n=>Number.isFinite(n)?n.toLocaleString('en-US'):'—';
  const countCalls = (r,phase)=>calls(r).filter(c=>c.phase===phase && c.sent!==false).length;
  const receipts = r=>Array.isArray(r?.score?.records)?r.score.records:[];
  const resultFor = (r,i)=>receipts(r)[i]?.index===i?receipts(r)[i]:receipts(r).find(row=>row.index===i)??receipts(r)[i];
  const issue = c=>c.sent===false || !!c.response?.error;
  const inputIndex = (r,c)=>c.input_index ?? calls(r).filter(s=>s.phase==='run').indexOf(c);
  const runtimeSteps = new WeakMap();
  function lastRunStep(r,i) {
    if(!runtimeSteps.has(r)) {
      const positions=new Map();
      let seq=0;
      calls(r).forEach((c,j)=>{if(c.phase==='run') positions.set(c.input_index??seq++,j)});
      runtimeSteps.set(r,positions);
    }
    return runtimeSteps.get(r).get(i)??-1;
  }
  const budgetCut = c=>c.sent!==false && Number.isFinite(c.budget?.effective) && c.budget.effective<c.budget.requested;
  const scoreTag = r=>!r||!r.score ? status(r) :
    ['error','timeout'].includes(r.score.status)?pill(r.score.status,'bad'):
    pill(`${r.score.passed} / ${r.score.total}`,r.score.ok?'good':'bad');
  function costs(r,phase) {
    if(!r) return '—';
    const total=r.cost?.[phase]?.total_tokens;
    return `<b>${number(countCalls(r,phase))}</b><span>${Number.isFinite(total)?number(total)+' tokens':'—'}</span>`;
  }
  function budgetPeak(r) {
    const list=calls(r), vals=list.map(c=>c.response?.usage?.prompt_tokens??c.budget?.prompt_tokens).filter(Number.isFinite);
    const cuts=list.filter(budgetCut).length, skipped=list.filter(c=>c.sent===false).length;
    const peak=vals.length?number(Math.max(...vals)):'—';
    return `<b>${peak}</b><span>${[cuts?'收窄 '+cuts:'',skipped?'未发送 '+skipped:''].filter(Boolean).join(' · ')||'tokens'}</span>`;
  }
  // The diagnostics are computed from the sealed receipts by the offline report.
  // Never infer model use of an input from a dependency declaration or delivery.
  const ratioText = (a,b) => b>0 ? number(a)+' / '+number(b) : '—';
  function anomaly(r) {
    if(r?.observation?.conflicts?.length) return '同名冲突 '+r.observation.conflicts.length;
    const p=r?.observation?.python, t=r?.observation?.text;
    if(t?.dangling.length) return '悬空引用 '+t.dangling.length;
    if(t?.unknown.length) return '未知名称 '+t.unknown.length;
    if(p?.unreachable.length) return '入口不可达 '+p.unreachable.length;
    if(p?.unreferenced.length) return '未引用边 '+p.unreferenced.length;
    return '';
  }
  function metrics(r) {
    const p=r?.observation?.python, t=r?.observation?.text;
    if(p) return [['静态引用边',ratioText(p.referenced,p.declared)],['入口可达助手',ratioText(p.reachable,p.helpers)]];
    if(t) return [['声明依赖边',number(t.declared)],['已传递 / 应传递',ratioText(t.delivered,t.expected)]];
    return [];
  }
  function formatNote(r) {
    const fmt=r?.observation?.format;
    if(!fmt || !Number.isInteger(fmt.total) || fmt.exact==null) return '';
    return '整串匹配 '+ratioText(fmt.exact,fmt.total)+(fmt.extra_text==null?'':' · 未匹配且多行 '+number(fmt.extra_text));
  }
  function conflicts(r,scope) {
    const rows=r.observation.conflicts.map(item=>{
      const reveal=(label,index,content)=>{
        const name=calls(r)[index]?.node;
        const jump=scope && name ? button('evidence','查看第 '+(index+1)+' 步响应','right','text link',[scope,index,'response'].join('/')) : '';
        return `<div><p>${label}　<code>${e(name)}</code>　${jump}</p><pre>${e(content)}</pre></div>`;
      };
      return `<details class="conflict"><summary>同名冲突　<code>${e(item.node)} → ${e(item.target)}</code></summary>
        ${reveal('首次声明',item.first,item.original)}
        ${reveal('重复声明',item.second,item.repeated)}</details>`;
    }).join('');
    return `<div class="obs conflict-notes">${rows}
      <p class="muted">构建在首次同名冲突时停止，未封存或运行。以上列出已返回响应中的全部冲突，可展开核对声明原文。</p></div>`;
  }
  function observation(r,scope='') {
    if(r?.observation?.conflicts?.length) return conflicts(r,scope);
    const p=r?.observation?.python, t=r?.observation?.text;
    if(!p && !t) return '';
    const notes=[];
    const list=items=>items.map(name=>`<code>${e(name)}</code>`).join('、');
    if(p) {
      for(const item of p.unreferenced) {
        notes.push(`<p class="flag">声明但未静态引用　<code>${e(item.node)} → ${e(item.target)}</code></p>`);
      }
      if(p.unreachable.length) notes.push(`<p class="flag">从入口不可达　${list(p.unreachable)}</p>`);
    } else {
      for(const [label,items] of [['悬空引用',t.dangling],['未知名称',t.unknown]]) {
        for(const item of items) {
          const index=r.modules.find(m=>m.name===item.node)?.call_index;
          const desc=item.source==='description', field=desc?'user':'response';
          const title=desc?'子任务描述':'节点提示词';
          const source=scope && calls(r)[index] ? button('evidence',title,'right','text link',[scope,index,field].join('/')) : title;
          notes.push(`<p class="flag">${label}　<code>${e(item.node)} → [${e(item.target)}]</code>　${source}</p>`);
        }
      }
    }
    const guide=p?'基于静态符号引用，分母为已声明的边及入口外的模块。无法据此证明每个输入都执行了这些调用。':
      '按每条边、每个输入计传递次数。原始输入单独提供。收到结果不代表实际采纳。';
    const chips=metrics(r).map(([k,v])=>`<span>${k} <b>${e(v)}</b></span>`).join('');
    return `<div class="obs"><div class="group obs-metrics">${chips}</div>${notes.join('')}<p class="muted">${guide}${t?.unknown.length?' 未知名称可能只是普通方括号文本。':''}</p></div>`;
  }
  function overviewTable() {
    const withObs=methods.some(m=>record(m.id)?.observation);
    const rows=methods.map(m=>{
      const r=record(m.id);
      const diag=!r?'无记录':r.error_kind || (r.error?'构建失败':r.format_mode||'—');
      const flag=receipts(r).filter(item=>item.accepted && item.strict_correct===false).length;
      const nonStrict=r?.strict_format===false?'格式兼容':r?.strict_format===true?'严格格式':'';
      return `<tr><th scope="row">${button('inspect',m.name,'right','text link',m.id)}</th>
        <td>${costs(r,'build')}</td><td>${costs(r,'run')}</td><td>${budgetPeak(r)}</td>
        <td class="diagnostic">${e(diag)}${nonStrict?'<span>'+nonStrict+'</span>':''}</td>
        ${withObs?`<td>${metrics(r).map(([k,v])=>`<span>${k} ${e(v)}</span>`).join('')||(r && !valid(r)?'<span>未运行</span>':'—')}${anomaly(r)?pill(anomaly(r),'demo'):''}</td>`:''}
        <td>${scoreTag(r)}${formatNote(r)?`<span>${e(formatNote(r))}</span>`:''}${flag?'<span>规范化通过 '+flag+' 条</span>':''}</td></tr>`;
    }).join('');
    return `<section class="panel ledger"><div class="panelhead between"><h2>本题资源与交付</h2>
      <span class="muted">评分规则　${e(ruleName())}</span></div>
      <div class="scroll-table" tabindex="0" aria-label="各方法本题资源及评分"><table><thead><tr><th>方法</th>
      <th>构建调用</th><th>运行调用</th><th>最长输入</th><th>交付格式 / 失败类别</th>${withObs?'<th>依赖诊断</th>':''}<th>通过 / 总计</th>
      </tr></thead><tbody>${rows}</tbody></table></div>
      <p class="caption">${live?'调用数只计已发送的模型请求，运行用量按本题全部输入合计。输入长度优先采用服务回执，缺失时使用预检值。':'仅展示模拟构建流程，预估长度不代表实际用量。'}横线表示无数据或分母为零。${withObs?'依赖和格式仅供诊断，主分沿用原评分器。':''}</p></section>`;
  }
  function methodCard(m) {
    const r=record(m.id);
    const hint=!r?'无记录':!valid(r)?anomaly(r)||'构建失败':anomaly(r)||(r.bindings?.expanded===false?'未展开':'');
    return `<button class="method-card" data-act="inspect" data-value="${e(m.id)}" aria-label="查看 ${e(m.name)} 的流程与请求">
      ${methodGlyph(m.id)}<strong>${e(m.name)}</strong>${hint?pill(hint,!valid(r)&&r?'bad':anomaly(r)?'demo':''):''}${icon('right')}</button>`;
  }
  function matrix() {
    const base=methods.filter(m=>timing(m)==='baseline');
    const axes=[
      ['holistic','将中间结果作为参考，整体生成最终解。'],
      ['modular','将各节点生成的局部实现按接口组合。']
    ];
    const rows=[
      ['static','求解前固定子任务'],
      ['dynamic','根据已有结果继续拆解']
    ];
    const header=axes.map(([key,hint])=>`<div class="axis ${key}"><h2>${assemblyLabel[key]}</h2><p>${hint}</p></div>`).join('');
    const cells=rows.map(([t,hint])=>`<div class="row-axis"><h2>${timingLabel[t]}</h2><p>${hint}</p></div>`+
      axes.map(([a])=>{
        const match=methods.filter(m=>timing(m)===t && assembly(m)===a);
        return `<section class="quadrant ${a}" aria-label="${timingLabel[t]} × ${assemblyLabel[a]}">
          <h3>${assemblyLabel[a]}</h3><div class="card-list">${match.map(methodCard).join('')||message('未收录方法')}</div></section>`;
      }).join('')).join('');
    return `<div class="matrix">${heading('拆解机制分类','按构建时的拆解时序和组合方式归类。选择方法可查看本题的流程与完整请求。',pill(methods.length+' 种方法')+(data.version?'<span class="version">v'+e(data.version)+'</span>':''))}
      <section class="panel matrix-panel"><div class="taxonomy">
        <div class="axes-caption">拆解时序 ↓<br>组合方式 →</div>${header}${cells}</div>
        ${base.length?`<div class="baseline"><h2>对照基线</h2><div class="card-list">${base.map(methodCard).join('')}</div><p>不指定拆解策略，允许自由分析。</p></div>`:''}
        <div class="archfoot between"><div class="group"><span class="stat">模型 <b>${e(protocol.model||'—')}</b></span><span class="stat">Thinking <b>${e(protocol.reasoning_effort??'—')}</b></span><span class="stat">温度 <b>${e(protocol.temperature??'—')}</b></span><span class="stat">单次输出上限 <b>${number(protocol.max_tokens)}</b></span></div>
          ${button('protocol','公共协议','settings','text link')}</div>
      </section>${overviewTable()}</div>`;
  }

  function sidebar() {
    const config = [['model','模型'],['reasoning_effort','Thinking'],['temperature','温度'],['top_p','Top P'],['max_tokens','最大输出'],['max_delegations','委派上限'],['repetitions','独立构建次数']];
    return `<aside><div class="asidehead between"><span>已注册方法</span><span class="counter">${methods.length}</span></div>
      <div class="methods" aria-label="已注册方法">${methods.map(m=>`<button class="method" data-act="method" data-value="${e(m.id)}" aria-pressed="${m.id===state.method}">${methodGlyph(m.id)}<span><strong>${e(m.name)}</strong><small>${e(m.family)}</small></span></button>`).join('')}</div>
      <div class="protocol"><div class="between"><h3>公共协议</h3>${button('protocol','查看全部','settings','text link')}</div>
      <dl>${config.filter(([k])=>protocol[k]!=null).map(([k,title])=>`<div class="between"><dt>${title}</dt><dd>${e(protocol[k])}</dd></div>`).join('')}</dl><p>${e(definition)}</p></div></aside>`;
  }

  function diagram(m) {
    const nodes = m.graph || [];
    if(!nodes.length) return message('未提供构建图。');
    const route = m.id==='decomp' && nodes.length>=4;
    const recursive=m.id==='code_as_policies'&&nodes.length===4;
    const loop = ['least_to_most','parsel','code_as_policies'].includes(m.id)&&nodes.length>=3;
    const loopLabel=m.id==='parsel'?'下一节点':recursive?'补齐新调用':'还有下一问';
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
      const x=boxes[2].mid, z=y+38, start=recursive?boxes[1].mid:x-30;
      wires+=arrow(`M${x+30} ${z} v14 q0 10 -10 10 H${start+10} q-10 0 -10 -10 V${z+5}`,true);
      wires+=note((x+30+start)/2,z+40,loopLabel);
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
        if(recursive) {
          edge+=arrow(`M${150+w/2} ${top+12} H284 V${top-42} H${154+boxes[1].w/2}`,true);
          edge+=note(238,top-9,'新调用');
        } else {
          edge+=arrow(`M${150+w/2} ${top+8} h29 q8 0 8 8 q0 8 -8 8 H${154+w/2}`,true);
          edge+=note(253,top+43,m.id==='parsel'?'下一节点':'下一问');
        }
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
  // Use the sealed dependency graph, not the planner's proposed graph.
  function bindingGraph(r) {
    const bindings=r.bindings||{}, modules=r.modules||[];
    const declared=modules.map(mod=>mod.name);
    const order=[...new Set([bindings.entry,...declared])].filter(Boolean);
    function target(name) {
      const mod=modules.find(item=>item.name===name);
      if(!Number.isInteger(mod?.call_index) || !calls(r)[mod.call_index]) return `<code>${e(name)}</code>`;
      const active=state.step===mod.call_index;
      return `<button data-act="module" data-value="${mod.call_index}" class="module-target" aria-pressed="${active}" title="查看第 ${mod.call_index+1} 步">
        <span class="counter">${String(mod.call_index+1).padStart(2,'0')}</span>${e(name)}</button>`;
    }
    const nodes=order.map(name=>{
      const mod=modules.find(item=>item.name===name);
      const deps=bindings.edges?.[name] || mod?.dependencies || [];
      const mark=name===bindings.entry?pill('入口','good'):bindings.unused?.includes(name)?pill('入口不可达','demo'):'';
      const referenced=dep=>!Array.isArray(mod?.references)||mod.references.includes(dep);
      const targets=deps.map(dep=>target(dep)+(referenced(dep)?'':pill('仅声明','demo'))).join('');
      const log=r.observation?.text?.nodes.find(node=>node.node===name);
      const input=calls(r).findIndex(c=>c.phase==='run' && c.node===name && c.sent!==false);
      const evidence=input>=0?button('evidence','核对首次输入','right','text link','flow/'+input+'/user'):'';
      const receipt=log?`<div class="group dataflow">${number(log.calls)} 次运行 · 传入 ${number(log.delivered)} 份依赖结果 ${evidence}</div>`:'';
      return `<li><div class="group">${target(name)}${mark}</div>${icon('right')}
        <div><div class="group">${targets||'<span class="muted">无直接依赖</span>'}</div>${receipt}</div></li>`;
    }).join('');
    return `<div class="binding">
      <div class="between"><p class="muted">调用方 → 直接依赖的接口。节点编号对应构建记录。</p>${button('bindings','查看绑定清单','expand','text')}</div>
      ${observation(r,'flow')}
      <ul>${nodes}</ul>
      ${bindings.expanded===false?'<p class="state demo">没有从入口追踪到被引用的子模块。</p>':''}</div>`;
  }
  function runNotes(r) {
    if(!r) return '';
    const cuts=calls(r).filter(budgetCut).length;
    const note=cuts?`<span class="muted">有 ${cuts} 步因剩余上下文收窄了输出预算。</span>`:'';
    const format=r.format_mode?`<span class="muted">交付格式　${e(r.format_mode)}</span>`:'';
    const exact=formatNote(r)?`<span class="muted">附加诊断　${e(formatNote(r))}</span>`:'';
    const flag=r.modules?.length && anomaly(r) && !state.modulesOpen ? button('graph',anomaly(r)+' · 查看绑定','right','text alert-link','bindings') : '';
    return note||format||exact||flag?`<div class="run-notes group">${flag}${format}${exact}${note}</div>`:'';
  }

  function architecture(m,r) {
    const steps=calls(r);
    const failedCase=receipts(r).findIndex(row=>row.accepted===false);
    const failedCall=failedCase<0?null:steps[lastRunStep(r,receipts(r)[failedCase].index??failedCase)];
    const caseLink=failedCall?button('failed-case','查看错题','right','text link',steps.indexOf(failedCall)):'';
    const usage = phase => {
      const n=countCalls(r,phase), tokens=r?.cost?.[phase]?.total_tokens;
      return n+' 次'+(live && Number.isFinite(tokens)?' · '+tokens.toLocaleString('en-US')+' tokens':'');
    };
    const metrics=r?[['构建请求',usage('build')],['运行请求',usage('run')]]:[];
    if(steps.some(c=>c.role==='answer')) metrics.push(['子问题',steps.filter(c=>c.role==='answer').length]);
    if(r?.modules?.length) metrics.push(['模块（含入口）',r.modules.length]);
    if(r?.score?.status==='not_built') metrics.push(['未运行，计入分母',r.score.passed+'/'+r.score.total]);
    if(r?.score?.total && valid(r)) metrics.push([currentTask().kind==='text'?'答题正确':'用例通过',r.score.passed+'/'+r.score.total]);
    const modular=r?.modules?.length>0;
    const selector=modular?`<div class="graph-switch" role="group" aria-label="流程或实际绑定">
        <button data-act="graph" data-value="flow" aria-pressed="${!state.modulesOpen}">方法流程</button>
        <button data-act="graph" data-value="bindings" aria-pressed="${state.modulesOpen}">实际绑定</button></div>`:'<h2>构建流程</h2>';
    const expanded=r?.bindings?.expanded;
    return `<section class="panel arch"><div class="panelhead between"><div class="group graph-title">${selector}${status(r)}${expanded===false?pill('未展开','demo'):''}${caseLink}</div>
      ${button('details','方法说明与来源','book','text link',m.id)}</div>${modular && state.modulesOpen?bindingGraph(r):diagram(m)}
      ${!valid(r)?observation(r,'flow'):''}
      ${runNotes(r)}
      <div class="between archfoot"><div class="group">${metrics.map(([label,n])=>`<span class="stat">${label} <b class="numeric">${n}</b></span>`).join('')}</div>
      <div class="group">${previous?button('view','版本对照','changes','text link','changes'):''}${button('compare','与其他方法对比','compare','text link')}</div></div></section>`;
  }

  function field(r,idx,key) {
    if(key==='artifact') return str(r?.artifact);
    const c=calls(r)[idx];
    if(!c) return '';
    const req=c.request || {};
    if(key==='scope') return c.scope?json(c.scope):'';
    if(key==='budget') return c.budget?json(c.budget):'';
    if(key==='system'||key==='user') return (req.messages||[]).filter(m=>m.role===key).map(m=>str(m.content)).join('\n\n');
    if(key==='raw') return json(req);
    if(key==='response') return c.response==null ? '' : json(c.response);
    const tools=['tools','tool_choice','parallel_tool_calls'];
    const subset=Object.entries(req).filter(([k])=>k!=='messages' && tools.includes(k)===(key==='tools'));
    return subset.length ? json(Object.fromEntries(subset)) : '';
  }
  const emptyField = (key,r) => !r?'未收录该方法的记录。':key==='tools'?'此步未提供工具。':key==='response'?'未收到响应。':key==='artifact'?'没有可用的交付物。':key==='scope'?'未记录此步的可见范围。':key==='budget'?'未记录此步的预算详情。':'此字段为空。';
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
    return `<div class="tabs" aria-label="查看字段">${Object.entries(labels).filter(([k])=>(compare||k!=='artifact')&&!(legacy&&['scope','budget'].includes(k))).map(([k,label])=>
      `<button data-act="${compare?'diff-tab':'tab'}" data-value="${k}" aria-pressed="${k===active}">${label}${k==='tools'&&c?.request?.tools?.length?`<span class="total">${c.request.tools.length}</span>`:''}</button>`).join('')}</div>`;
  }
  function stepList(r) {
    const items=calls(r);
    let previous=-1;
    const html=items.map((c,i)=>{
      const running=c.phase==='run';
      let group=i && items[i-1].phase===c.phase ? '' : `<div class="phase">${running?'运行阶段':'构建阶段'}</div>`;
      const idx=running?inputIndex(r,c):-1;
      if(running && idx!==previous && r.modules?.length) group+=`<div class="phase">输入 ${idx+1}</div>`;
      previous=idx;
      const failed=running && resultFor(r,idx)?.accepted===false && i===lastRunStep(r,idx);
      const label=c.label||c.role, extra=nodeName(c);
      const error=c.sent===false?'未发送':issue(c)?'请求异常':failed?'用例未通过':'';
      return group+`<button data-act="step" data-value="${i}" class="step" aria-pressed="${state.step===i}">
        <span class="sid">${String(i+1).padStart(2,'0')}</span><span>${e(label)}${extra?`<small>${e(c.node)}</small>`:''}</span>
        ${error?`<span class="dot missed" title="${error}" aria-label="${error}"></span>`:''}</button>`;
    });
    if(r?.artifact) html.splice(items.findIndex(c=>c.phase==='run')<0?items.length:items.findIndex(c=>c.phase==='run'),0,
      `<button data-act="step" data-value="-1" class="step sealed" aria-pressed="${state.step===-1}">${icon('seal')}封存交付物</button>`);
    return `<section class="steps"><div class="steps-head between"><h2>步骤记录</h2><span class="counter">${items.length}</span></div><div class="steplist">${html.join('')}</div></section>`;
  }
  function runCheck(r,c) {
    if(c?.phase!=='run') return '';
    const i=inputIndex(r,c);
    const result=resultFor(r,i), item=r.cases?.[i];
    if(!result) return '';
    if(state.step!==lastRunStep(r,i)) return `<section class="case between"><p class="muted">输入 ${i+1} · 中间节点，最终评分见最后一步。</p>${button('failed-case','查看最终答复','right','text link',lastRunStep(r,i))}</section>`;
    const actual=result.raw ?? c.response?.choices?.[0]?.message?.content;
    const badge=result.accepted===true?pill('通过','good'):result.accepted===false?pill('未通过','bad'):pill('未核验');
    const strict=result.strict_correct===true?'严格匹配通过':result.strict_correct===false?'严格匹配未通过':'';
    const cells=[['输入',item?.args?.length===1?item.args[0]:item?.args],['预期',item?.expected],['实际',actual??'未收到文本']];
    const answer=result.answer!=null && result.answer!==actual?`<p>提取答案　<code>${e(result.answer)}</code></p>`:'';
    const rule=result.normalization?`<span class="muted">规范化　${e(result.normalization)}</span>`:'';
    return `<section class="case"><div class="group"><h3>运行用例 ${i+1}</h3>${badge}<span class="muted">${e(ruleName())}</span><span class="muted">${strict}</span></div>
      <dl>${cells.filter(([,v])=>v!==undefined).map(([k,v])=>
       `<div><dt>${k}</dt><dd><pre>${e(v)}</pre></dd></div>`).join('')}</dl>${answer}${rule}
      ${result.error?`<p class="state bad">${e(result.error)}</p>`:''}</section>`;
  }
  function scopeDetail(c) {
    const s=c?.scope;
    if(!s) return '';
    const visible=[];
    if(c.node) visible.push(['节点',c.node]);
    const sources=new Map([['public','公开任务规格'],['spec','局部规格'],['callsite','调用点或命名调用规格']]);
    if(s.origin) visible.push(['信息来源',sources.get(s.origin)||s.origin]);
    if(typeof s.full_task==='boolean') visible.push(['完整公共规格',s.full_task?'可见':'未附加']);
    if(Array.isArray(s.interfaces)) visible.push(['接口',s.interfaces.join('、')||'无']);
    if(Number.isInteger(s.history)) visible.push(['历史问答',s.history+' 组']);
    if(typeof s.design==='boolean') visible.push(['设计树',s.design?'可见':'未附加']);
    return visible.length?`<div class="step-info">${meta(Object.fromEntries(visible))}</div>`:'';
  }
  function budgetDetail(c) {
    const b=c?.budget;
    if(!b) return '';
    const vals=[['输入预检',b.prompt_tokens],['请求上限',b.requested],['有效上限',b.effective],
      ['上下文窗口',b.context_window],['预留',b.margin],['实际输入',c.response?.usage?.prompt_tokens],
      ['实际输出',c.response?.usage?.completion_tokens]];
    return `<div class="step-info budget group">${vals.map(([k,v])=>`<span><span class="muted">${k}</span><b class="numeric">${number(v)}</b></span>`).join('')}</div>`;
  }
  function reading(r) {
    const c=currentCall(), sealed=state.step===-1;
    if(!c && !sealed) return message('尚无调用记录。');
    const k=sealed?'artifact':state.tab, text=field(r,state.step,k);
    const digest=sealed?r.seal:c.sha256;
    let legend='';
    if(k==='system'||k==='user') {
      const marked=k==='user'?c.method_fields?.length:c.blocks?.some(b=>b.scope==='method');
      legend=(c.phase==='run'&&k==='system'?'':`<span><i class="swatch"></i>${c.phase==='run'?'运行输入':k==='user'?(c.scope?.full_task===false?'局部输入':'公开规格'):'共享指令'}</span>`)+
        (marked?`<span><i class="swatch method-specific"></i>${c.phase==='run'?'封存提示词':k==='user'?'方法附加信息':'方法专属指令'}</span>`:'');
    } else if(sealed) legend=`<span>${e(r.evaluation || '已封存')}</span>`;
    else if(k==='response') legend=e(provenance)+' · 完整响应';
    else legend=e({raw:'完整请求 JSON',params:'本次调用参数',tools:'工具定义与调用规则',scope:'可见范围记录',budget:'预算与计数依据 · tokens'}[k]);
    const rejected=c && issue(c)?`<div class="request-error">${pill(c.sent===false?'预检未发送':'请求失败','bad')}${e(c.response?.error??'')}</div>`:'';
    const detail=k==='scope'?scopeDetail(c):k==='budget'?budgetDetail(c):'';
    return `<section class="reading">${sealed?`<div class="panelhead between"><h2>封存交付物</h2>${r.modules?.length?button('bindings','查看绑定清单','expand','text link'):''}</div>`:tabs(k,false,c)}${rejected}${runCheck(r,c)}${detail}
      <div class="between toolbar"><div class="legend">${legend}</div>
      <div class="row">${text?button('copy','复制','copy','text','current'):''}${button('call','查看详情','expand','text')}</div></div>
      <div class="reader" tabindex="0">${text?`<pre><span>${highlight(text,c,k).replaceAll('\r','&#13;')}</span></pre>`:message(emptyField(k,r))}</div>
      <div class="rawfoot">${digest?button('copy',`${sealed?'交付物':'请求'} SHA-256  ${digest.slice(0,12)}…`,'copy','hash','digest'):'<span></span>'}
      ${sealed?'':button('export','导出本步 JSON','export','text','call')}</div></section>`;
  }
  function flow() {
    const m=byId(state.method), r=record(m.id);
    return `<div class="layout">${sidebar()}<div class="content">${heading(m.name,m.summary,`<span class="version">v${e(m.version)}</span><span class="mobile-family muted">${e(family(m))}</span>`)}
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
  function entryStep(r) {
    const list=calls(r);
    const end=list.findIndex(c=>c.role==='deliver');
    const entry=r?.bindings?.entry;
    const root=list.findIndex(c=>c.phase==='build'&&c.role==='solve_module'&&
      (entry?c.node===entry:c.scope?.full_task));
    return end>=0?end:root>=0?root:Math.max(0,list.findLastIndex(c=>c.phase==='build'));
  }
  const side = method => ({method,step:entryStep(record(method))});
  function setComparison() {
    const available=methods.filter(m=>m.id!==state.method&&record(m.id));
    const other=available.find(m=>m.id==='direct') || available[0] || methods.find(m=>m.id!==state.method) || methods[0];
    state.sides=[side(other.id),side(state.method)];
    state.diffTab=state.step===-1?'artifact':state.tab;
    if(state.diffTab==='system' && sideText(state.sides[0])===sideText(state.sides[1])) {
      const [a,b]=state.sides.map(s=>field(record(s.method),s.step,'user'));
      if(a!==b) state.diffTab='user';
    }
    if(['tools','budget','scope'].includes(state.diffTab)) state.sides[1].step=state.step;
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
    const rows=['分类','规划','委派','信息传递','停止','组合','信息范围','适配边界'].map(key=>
      `<tr><th scope="row">${key}</th>${pair.map(m=>`<td>${e(key==='分类'?family(m):key==='信息范围'?m.visibility||'—':key==='适配边界'?m.changes:m.mechanism[key])}</td>`).join('')}</tr>`).join('');
    return `<details class="panel dimensions" ${state.dimensionsOpen?'open':''}><summary>逐项对照拆解机制</summary><table><thead><tr><th scope="col">维度</th>${head}</tr></thead><tbody>${rows}</tbody></table></details>`;
  }
  function compare() {
    const pair=state.sides.map(s=>({title:byId(s.method).name,r:record(s.method),step:s.step}));
    return `<div class="compare">${heading('方法对比','默认对齐整体交付或入口节点。可分别选择任意一步，比较同题请求、可见信息和响应。')}
      <div class="two">${state.sides.map(compareColumn).join('')}</div>
      ${mechanismTable()}${diffPanel(pair,false)}</div>`;
  }

  // Two independently sealed batches. Align on task, method and repetition only.
  // The selected node on each side is independent, even when graph shapes differ.
  function setVersions() {
    const pair=versionRuns();
    state.versions=pair.map(entryStep);
    if(pair.every(r=>calls(r)[0]?.role==='plan_modules') && state.versions.includes(0)) state.versions=[0,0];
    state.diffTab='system';
    state.onlyChanges=false;
  }
  function versionColumn({r,title,step},i) {
    const list=calls(r);
    const graph=(r?.modules||[]).map(mod=>{
      const deps=mod.dependencies?.length?mod.dependencies.join(', '):'无直接依赖';
      return `<p class="mono">${e(mod.name)} → ${e(deps)}</p>`;
    }).join('');
    const trail=list.map((c,j)=>{
      if(c.phase!=='build') return '';
      const label=c.role==='solve_module'?c.node:c.label||c.role;
      return `<button data-act="version-step" data-value="${i}/${j}" title="${e(nameFor(c,j))}" aria-pressed="${step===j}">
        <span class="counter">${j+1}</span>${e(label)}${issue(c)?' · 异常':''}</button>`;
    }).join('');
    const badge=r?.bindings?.expanded===false?pill('未展开','demo'):'';
    const note=[r?.format_mode?'交付格式 '+r.format_mode:'',formatNote(r)].filter(Boolean).join(' · ');
    return `<section class="panel column revision" data-revision="${i}">
      <div class="between"><h2>${e(title)}</h2><div class="group">${status(r)}${badge}</div></div>
      ${!r?failure(r):`
      <div class="version-metrics group"><span>构建请求 <b>${countCalls(r,'build')}</b> 次</span><span>运行请求 <b>${countCalls(r,'run')}</b> 次</span>
      ${r.modules?.length?`<span>节点 <b>${r.modules.length}</b> 个</span>`:''}
      ${r.score?'主分 '+scoreTag(r):''}</div>
      ${note?`<p class="muted">${e(note)}</p>`:''}${failure(r)}
      <div class="trail" aria-label="构建顺序">${trail}</div>
      ${graph?`<details><summary>直接依赖</summary>${graph}</details>`:''}
      ${observation(r,'v'+i)}`}
    </section>`;
  }
  function changes() {
    const pair=versionRuns().map((r,i)=>({title:versionName(i),r,step:state.versions[i]}));
    const toolbar=`<div class="group"><h2>同一方法</h2>${pick('version-method','对照方法',methodsMenu(),state.method)}</div>`;
    const desc='同题同方法，分别查看两版的构建顺序、依赖和实际请求。优先对齐入口，未到达入口时对照规划。';
    const lock=data.paired_controls_sha256 ? button('paired','配对依据','seal','text link') : '';
    return `<div class="compare changes">${heading('版本对照',desc)}
      <div class="version-tools between">${toolbar}
      <div class="group"><span class="muted">主分　${e(ruleName())}</span>${lock}${button('version-reset','对齐入口','changes','text link')}</div></div>
      <div class="two">${pair.map(versionColumn).join('')}</div>
      <p class="muted footnote">依赖与格式诊断不改变主成绩。横线表示没有可计数项或缺少记录。单次轨迹差异无法证明提示词改动的因果效果。</p>
      ${diffPanel(pair,true)}</div>`;
  }
  function diffPanel(pair,versions) {
    const values=pair.map(s=>field(s.r,s.step,state.diffTab));
    const [left,right]=values;
    // Adding a method field appends a separator to the previous public field.
    // Normalize only structural commas, leaving both source strings untouched.
    const isObject=text=>{
      try {const val=JSON.parse(text); return val!=null && typeof val==='object' && !Array.isArray(val);}
      catch {return false;}
    };
    const objectUser=!versions && state.diffTab==='user' && isObject(left) && isObject(right);
    const equal=(a,b)=>a===b || (objectUser && typeof a==='string' && typeof b==='string' &&
      (a.endsWith(',') && a.slice(0,-1)===b || b.endsWith(',') && b.slice(0,-1)===a));
    const rows=aligned(left,right,equal), different=rows.filter(([a,b])=>!equal(a,b));
    const tab=state.diffTab, same=!different.length;
    const show=state.onlyChanges && !same ? different:rows;
    const header=pair.map(({title,r,step},i)=>{
      const list=calls(r), c=list[step];
      const options=list.map((call,j)=>[j,nameFor(call,j)+(call.sent===false?' · 未发送':'')]);
      const stepLabel=tab==='artifact'?'交付物':versions && options.length ?
        pick('version-call-'+i,title+' 调用',options,step):e(c?.label||'无调用');
      return `<div class="between pair-title"><strong>${e(title)}</strong>${stepLabel}
        ${values[i]?button('copy','复制','copy','text','side'+i):''}</div>`;
    }).join('');
    const html=show.map(([a,b])=>`<div class="diffrow"><pre class="${a==null?'void':equal(a,b)?'':'minus'}">${e(a??'')}</pre><pre class="${b==null?'void':equal(a,b)?'':'plus'}">${e(b??'')}</pre></div>`).join('');
    const note=!left&&!right?'两侧均无内容':same?'两侧内容一致':!left?'左侧无内容':!right?'右侧无内容':objectUser?'按行对齐，忽略行末分隔逗号':'按行对齐';
    return `<section class="panel comparison-reader">
        <div class="between ctools">${tabs(tab,true)}${versions?'':button('swap','交换左右','swap','text')}</div>
        <div class="between toolbar"><div class="legend">${same?'':'<span><i class="swatch removed"></i>左侧差异</span><span><i class="swatch added"></i>右侧差异</span>'}<span>${note}</span></div>
          ${!same?button('difference',state.onlyChanges?'显示全部行':'仅显示差异','','text link'):''}</div>
        <div class="pairhead">${header}</div><div class="diff" tabindex="0">${html||message(note)}</div>
      </section>`;
  }
  function checks(items) {
    if(!items?.length) return message('未提供核验记录。');
    return `<ol class="checklist">${items.map(item=>`<li><div><b>${e(item.label)}</b><p>${e(item.detail)}</p></div>${item.ok===true?pill('通过','good'):item.ok===false?pill('未通过','bad'):pill('未核验')}</li>`).join('')}</ol>`;
  }
  function diagnostics() {
    const rows=methods.map(m=>{
      const trials=runs.filter(r=>r.method===m.id);
      const bins=new Map();
      for(const r of trials){
        const label=!valid(r)?'失败 · '+(r.error_kind||'未分类'):'成功 · '+(r.format_mode||'未记录格式');
        bins.set(label,(bins.get(label)||0)+1);
      }
      const failed=trials.filter(r=>!valid(r)).length;
      const reduced=trials.filter(r=>calls(r).some(budgetCut)).length;
      const rejected=trials.filter(r=>calls(r).some(c=>c.sent===false)).length;
      const expanded=assembly(m)==='modular' ? trials.filter(r=>r.bindings?.expanded).length : '—';
      const warnings=trials.filter(r=>anomaly(r)).length;
      const ratio=trials.length?(100*failed/trials.length).toFixed(1)+'%':'—';
      const groups=[...bins.entries()].map(([name,count])=>`<li>${e(name)}　${count}</li>`).join('');
      return `<tr><th scope="row">${e(m.name)}</th><td>${trials.length}</td><td>${failed} <span class="muted">${ratio}</span></td><td>${expanded}</td><td>${warnings?pill(warnings,'demo'):'—'}</td><td>${reduced}</td><td>${rejected}</td><td><ul>${groups}</ul></td></tr>`;
    }).join('');
    return `<details class="panel diagnostics"><summary>全部题目 · 失败类别与格式诊断</summary>
      <p class="caption">每份构建计一条。局部展开按 Python 静态可达性或文本图声明统计。依赖提示统计未引用、不可达、同名冲突或异常名称的构建。各项可以重叠。</p>
      <div class="scroll-table" tabindex="0" aria-label="各方法构建诊断"><table><thead><tr><th>方法</th><th>构建总数</th><th>构建失败</th><th>局部展开</th><th>依赖提示</th><th>预算收窄</th><th>预检未发送</th><th>分类与数量</th></tr></thead><tbody>${rows}</tbody></table></div>
      </details>`;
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
          <div class="archfoot"><div class="group">${status(r)}<span class="muted">${e(currentTask().title)}</span></div>${r?.evaluation?`<p>${e(r.evaluation)}</p>`:''}${failure(r)}
          ${observation(r,'flow')}
          ${formatNote(r)?`<p class="muted">附加诊断　${e(formatNote(r))}。多行回复无法直接判定答案内容是否正确。</p>`:''}</div>${checks(r?.checks)}
          <div class="rawfoot">${button('view','查看流程与请求','flow','text link','flow')}${previous?button('view','版本对照','changes','text link','changes'):''}${r?button('export','导出本条记录','export','text','run'):''}</div>
        </section>
      </div>
      ${diagnostics()}
      <details class="panel"><summary>完整协议参数</summary><div class="box"><pre>${e(json(protocol))}</pre></div></details>
      ${data.provenance?`<details class="panel"><summary>封存凭据与回执来源</summary><div class="box"><pre>${e(json(data.provenance))}</pre></div></details>`:''}
    </div>`;
  }
  function draw() {
    $('#views').innerHTML=Object.entries(views).map(([key,title])=>`<button data-act="view" data-value="${key}" aria-pressed="${key===state.view}">${icon(key)}${title}</button>`).join('');
    $('#actions').innerHTML=`<button class="pill ${live?'live':'demo'}" data-act="about" title="${e(definition)}">${provenance}</button>${button('export','导出 JSON','export','btn','all')}`;
    main.innerHTML=state.view==='matrix'?matrix():state.view==='flow'?flow():state.view==='compare'?compare():state.view==='changes'?changes():audit();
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
      ${meta(m.mechanism)}${m.visibility?`<h3>信息范围</h3><p>${e(m.visibility)}</p>`:''}<h3>本实验的适配</h3><p>${e(m.changes)}</p>${links?`<h3>来源</h3><ul>${links}</ul>`:''}`);
  }
  function fullCall() {
    const c=currentCall(), r=record(state.method);
    if(!c) {
      open('封存交付物',`${meta({'交付物 SHA-256':r.seal,'验收说明':r.evaluation||'未提供','交付格式':r.format_mode||'—','评分规则':ruleName()})}<pre>${e(r.artifact)}</pre>
        ${r.score?`<h3>验收记录</h3><pre>${e(json(r.score))}</pre>`:''}`);
      return;
    }
    const lines=(c.blocks||[]).map(b=>`<li>${e(b.name)} · ${b.scope==='method'?'方法专属':'共享'}</li>`).join('');
    open(nameFor(c,state.step),`<div class="group">${pill(provenance,live?'live':'demo')}${button('export','导出本步 JSON','export','btn','call')}</div>
      ${meta({'请求 SHA-256':c.sha256||'未提供','响应 SHA-256':c.response_sha256||'未提供','发送状态':c.sent===false?'预检未发送':live?'已发送':'离线模拟'})}
      ${c.scope?`<h3>可见信息</h3><pre>${e(c.scope)}</pre>`:''}
      ${c.budget?`<h3>预算</h3><pre>${e(c.budget)}</pre>`:''}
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
    if(key==='side0'||key==='side1') {
      const i=Number(key.slice(-1));
      return state.view==='changes'?field(versionRuns()[i],state.versions[i],state.diffTab):sideText(state.sides[i]);
    }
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
    const name=key==='all'?'review':`${state.task}-${state.method}-r${state.rep}${key==='call'?'-'+(state.step+1):''}`;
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
    if(ev.target.closest('.dimensions summary')) state.dimensionsOpen=!$('.dimensions').open;
    const el=ev.target.closest('button[data-act]');
    if(!el) return;
    const {act,value:v}=el.dataset;
    let top=false;
    switch(act) {
      case 'view':
        if(v==='compare' && (!state.sides.length||state.view==='changes')) setComparison();
        if(v==='changes') setVersions();
        state.view=v; top=true; break;
      case 'inspect':
      case 'method':
        if(act==='inspect'){state.view='flow';top=true}
        state.method=v; state.step=0; state.tab='system'; state.modulesOpen=false; state.sides=[];
        break;
      case 'graph': state.modulesOpen=v==='bindings'; break;
      case 'version-reset': setVersions(); break;
      case 'paired': {
        const batch=i=>(i?data:previous).provenance?.build_lock || '—';
        return open('配对依据',`<p>两批独立回放，再按公开任务、方法机制、重复编号、策略、服务身份和评分计划核对。实际调用次数和中间答复允许变化。</p>
          ${meta({'配对条件 SHA-256':data.paired_controls_sha256,[versionName(0)+' 构建锁']:batch(0),[versionName(1)+' 构建锁']:batch(1),'诊断实现 SHA-256':data.observation_source_sha256||'—'})}
          <h3>公共协议</h3><pre>${e(protocol)}</pre>`);
      }
      case 'version-step': {
        const [i,step]=v.split('/').map(Number);
        state.versions[i]=step;
        if(state.diffTab==='artifact') state.diffTab='system';
        break;
      }
      case 'evidence': {
        const [scope,step,tab]=v.split('/');
        if(scope==='flow'){
          state.view='flow'; state.step=Number(step); state.tab=tab; state.modulesOpen=true;
        } else {
          state.versions[Number(scope.slice(-1))]=Number(step); state.diffTab=tab; state.onlyChanges=false;
        }
        break;
      }
      case 'module': state.step=Number(v); state.tab='user'; break;
      case 'bindings': {
        const r=record(state.method);
        return open('封存绑定清单',`<h3>依赖关系</h3><pre>${e(r.bindings)}</pre>
          ${r.observation?`<h3>依赖与格式诊断</h3><pre>${e(r.observation)}</pre>`:''}
          <h3>局部实现与来源</h3><pre>${e(r.modules)}</pre>`);
      }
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
        return open('公开规格 · '+t.title,`<div class="group">${pill(t.kind==='python'?'Python 程序':'文本求解器')}<span class="mono muted">${e(t.id)}</span></div><p>评分规则　${e(ruleName())}</p><pre>${e(json(t.public))}</pre>`);
      }
      case 'protocol': return open('公共实验协议',`<p>${e(definition)}</p><pre>${e(json(protocol))}</pre>`);
      case 'about': return open('实验记录 · '+provenance,`<p>${e(definition)}</p><h3>公共实验协议</h3><pre>${e(json(protocol))}</pre>`);
      case 'call': return fullCall();
      case 'copy': return copy(v);
      case 'export': return download(v);
      case 'close': return modal.close();
      default: return;
    }
    draw();
    if(act==='failed-case'||act==='module') $('.trace')?.scrollIntoView({block:'start'});
    if(act==='evidence') $(state.view==='flow'?'.trace':'.comparison-reader')?.scrollIntoView({block:'start'});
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
    if(id==='task'||id==='rep') {
      if(id==='task') state.task=v;
      if(id==='rep') state.rep=Number(v);
      if(!reps().includes(state.rep)) state.rep=reps()[0];
      state.step=0;
      state.sides=state.sides.map(s=>side(s.method));
      if(state.view==='changes') setVersions();
    } else if(id==='audit-method'||id==='version-method') {
      state.method=v; state.step=0; state.sides=[];
      if(state.view==='changes') setVersions();
    } else if(id.startsWith('version-call-')) state.versions[Number(id.slice(-1))]=Number(v);
    else if(id.startsWith('method-')) state.sides[Number(id.slice(-1))]=side(v);
    else if(id.startsWith('step-')) state.sides[Number(id.slice(-1))].step=Number(v);
    draw();
    document.querySelector(`select[data-pick="${id}"]`)?.focus({preventScroll:true});
  });
  const route = new URLSearchParams(location.hash.slice(1));
  if (byId(route.get('method'))) {state.method=route.get('method');state.view='flow';}
  if (tasks.some(t=>t.id===route.get('task'))) state.task=route.get('task');
  if (reps().includes(Number(route.get('rep')))) state.rep=Number(route.get('rep'));
  if (route.has('step')) {
    const step=Number(route.get('step'));
    if(calls(record(state.method))[step] || step===-1&&record(state.method)?.artifact) state.step=step;
  }
  if (Object.hasOwn(labels,route.get('tab'))&&route.get('tab')!=='artifact') state.tab=route.get('tab');
  state.modulesOpen=route.get('graph')==='bindings';
  if(Object.hasOwn(views,route.get('view'))) state.view=route.get('view');
  if (state.view==='changes') {
    setVersions();
    if(Object.hasOwn(labels,route.get('tab'))) state.diffTab=route.get('tab');
    ['before','after'].forEach((key,i)=>{
      const idx=Number(route.get(key));
      if(route.has(key)&&calls(versionRuns()[i])[idx]) state.versions[i]=idx;
    });
    state.onlyChanges=route.get('diff')==='1';
  }
  if (route.get('view')==='compare') {
    state.view='compare'; setComparison();
    if(byId(route.get('with'))) state.sides[0]=side(route.get('with'));
  }
  draw();
})();
